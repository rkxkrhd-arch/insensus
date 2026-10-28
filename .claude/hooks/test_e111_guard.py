# e111_guard.py 시험 (S15P31E111-101). 돌리기: python3 -m pytest .claude/hooks -q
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


def test_스토리_브랜치에서는_커밋을_막지_않는다(repos):
    _, story = repos
    assert pre("git commit -m x", story) == 0


def test_cd_와_C_옵션의_경로를_따라간다(repos):
    develop, story = repos
    assert pre(f"cd {story} && git commit -m x", develop) == 0
    assert pre(f'git -C "{story}" commit -m x', develop) == 0
    assert pre(f"cd {story} && git -C {develop} commit -m x", story) == 2


def test_heredoc_을_가려도_길이와_줄바꿈은_그대로다():
    cmd = "cat > f <<'EOF'\ngit commit -m x\nEOF\ngit commit -m y"
    masked = guard.mask_heredocs(cmd)
    assert len(masked) == len(cmd)
    assert masked.count("\n") == cmd.count("\n")
    assert "git commit -m x" not in masked
    assert masked.endswith("git commit -m y")


def test_훅_입력을_JSON_으로_받아도_같다(repos, capsys):
    # settings.json 이 부르는 방식 그대로: 표준 입력 JSON → 종료 코드
    develop, _ = repos
    data = {"tool_name": "Bash", "tool_input": {"command": "git commit-tree t"}, "cwd": str(develop)}
    r = subprocess.run(["python3", str(HOOK), "pre"], input=json.dumps(data), text=True, capture_output=True)
    assert r.returncode == 0
