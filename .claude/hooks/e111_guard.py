#!/usr/bin/env python3
"""E111 작업 위치 검사 — Claude Code 훅 (.claude/settings.json 에서 부른다).

규칙: 스토리 1개 = 워크트리 1개 = 브랜치 1개 (docs/05-plan/dev-env.md 6절).

  pre   PreToolUse. 이 저장소에서 스토리 브랜치가 아닌 체크아웃(develop·main 등)의
        파일을 고치거나 git commit 하려 하면 막는다 (exit 2, 이유는 stderr 로 Claude 에게 간다).
  start SessionStart. 지금 브랜치와 규칙을 Claude 맥락에 넣는다 (stdout).

막지 않는 경우
  - 이 저장소(origin 이 s15-final/S15P31E111)가 아닌 파일·폴더
  - 브랜치가 없는 상태(detached HEAD: rebase·충돌 해결 중)
  - Claude 를 E111_ALLOW_ANY_BRANCH=1 로 띄운 경우 (조율용 세션)
  - 셸 명령이 파일을 직접 쓰는 경우(sed -i, > 리다이렉트). 훅은 명령 글자만 본다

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
    "스토리마다 워크트리 하나에서 작업한다 (docs/05-plan/dev-env.md 6절).\n"
    "  1) 사용자에게 Jira 스토리 키·담당-분야·slug 를 확인한다 (예: 44 be-feature receive-filter)\n"
    "  2) bash .claude/skills/e111-workflow/scripts/start-story.sh <키> <담당-분야> <slug> --orca  (미리보기)\n"
    "  3) 사용자가 승인하면 같은 명령에 --apply → 새 Orca 워크트리에서 작업을 이어 간다"
)
# git 명령 앞의 cd, git -C <경로> commit 을 찾는다 (따옴표 경로 포함)
_PATH = r"(\"[^\"]*\"|'[^']*'|[^\s;&|]+)"
CD_RE = re.compile(r"(?:^|[;&|(]\s*|\n\s*)cd\s+" + _PATH)
# commit 뒤가 글자나 하이픈이면 다른 명령이다 (commit-tree, commit-graph). \b 는 하이픈 앞에서도 끊긴다
COMMIT_RE = re.compile(
    r"(?:^|[;&|(]\s*|\n\s*|\s)git((?:\s+-C\s+" + _PATH + r"|\s+-c\s+\S+)*)\s+commit(?![\w-])"
)
C_OPT_RE = re.compile(r"-C\s+" + _PATH)
# heredoc 시작: <<EOF, <<'EOF', <<"EOF", <<-EOF
HEREDOC_RE = re.compile(r"<<(-?)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")


def mask_heredocs(cmd):
    """heredoc 본문을 공백으로 가린다. 본문은 명령이 아니라 글이다 (예: 파일·커밋 메시지·Jira 설명).

    길이와 줄바꿈은 그대로 둔다. 그래서 가린 문자열에서 찾은 위치를 원래 명령에도 쓸 수 있다.
    시작 줄(<<EOF 가 있는 줄)은 가리지 않는다. `git commit -F - <<EOF` 는 그대로 걸린다.
    """
    out = list(cmd)
    pos = 0
    for m in HEREDOC_RE.finditer(cmd):
        if m.start() < pos:  # 앞 heredoc 본문 안에 적힌 << 는 건너뛴다
            continue
        body = cmd.find("\n", m.end())
        if body < 0:
            break
        body += 1
        end, i = len(cmd), body
        while i < len(cmd):
            j = cmd.find("\n", i)
            line = cmd[i : j if j >= 0 else len(cmd)].rstrip("\r")
            if (line.lstrip("\t") if m.group(1) else line) == m.group(3):
                end = i
                break
            if j < 0:
                break
            i = j + 1
        for k in range(body, end):
            if out[k] != "\n":
                out[k] = " "
        pos = end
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
    cmd = mask_heredocs(cmd)
    dirs = []
    for m in COMMIT_RE.finditer(cmd):
        base = cwd
        for cd in CD_RE.finditer(cmd[: m.start()]):  # 커밋 앞의 마지막 cd
            base = os.path.join(base, os.path.expanduser(unquote(cd.group(1))))
        c = C_OPT_RE.search(m.group(1) or "")
        if c:
            base = os.path.join(base, os.path.expanduser(unquote(c.group(1))))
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
