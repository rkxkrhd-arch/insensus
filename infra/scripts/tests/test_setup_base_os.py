# setup_base.sh 의 OS 판정과 "기준 OS 만 엄격" 규칙 시험 (S15P31E111-67, infra/portability.md)
#
# 격리: PATH 에는 이 시험이 만든 폴더 하나만 둔다. 진짜 sudo·apt-get·systemctl 은 찾을 수 없다.
#       HOME 도 임시 폴더다. 그래서 이 시험은 노트북을 바꾸지 않는다.
# 돌리기: .venv/bin/python -m pytest infra/scripts/tests -q

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "setup_base.sh"

# setup_base.sh 가 쓰는 진짜 명령. 나머지(sudo, apt-*, systemctl, id ...)는 가짜이거나 없다.
# id 가 가짜인 이유: CI test-infra 잡은 root 로 돈다(-213). 진짜 id 면 설치 경로 시험이 root 거부(setup_base.sh:147)에서 멈춘다.
REAL_TOOLS = "awk cat cut dirname grep hostname ls mkdir rm sed sleep tr".split()

ALL_PKGS = (
    "mosquitto mosquitto-clients libportaudio2 alsa-utils stress-ng python3-venv python3-pip "
    "python3-gpiozero python3-lgpio python3-rpi-lgpio iw rfkill git"
).split()
NO_LGPIO = [p for p in ALL_PKGS if p not in ("python3-lgpio", "python3-rpi-lgpio")]

PI_OS = {"ID": "debian", "VERSION_CODENAME": "trixie", "PRETTY_NAME": "Debian GNU/Linux 13 (trixie)"}
BOOKWORM = {"ID": "debian", "VERSION_CODENAME": "bookworm", "PRETTY_NAME": "Debian GNU/Linux 12 (bookworm)"}
NOBLE = {"ID": "ubuntu", "VERSION_CODENAME": "noble", "PRETTY_NAME": "Ubuntu 24.04.5 LTS"}
FEDORA = {"ID": "fedora", "VERSION_CODENAME": "", "PRETTY_NAME": "Fedora Linux 42"}


def write_tool(folder, name, body):
    path = folder / name
    path.write_text("#!/bin/bash\n" + body + "\n", encoding="utf-8")
    path.chmod(0o755)


