# test_install_selfnet_sudo.py: install_selfnet_sudo.sh 시험 (S15P31E111-215)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/scripts/tests/test_install_selfnet_sudo.py -q
#
# 진짜 /etc·/usr 를 건드리지 않는다. E111_ROOT 를 가짜 / 로 두고, 그 아래 usr/local/lib·etc/sudoers.d 에 쓴다.
# 시험을 도는 uid 를 root 로 본다(설치는 sudo 로 돌고, 「root 소유」 검사는 설치를 도는 uid 와 같은지를 본다).
# 지키려는 것: 사용자가 고칠 수 있는 파일(사용자 홈의 selfnet.sh 등)을 NOPASSWD 로 열지 않는다. 열면 비밀번호 없는 권한 상승이다.

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
SCRIPT = SCRIPTS / "install_selfnet_sudo.sh"
FILES = ("selfnet.sh", "hotspot_offline.sh", "hotspot_test.sh")
USER = "nobody" if os.geteuid() == 0 else "ssafy-02"   # 단말 사용자 이름(root 가 아닌 것)

FAKE = {
    # visudo -c -f <파일>: 부른 것과 그때 파일 모드를 남긴다. FAKE_VISUDO_RC 로 실패를 흉내 낸다
    "visudo": r"""#!/bin/sh
echo "visudo $* $(stat -c %a "$3")" >>"$FAKE_DIR/calls.log"
[ "${FAKE_VISUDO_RC:-0}" = 0 ] && echo "$3: parsed OK" || echo "$3:2:1: syntax error"
exit "${FAKE_VISUDO_RC:-0}"
""",
    # CI 는 root 로 돌아 as_user 가 runuser 를 부른다. 사용자가 없어도 되게 그대로 실행한다
    "runuser": r"""#!/bin/sh
echo "runuser $*" >>"$FAKE_DIR/calls.log"
while [ "$1" != "--" ]; do shift; done; shift
exec "$@"
""",
}


class Box:
    def __init__(self, tmp_path):
        self.root = tmp_path / "root"
        self.root.mkdir(mode=0o755)
        self.home = tmp_path / "home"
        (self.home / "e111/infra/scripts").mkdir(parents=True)
        self.lib = self.root / "usr/local/lib/e111-selfnet"
        self.drop = self.root / "etc/sudoers.d/e111-selfnet"
        self.fake = tmp_path / "fake"
        self.fake.mkdir()
        for name, body in FAKE.items():
            (self.fake / name).write_text(body)
            (self.fake / name).chmod(0o755)

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("E111_", "SUDO_"))}
        env.update({"PATH": f"{self.fake}:{os.environ['PATH']}", "FAKE_DIR": str(self.fake), "E111_ROOT": str(self.root),
                    "E111_SELFNET_HOME": str(self.home), "E111_SELFNET_TEST": "1", "SUDO_USER": USER, "LANG": "C.UTF-8"})
        env.update(extra)
        return env

    def run(self, *args, **env):
        return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, timeout=30, env=self.env(**env))

    def calls(self):
        path = self.fake / "calls.log"
        return path.read_text().splitlines() if path.exists() else []

    def leftovers(self):
        return [p.name for p in self.root.rglob(".*new")]


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path)


def rule_commands(text):
    """NOPASSWD 줄의 명령들 → [(경로, 인자)]"""
    line = [ln for ln in text.splitlines() if "NOPASSWD:" in ln][0]
    return [tuple(c.strip().split(" ", 1)) if " " in c.strip() else (c.strip(), "") for c in line.split("NOPASSWD:", 1)[1].split(",")]


def test_plan_changes_nothing(box):
    r = box.run()
    assert r.returncode == 0, r.stderr
    assert f"{USER} ALL=(root) NOPASSWD:" in r.stdout
    assert not (box.root / "usr").exists() and not (box.root / "etc").exists()
    assert box.calls() == []


def test_install_copies_to_root_owned_place_and_writes_checked_dropin(box):
    r = box.run("install")
    assert r.returncode == 0, r.stdout + r.stderr
    for name in FILES:
        copy = box.lib / name
        assert copy.read_bytes() == (SCRIPTS / name).read_bytes()
        assert copy.stat().st_mode & 0o777 == 0o755 and copy.stat().st_uid == os.geteuid()
    assert box.drop.stat().st_mode & 0o777 == 0o440
    text = box.drop.read_text()
    # visudo 가 넣기 전의 임시 파일(0440)을 검사했다
    assert any(re.fullmatch(rf"visudo -c -f {re.escape(str(box.drop.parent))}/\.e111-selfnet\.new 440", c) for c in box.calls()), box.calls()
    assert box.leftovers() == []
    assert f"Defaults!{box.lib}/selfnet.sh env_reset" in text
    if os.geteuid() == 0:   # 원본은 사용자 권한으로 읽는다
        assert sum(c.startswith(f"runuser -u {USER} -- cat ") for c in box.calls()) == len(FILES)


