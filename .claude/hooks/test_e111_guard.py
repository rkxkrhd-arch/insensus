# e111_guard.py 시험 (S15P31E111-101, -109). 돌리기: python3 -m pytest .claude/hooks -q
#
# 임시 저장소 두 개를 만든다. origin 주소에 저장소 표시가 있어야 훅이 이 저장소로 본다.
#   develop 체크아웃   → git commit 을 막아야 한다
#   스토리 브랜치      → 막지 않는다

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("e111_guard.py")
spec = importlib.util.spec_from_file_location("e111_guard", HOOK)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

STORY = "common-chore/S15P31E111-101-guard-commit-false-positive"


def make_repo(path, branch):
    path.mkdir()
    run = lambda *a: subprocess.run(["git", "-C", str(path), *a], check=True, capture_output=True)
    run("init", "-q", "-b", branch)
    run("remote", "add", "origin", "https://lab.ssafy.com/s15-final/S15P31E111.git")
    return path


@pytest.fixture
def repos(tmp_path):
    return make_repo(tmp_path / "develop", "develop"), make_repo(tmp_path / "story", STORY)


def pre(command, cwd):
    return guard.pre({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)})


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("git commit -m x", id="commit"),
        pytest.param("git add -A && git commit -q -m x", id="after-and"),
        pytest.param("git status; git commit -m x", id="after-semicolon"),
        pytest.param("echo msg | git commit -F -", id="after-pipe"),
        pytest.param("git -c user.name=a commit -m x", id="with-c-option"),
        pytest.param("git commit -q -F - <<'EOF'\n본문\nEOF", id="heredoc-message"),
        pytest.param("cat <<'EOF' > f\n글\nEOF\ngit commit -m x", id="commit-after-heredoc"),
    ],
)
def test_develop_에서_커밋은_막는다(repos, command):
    develop, _ = repos
    assert pre(command, develop) == 2


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("git commit-tree abc -p def -m tmp", id="commit-tree"),
        pytest.param("git commit-graph write", id="commit-graph"),
        pytest.param("cat > f <<'EOF'\n- git commit 은 막는다\nEOF", id="heredoc-body"),
        pytest.param('cat > f <<"EOF"\ngit commit -m x\nEOF', id="heredoc-body-dq"),
        pytest.param("cat > f <<-EOF\n\tgit commit -m x\n\tEOF\nls", id="heredoc-dash"),
        pytest.param("git status", id="other-git"),
    ],
)
def test_develop_에서_커밋이_아닌_것은_막지_않는다(repos, command):
    develop, _ = repos
    assert pre(command, develop) == 0


# S15P31E111-109: 따옴표 안 글과 주석은 명령이 아니다. 단 sh -c·eval 의 인자는 명령이다
#
# 10/28 실제 오탐: develop 체크아웃에서 다른 워크트리의 에이전트에게 지시문을 보낸 명령
ORCA_SEND_1028 = (
    "orca-ide terminal send --terminal term_abc --text '조율 세션 지시. 1) git diff 확인 2) pytest "
    '3) git commit -am "[be-feature] 주석 고침 (S15P31E111-98)" (Co-Authored-By 줄 넣지 마라) '
    "4) git push origin HEAD 5) 보고' --enter --json"
)