class Box:
    """가짜 단말 하나. 파일은 root, 명령은 bin 에 있다."""

    def __init__(self, tmp, *, os_release=PI_OS, arch="aarch64", python="3.13", pi_os=True,
                 board="Raspberry Pi 5 Model B Rev 1.1", systemd=True, apt=True, candidates=ALL_PKGS,
                 pip_ok=True, apt_lists=True, uid=1000):
        self.root = tmp / "root"
        self.bin = tmp / "bin"
        self.home = tmp / "home"
        self.sudo_log = tmp / "sudo.log"
        for d in (self.root / "etc", self.bin, self.home):
            d.mkdir(parents=True)

        release = "".join(f'{k}="{v}"\n' for k, v in os_release.items())
        (self.root / "etc/os-release").write_text(release, encoding="utf-8")
        if pi_os:
            issue = self.root / "boot/firmware/issue.txt"
            issue.parent.mkdir(parents=True)
            issue.write_text("Raspberry Pi reference 2026-10-06\n", encoding="utf-8")
        if board:
            model = self.root / "proc/device-tree/model"
            model.parent.mkdir(parents=True)
            model.write_bytes(board.encode() + b"\0")
        if systemd:
            (self.root / "run/systemd/system").mkdir(parents=True)
        lists = self.root / "var/lib/apt/lists"
        lists.mkdir(parents=True)
        if apt_lists:
            (lists / "deb_dists_trixie_main_binary-arm64_Packages").write_text("x", encoding="utf-8")

        for tool in REAL_TOOLS:
            found = shutil.which(tool)
            assert found, tool
            (self.bin / tool).symlink_to(found)
        (self.bin / "bash").symlink_to(shutil.which("bash"))

        write_tool(self.bin, "uname", f'echo "{arch}"')
        user = "root" if uid == 0 else "ssafy-01"
        write_tool(self.bin, "id", f'case "$*" in -u) echo {uid} ;; -un) echo {user} ;; *) exit 1 ;; esac')
        # 가짜 sudo: 무엇을 불렀는지 적기만 한다. tee 는 입력을 비운다.
        write_tool(self.bin, "sudo", f'echo "$*" >> "{self.sudo_log}"\n[ "$1" = tee ] && cat >/dev/null\nexit 0')
        write_tool(self.bin, "dpkg-query", "exit 1")  # 아무것도 안 깔린 단말
        write_tool(self.bin, "python3", (
            f'if [ "$1" = "-c" ]; then echo "{python}"; exit 0; fi\n'
            f'if [ "$1" = "--version" ]; then echo "Python {python}.0"; exit 0; fi\n'
            'if [ "$1" = "-m" ] && [ "$2" = venv ]; then d="${@: -1}"; mkdir -p "$d/bin"; : > "$d/bin/activate"\n'
            f'  printf \'#!/bin/bash\\nexit {0 if pip_ok else 1}\\n\' > "$d/bin/pip"; /bin/chmod +x "$d/bin/pip"; exit 0; fi\n'
            "exit 1"
        ))
        write_tool(self.bin, "systemctl", "exit 1")
        if apt:
            write_tool(self.bin, "apt-get", "exit 0")
            cands = " ".join(candidates)
            write_tool(self.bin, "apt-cache", (
                'case " ' + cands + ' " in\n'
                '  *" $2 "*) echo "  Candidate: 1.0" ;;\n'
                '  *) echo "  Candidate: (none)" ;;\nesac'
            ))

    def run(self, *args, **env):
        lock = self.home / "lock.txt"
        lock.write_text("x==1\n", encoding="utf-8")
        full_env = {
            "PATH": str(self.bin), "HOME": str(self.home), "E111_ROOT": str(self.root),
            "E111_LOCK": str(lock), "E111_VENV": str(self.home / "venv"), **env,
        }
        return subprocess.run(
            [str(self.bin / "bash"), str(SCRIPT), *args],
            env=full_env, capture_output=True, text=True, timeout=30, cwd=self.home,
        )

    def sudo_calls(self):
        return self.sudo_log.read_text(encoding="utf-8").splitlines() if self.sudo_log.exists() else []


@pytest.fixture
def box(tmp_path):
    return lambda **kw: Box(tmp_path, **kw)


# ---------- --check: 판정과 종료 코드 ----------

def test_check_base_is_pi_os_trixie_on_pi5(box):
    r = box().run("--check")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "판정: 기준 OS" in r.stdout
    assert "패키지 13개 모두 후보 있음" in r.stdout


def test_check_plain_debian_trixie_warns_about_missing_lgpio(box):
    r = box(pi_os=False, candidates=NO_LGPIO).run("--check")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "일반 Debian" in r.stdout
    # 판정 경고에도 lgpio 이름이 있다. 후보 목록 줄은 이 문구로 본다
    assert "저장소에 없다: python3-lgpio python3-rpi-lgpio" in r.stdout


def test_check_bookworm_warns_python(box):
    r = box(os_release=BOOKWORM, python="3.11").run("--check")
    assert r.returncode == 2, r.stdout + r.stderr
    # os= 줄에도 bookworm·3.11 이 찍힌다. 경고 문구로 본다
    assert "bookworm 이다" in r.stdout
    assert "Python 3.11 이다" in r.stdout


def test_check_noble_warns_chromium_snap(box):
    r = box(os_release=NOBLE, python="3.12", pi_os=False).run("--check")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "snap" in r.stdout


def test_check_unknown_os_warns(box):
    r = box(os_release=FEDORA, pi_os=False).run("--check")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "표에 없는 OS" in r.stdout


def test_check_other_board_warns(box):
    r = box(board="Raspberry Pi 4 Model B Rev 1.5").run("--check")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "Pi 5" in r.stdout