def test_rule_opens_only_root_copy_on_and_off(box):
    # 막는 것: 사용자 홈의 ~/e111/infra/scripts/selfnet.sh 를 NOPASSWD 로 열기, bash 로 아무 파일이나 열기, payload·restore 를 root 로
    box.run("install")
    text = "\n".join(ln for ln in box.drop.read_text().splitlines() if not ln.startswith("#"))   # 설명 줄은 빼고 규칙만
    commands = rule_commands(text)
    assert commands == [(f"{box.lib}/selfnet.sh", "on"), (f"{box.lib}/selfnet.sh", "on *"), (f"{box.lib}/selfnet.sh", "off")]
    assert str(box.home) not in text and "~" not in text
    assert "SETENV" not in text and "ALL, " not in text and "NOPASSWD: ALL" not in text
    assert not any(path.endswith("bash") for path, _ in commands)


@pytest.mark.skipif(not (shutil.which("visudo") or Path("/usr/sbin/visudo").exists()), reason="visudo 가 없다 (CI 이미지에는 sudo 가 없다)")
def test_real_visudo_accepts_rule(box):
    (box.fake / "visudo").unlink()   # 진짜 visudo(/usr/sbin)를 쓴다
    r = box.run("install")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "visudo -cf 통과" in r.stdout


def test_install_refuses_when_visudo_fails(box):
    r = box.run("install", FAKE_VISUDO_RC="1")
    assert r.returncode == 1
    assert "visudo 검사 실패" in r.stderr
    assert not box.drop.exists() and box.leftovers() == []


def test_install_refuses_lib_linked_into_user_home(box):
    # 누가 설치 자리를 사용자 홈의 스크립트 폴더로 가는 링크로 바꿔 두었다 → 그 폴더의 파일을 NOPASSWD 로 열게 된다
    (box.root / "usr/local/lib").mkdir(parents=True)
    box.lib.symlink_to(box.home / "e111/infra/scripts")
    r = box.run("install")
    assert r.returncode == 1
    assert "사용자 홈 안" in r.stderr or "링크" in r.stderr
    assert not box.drop.exists()
    assert list((box.home / "e111/infra/scripts").iterdir()) == []


def test_install_refuses_lib_linked_elsewhere(box, tmp_path):
    # 홈 밖이어도 링크면 넣지 않는다(링크 끝 폴더를 누가 쓸 수 있는지 모른다)
    elsewhere = tmp_path / "shared"
    elsewhere.mkdir()
    (box.root / "usr/local/lib").mkdir(parents=True)
    box.lib.symlink_to(elsewhere)
    r = box.run("install")
    assert r.returncode == 1
    assert "링크" in r.stderr
    assert not box.drop.exists() and list(elsewhere.iterdir()) == []


def test_install_refuses_lib_inside_user_home(box):
    root = box.home / "fakeroot"
    root.mkdir()
    r = box.run("install", E111_ROOT=str(root))
    assert r.returncode == 1
    assert "사용자 홈 안" in r.stderr
    assert not (root / "etc").exists()


def test_install_refuses_group_writable_parent(box):
    (box.root / "usr/local/lib").mkdir(parents=True)
    (box.root / "usr/local").chmod(0o2775)   # Debian 의 staff 그룹 /usr/local (staff-group-for-usr-local)
    r = box.run("install")
    assert r.returncode == 1
    assert "그룹·남이 쓸 수 있다" in r.stderr
    assert not box.drop.exists()


@pytest.mark.parametrize("user", ["root", "a b", "x,ALL"])
def test_install_refuses_bad_user(box, user):
    r = box.run("install", SUDO_USER=user)
    assert r.returncode == 1
    assert not box.drop.exists()


@pytest.mark.skipif(os.geteuid() == 0, reason="root 에서는 sudo 검사가 통과한다")
@pytest.mark.parametrize("cmd", ["install", "remove"])
def test_install_remove_need_root(box, cmd):
    r = box.run(cmd, E111_SELFNET_TEST="")
    assert r.returncode == 1
    assert "sudo" in r.stderr


def test_status_then_remove(box):
    box.run("install")
    r = box.run("status")
    assert r.returncode == 0
    assert r.stdout.count("이 판과 같음") == len(FILES)
    (box.lib / "hotspot_offline.sh").chmod(0o755)
    (box.lib / "hotspot_offline.sh").write_text("# 옛 판\n")
    assert "hotspot_offline.sh: 이 판과 다르다" in box.run("status").stdout
    r = box.run("remove")
    assert r.returncode == 0, r.stderr
    assert not box.drop.exists() and not box.lib.exists()
    assert "없음" in box.run("status").stdout
