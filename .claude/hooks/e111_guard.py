#!/usr/bin/env python3
"""E111 작업 위치 검사 — Claude Code 훅 (.claude/settings.json 에서 부른다).

규칙: 스토리 1개 = 워크트리 1개 = 브랜치 1개 (CLAUDE.md 1절).

  pre   PreToolUse. 이 저장소에서 스토리 브랜치가 아닌 체크아웃(develop·main 등)의
        파일을 고치거나 git commit 하려 하면 막는다 (exit 2, 이유는 stderr 로 Claude 에게 간다).
  start SessionStart. 지금 브랜치와 규칙을 Claude 맥락에 넣는다 (stdout).

막지 않는 경우
  - 이 저장소(origin 이 s15-final/S15P31E111)가 아닌 파일·폴더
  - 브랜치가 없는 상태(detached HEAD: rebase·충돌 해결 중)
  - Claude 를 E111_ALLOW_ANY_BRANCH=1 로 띄운 경우 (조율용 세션)
  - 셸 명령이 파일을 직접 쓰는 경우(sed -i, > 리다이렉트). 훅은 명령 글자만 본다
  - 따옴표 안·주석·heredoc 본문에 적힌 git commit. 글로 본다 (sh -c·eval 인자와 "$( )" 안은 명령으로 본다)

입력을 못 읽거나 git 이 없으면 막지 않는다. 판단할 근거가 없을 때 작업을 멈추지 않기 위해서다.
"""
import json
import os
import re
import subprocess
import sys

STORY_RE = re.compile(
    r"^(be|ai|infra|fe|common)-(feature|fix|refactor|test|docs|chore)"
    r"/S15P31E111-[0-9]+-[a-z0-9]+(-[a-z0-9]+)*$"
)
REPO_MARK = "s15-final/s15p31e111"
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
HINT = (
    "스토리마다 워크트리 하나에서 작업한다 (CLAUDE.md 1절).\n"
    "  1) 사용자에게 Jira 스토리 키·담당-분야·slug 를 확인한다 (예: 44 be-feature receive-filter)\n"
    "  2) bash .claude/skills/e111-workflow/scripts/start-story.sh <키> <담당-분야> <slug> --orca  (미리보기)\n"
    "  3) 사용자가 승인하면 같은 명령에 --apply → 새 Orca 워크트리에서 작업을 이어 간다"
)
# git 명령 앞의 cd, git -C <경로> commit 을 찾는다 (따옴표 경로 포함)
# cd·git 바로 앞에 따옴표가 올 수 있다: bash -c 'git commit …' (mask_text 는 이 인자를 가리지 않는다)
_PATH = r"(\"[^\"]*\"|'[^']*'|[^\s;&|]+)"
_WORD = r"(?:[^\s;&|'\"]+|'[^']*'|\"[^\"]*\")+"  # user.name='A B' 처럼 따옴표가 섞인 인자
CD_RE = re.compile(r"(?:^|[;&|('\"]\s*|\n\s*)cd\s+" + _PATH)
# commit 뒤가 글자나 하이픈이면 다른 명령이다 (commit-tree, commit-graph). \b 는 하이픈 앞에서도 끊긴다
COMMIT_RE = re.compile(
    r"(?:^|[;&|('\"]\s*|\n\s*|\s)git((?:\s+-C\s+" + _PATH + r"|\s+-c\s+" + _WORD + r")*)\s+commit(?![\w-])"
)
C_OPT_RE = re.compile(r"-C\s+" + _PATH)
# heredoc 시작: <<EOF, <<'EOF', <<"EOF", <<-EOF
HEREDOC_RE = re.compile(r"<<(-?)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")
# 따옴표 인자를 셸 명령으로 실행하는 경우: bash -c '…', sh -lc "…", eval '…'
SHELL_C_RE = re.compile(r"(?:^|[\s;&|(/])(?:(?:ba|z|da)?sh\s+(?:-\w+\s+)*-[a-z]*c|eval)\s+$")