@pytest.mark.parametrize("kw, word", [
    ({"arch": "x86_64"}, "aarch64"),
    ({"apt": False}, "apt-get"),
    ({"systemd": False}, "systemd"),
])
def test_check_blocks(box, kw, word):
    r = box(**kw).run("--check")
    assert r.returncode == 1, r.stdout + r.stderr
    assert word in r.stdout
    assert "판정: 설치 안 함" in r.stdout


def test_block_stays_when_warnings_follow(box):
    # 노트북 모양(WSL2 Ubuntu 24.04, x86_64): 차단 뒤에 경고가 붙어도 차단이다. 경고로 내려가면 노트북에 설치한다
    b = box(arch="x86_64", os_release=NOBLE, python="3.12", pi_os=False, board=None)
    r = b.run("--check")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "판정: 설치 안 함" in r.stdout
    r = b.run()
    assert r.returncode == 1, r.stdout + r.stderr
    assert b.sudo_calls() == []


def test_check_x86_override_only_lowers_to_warning(box):
    r = box(arch="x86_64").run("--check", E111_ALLOW_UNSUPPORTED="1")
    assert r.returncode == 2, r.stdout + r.stderr


def test_check_empty_apt_lists_says_unknown_not_missing(box):
    r = box(apt_lists=False, candidates=[]).run("--check")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "apt 목록이 비어 있다" in r.stdout
    assert "저장소에 없다" not in r.stdout


def test_check_changes_nothing(box):
    b = box(pi_os=False, candidates=NO_LGPIO)
    r = b.run("--check")
    assert r.returncode == 2
    assert b.sudo_calls() == []
    assert not (b.home / "venv").exists()


def test_unknown_option_stops_before_any_change(box):
    b = box()
    r = b.run("--chekc")
    assert r.returncode == 1
    assert b.sudo_calls() == []


# ---------- 실제 실행: 기준 OS 는 엄격, 다른 OS 는 경고하고 다음 단계로 ----------

def test_run_blocked_os_stops_before_sudo(box):
    b = box(arch="x86_64")
    r = b.run()
    assert r.returncode == 1
    assert b.sudo_calls() == []


def test_run_as_root_stops_before_sudo(box):
    b = box(uid=0)
    r = b.run()
    assert r.returncode == 1
    assert "root가 아닌" in r.stderr
    assert b.sudo_calls() == []


def test_run_base_stops_when_package_has_no_candidate(box):
    b = box(candidates=NO_LGPIO)
    r = b.run()
    assert r.returncode == 1, r.stdout + r.stderr
    assert "python3-lgpio" in r.stderr
    assert not any(c.startswith("apt-get install") for c in b.sudo_calls())


def test_run_other_os_skips_missing_package_and_finishes(box):
    b = box(pi_os=False, candidates=NO_LGPIO)
    r = b.run()
    assert r.returncode == 0, r.stdout + r.stderr
    install = [c for c in b.sudo_calls() if c.startswith("apt-get install")]
    assert len(install) == 1
    assert "python3-lgpio" not in install[0]
    assert "mosquitto" in install[0]
    assert "기준 OS 와 다른 것" in r.stdout


def test_run_base_stops_when_lock_install_fails(box):
    r = box(pip_ok=False).run()
    assert r.returncode == 1, r.stdout + r.stderr
    assert "lock 설치 실패" in r.stderr


def test_run_other_os_keeps_going_when_lock_install_fails(box):
    r = box(os_release=NOBLE, python="3.12", pi_os=False, pip_ok=False).run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "lock 설치 실패" in r.stdout
    assert "5/6" in r.stdout


def test_run_base_is_unchanged_path(box):
    b = box()
    r = b.run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "기준 OS 와 다른 것" not in r.stdout
    install = [c for c in b.sudo_calls() if c.startswith("apt-get install")]
    for pkg in ALL_PKGS:
        assert pkg in install[0]


def test_script_passes_bash_syntax_check():
    subprocess.run(["bash", "-n", str(SCRIPT)], check=True, env={**os.environ})