@pytest.mark.parametrize(
    "command",
    [
        pytest.param('git commit -m "따옴표 안 메시지"', id="dq-message"),
        pytest.param("git -c user.name='A B' commit -m x", id="quoted-c-option"),
        pytest.param('GIT_AUTHOR_NAME="A B" git commit -m x', id="quoted-env"),
        pytest.param("git commit -m \"$(cat <<'EOF'\n본문 \"인용\"\nEOF\n)\"", id="subst-heredoc-message"),
        pytest.param('echo "it\'s"; git commit -m x', id="apostrophe-in-dq"),
        pytest.param("# don't\ngit commit -m x", id="apostrophe-in-comment"),
        pytest.param('echo "$(git commit -m x)"', id="commit-in-subst"),
        pytest.param("bash -c 'git commit -m x'", id="sh-c"),
        pytest.param("bash -lc 'git add -A && git commit -m \"x\"'", id="sh-lc"),
        pytest.param('eval "git commit -m x"', id="eval"),
        pytest.param("/bin/bash -c 'git commit -m x'", id="bin-bash-c"),
        pytest.param("echo $'it\\'s'; git commit -m x", id="ansi-c-quote"),
        pytest.param('echo "cat <<EOF 는 쓰지 않는다"\ngit commit -m x', id="heredoc-word-in-quote"),
        pytest.param("echo ${#a}; git commit -m x", id="hash-in-param"),
    ],
)
def test_develop_에서_따옴표가_섞인_커밋도_막는다(repos, command):
    develop, _ = repos
    assert pre(command, develop) == 2


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("orca-ide worktree create --name x --prompt '끝나면 git commit 으로 커밋한다'", id="sq-prompt"),
        pytest.param('twg jira workitem create --summary "오탐: git commit 낱말"', id="dq-arg"),
        pytest.param('echo "a; git commit -m x"', id="dq-separator"),
        pytest.param('echo "say \\"hi\\"; git commit -m x"', id="dq-escaped-quote"),
        pytest.param("echo 'it'\"'\"'s; git commit -m x'", id="quote-concat"),
        pytest.param("twg x --description \"$(cat <<'EOF'\n\"git commit\" 은 막는다\nEOF\n)\"", id="subst-heredoc-arg"),
        pytest.param("ls  # git commit 은 하지 않는다", id="comment"),
        pytest.param(ORCA_SEND_1028, id="orca-send-1028"),
        pytest.param("cat <<A <<B\ngit commit\nA\ngit commit\nB\nls", id="two-heredocs"),
        pytest.param("echo 'abc; git commit -m x", id="unclosed-quote"),  # 셸이 문법 오류로 실행하지 않는다
    ],
)
def test_develop_에서_따옴표_안_글은_막지_않는다(repos, command):
    develop, _ = repos
    assert pre(command, develop) == 0


def test_따옴표_안_cd_는_따라가지_않고_sh_c_안_cd_는_따라간다(repos):
    develop, story = repos
    assert pre(f'echo "x; cd {story}"; git commit -m x', develop) == 2
    assert pre(f"bash -c 'cd {story} && git commit -m x'", develop) == 0
    assert pre(f"git -C '{story}' commit -m x", develop) == 0
    # Claude Code 가 흔히 쓰는 커밋 모양: 메시지를 "$(cat <<'EOF' … EOF)" 로 넘긴다
    msg = "-m \"$(cat <<'EOF'\n[x] \"git commit\" 고침\nEOF\n)\""
    assert pre(f"cd {develop} && git add a && git commit {msg}", story) == 2
    assert pre(f"cd {story} && git add a && git commit {msg}", develop) == 0


def test_스토리_브랜치에서는_커밋을_막지_않는다(repos):
    _, story = repos
    assert pre("git commit -m x", story) == 0


def test_cd_와_C_옵션의_경로를_따라간다(repos):
    develop, story = repos
    assert pre(f"cd {story} && git commit -m x", develop) == 0
    assert pre(f'git -C "{story}" commit -m x', develop) == 0
    assert pre(f"cd {story} && git -C {develop} commit -m x", story) == 2


def test_글을_가려도_길이와_줄바꿈은_그대로다():
    cmd = "cat > f <<'EOF'\ngit commit -m x\nEOF\necho 'a\nb' \"c\" # d\ngit commit -m y"
    masked = guard.mask_text(cmd)
    assert len(masked) == len(cmd)
    assert masked.count("\n") == cmd.count("\n")
    assert "git commit -m x" not in masked
    assert "echo ' \n ' \" \"    \n" in masked  # 따옴표 글자는 남고 안의 글과 주석만 가린다
    assert masked.endswith("git commit -m y")


def test_훅_입력을_JSON_으로_받아도_같다(repos, capsys):
    # settings.json 이 부르는 방식 그대로: 표준 입력 JSON → 종료 코드
    develop, _ = repos
    data = {"tool_name": "Bash", "tool_input": {"command": "git commit-tree t"}, "cwd": str(develop)}
    r = subprocess.run(["python3", str(HOOK), "pre"], input=json.dumps(data), text=True, capture_output=True)
    assert r.returncode == 0