def _close(cmd, i):
    """cmd[i] 의 따옴표가 닫히는 위치. 닫히지 않으면 len(cmd)."""
    j = i + 1
    while j < len(cmd) and cmd[j] != cmd[i]:
        j += 2 if cmd[i] == '"' and cmd[j] == "\\" else 1
    return min(j, len(cmd))


def mask_text(cmd):
    """명령이 아닌 글을 공백으로 가린다: 따옴표 안, 주석, heredoc 본문.

    예: 커밋 메시지, 에이전트에게 보내는 지시문, Jira 설명. 그 안의 git commit 은 명령이 아니다.
    "$( … )" 안과 sh -c·eval 의 따옴표 인자는 명령이라 가리지 않는다.
    길이·줄바꿈·따옴표 글자는 그대로 둔다. 그래서 가린 문자열에서 찾은 위치를 원래 명령에도 쓸 수 있다.
    시작 줄(<<EOF 가 있는 줄)은 가리지 않는다. `git commit -F - <<EOF` 는 그대로 걸린다.
    닫히지 않은 따옴표는 끝까지 가린다. 그런 명령은 셸이 문법 오류로 실행하지 않는다.
    """
    out = list(cmd)
    n = len(cmd)
    # 아직 닫히지 않은 따옴표·괄호의 스택: "'", "$'", '"', "(".
    # 비어 있거나 맨 위가 "(" 이면 지금 읽는 곳은 명령이다
    stack = []
    heredocs = []  # 이 줄에서 시작한 heredoc (<<- 여부, 구분자). 본문은 다음 줄부터

    def hide(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    i = 0
    while i < n:
        c = cmd[i]
        top = stack[-1] if stack else "("
        if top == "'":
            if c == "'":
                stack.pop()
            else:
                hide(i, i + 1)
            i += 1
        elif top in ("$'", '"'):
            if c == "\\":
                hide(i, i + 2)
                i += 2
            elif c == top[-1]:
                stack.pop()
                i += 1
            elif top == '"' and cmd.startswith("$(", i):
                stack.append("(")
                i += 2
            else:
                hide(i, i + 1)
                i += 1
        elif c == "\\":
            i += 2
        elif c in "'\"" and SHELL_C_RE.search(cmd, max(0, i - 80), i):
            j = _close(cmd, i)
            out[i + 1 : j] = mask_text(cmd[i + 1 : j])
            i = j + 1
        elif c in "'\"":
            stack.append("$'" if c == "'" and cmd[i - 1 : i] == "$" else c)
            i += 1
        elif c == "(":
            stack.append("(")
            i += 1
        elif c == ")":
            if stack:
                stack.pop()
            i += 1
        elif c == "#" and (i == 0 or cmd[i - 1] in " \t\n;&|()"):
            j = cmd.find("\n", i)
            j = n if j < 0 else j
            hide(i, j)
            i = j
        elif cmd.startswith("<<<", i):  # here-string 은 heredoc 이 아니다. 뒤의 값은 일반 인자로 읽는다
            i += 3
        elif HEREDOC_RE.match(cmd, i):
            m = HEREDOC_RE.match(cmd, i)
            heredocs.append((m.group(1), m.group(3)))
            i = m.end()
        elif c == "\n" and heredocs:
            i += 1
            for dash, word in heredocs:  # 본문은 구분자만 있는 줄 바로 앞까지
                while i < n:
                    j = cmd.find("\n", i)
                    j = n if j < 0 else j
                    line = cmd[i:j].rstrip("\r")
                    end = (line.lstrip("\t") if dash else line) == word
                    if not end:
                        hide(i, j)
                    i = j + 1
                    if end:
                        break
            heredocs = []
        else:
            i += 1
    return "".join(out)


def git(args, cwd):
    try:
        r = subprocess.run(
            ["git", "-C", cwd] + args, capture_output=True, text=True, timeout=8
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def repo_state(path):
    """path 가 이 저장소 안이면 (최상위 폴더, 브랜치) — 브랜치가 없으면 ''. 아니면 None."""
    d = path if os.path.isdir(path) else os.path.dirname(path)
    while d and not os.path.isdir(d):  # 아직 없는 파일: 있는 상위 폴더까지 올라간다
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent
    if not d:
        return None
    top = git(["rev-parse", "--show-toplevel"], d)
    if not top:
        return None
    url = (git(["remote", "get-url", "origin"], top) or "").lower()
    if REPO_MARK not in url:
        return None
    branch = git(["symbolic-ref", "--quiet", "--short", "HEAD"], top) or ""
    return top, branch


def unquote(s):
    return s[1:-1] if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'" else s


def commit_dirs(cmd, cwd):
    """명령 안의 git commit 마다 그 커밋이 일어날 폴더를 돌려준다 (best-effort)."""
    masked = mask_text(cmd)

    def path(m):  # 가린 문자열에서 찾은 경로를 원래 명령에서 읽는다
        return os.path.expanduser(unquote(cmd[m.start(1) : m.end(1)]))

    dirs = []
    for m in COMMIT_RE.finditer(masked):
        base = cwd
        for cd in CD_RE.finditer(masked[: m.start()]):  # 커밋 앞의 마지막 cd
            base = os.path.join(base, path(cd))
        c = C_OPT_RE.search(masked, m.start(1), m.end(1))
        if c:
            base = os.path.join(base, path(c))
        dirs.append(os.path.normpath(base))
    return dirs


def verdict(path, what):
    state = repo_state(path)
    if state is None:
        return 0
    top, branch = state
    if branch == "" or STORY_RE.match(branch):
        return 0
    sys.stderr.write(
        f"E111 워크트리 규칙: {top} 은(는) '{branch}' 브랜치다. "
        f"스토리 브랜치가 아니라서 {what} 을(를) 막았다.\n{HINT}\n"
    )
    return 2


def pre(data):
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    if tool in EDIT_TOOLS:
        p = ti.get("file_path") or ti.get("notebook_path")
        if not p:
            return 0
        p = os.path.normpath(os.path.join(cwd, os.path.expanduser(p)))
        return verdict(p, f"{tool} {p}")
    if tool == "Bash":
        for d in commit_dirs(ti.get("command", ""), cwd):
            r = verdict(d, "git commit")
            if r:
                return r
    return 0


def start(data):
    cwd = data.get("cwd") or os.getcwd()
    state = repo_state(cwd)
    if state is None:
        return 0
    top, branch = state
    out = []
    if os.environ.get("E111_ALLOW_ANY_BRANCH") == "1":
        out.append("[E111] E111_ALLOW_ANY_BRANCH=1 이라 워크트리 검사가 꺼져 있다. 조율용 세션으로만 쓴다.")
    if STORY_RE.match(branch):
        key = re.search(r"S15P31E111-[0-9]+", branch).group(0)
        out.append(f"[E111] 작업 워크트리 {top} · 브랜치 {branch} (Jira {key}). 이 스토리 범위만 고친다.")
        if not os.path.isdir(os.path.join(top, ".venv")):
            out.append(
                "[E111] 이 워크트리에 .venv 가 없다. Python 을 쓰기 전에: "
                "uv venv --python 3.13 && uv pip install -r backend/requirements-dev.txt"
            )
    elif branch == "":
        out.append(f"[E111] {top} 은(는) 브랜치가 없는 상태(detached HEAD)다. rebase·충돌 해결이 아니면 사용자에게 알린다.")
    else:
        out.append(f"[E111] {top} 은(는) '{branch}' 브랜치다. 여기서는 읽기만 한다. 파일 수정·커밋은 훅이 막는다.")
        out.append("[E111] " + HINT)
    print("\n".join(out))
    return 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    if mode == "start":
        return start(data)
    if os.environ.get("E111_ALLOW_ANY_BRANCH") == "1":
        return 0
    return pre(data)


if __name__ == "__main__":
    sys.exit(main())
