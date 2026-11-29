# install_units.sh 의 백엔드 전제 점검과 deploy.sh 의 검증·배포 표식 시험 (S15P31E111-233)
#
# 가짜 venv: bin/python 은 이 시험을 돌리는 파이썬을 -S 로 띄우고, PYTHONPATH 에 가짜 aiohttp·gpiozero·paho·sounddevice 를 둔다.
#   -S 라 진짜 site-packages(노트북 .venv 의 진짜 gpiozero)는 안 보인다. 점검이 보내는 -c 코드가 글자 그대로 돈다.
#   가짜 gpiozero 는 GPIOZERO_PIN_FACTORY, 없으면 factory.txt 에 적힌 이름의 공장을 만든다. 비어 있으면 BadPinFactory 를 일으킨다
#   (파이 5 에서 venv 가 lgpio 를 못 볼 때와 같다. 노트북 .venv 에서 Device.ensure_pin_factory() 로 확인한 동작).
#   LGPIOFactory 가 아니면 stderr 에 「Falling back from lgpio: <reason.txt>」를 남기고, HANG 이면 30초 멈춘다.
# 가짜 ssh: 옵션과 대상을 떼고 남은 명령을 bash -c 로 이 기계에서 돌린다. HOME 이 임시 폴더라 단말의 ~/e111 도 거기다.
# 가짜 loginctl·curl: 설치 시험이 노트북의 linger 를 켜지 않게, healthz 가 노트북에 뜬 서버를 보지 않게.
# 돌리기: .venv/bin/python -m pytest infra/scripts/tests/test_backend_venv_check.py -q

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
INSTALL_UNITS = SCRIPTS / "install_units.sh"
DEPLOY = SCRIPTS / "deploy.sh"
UNITS_SRC = SCRIPTS.parent / "systemd"

FAKE_GPIOZERO = '''\
import os
import sys
from pathlib import Path


class BadPinFactory(Exception):
    pass


class Device:
    pin_factory = None

    @staticmethod
    def ensure_pin_factory():
        site = Path(__file__).resolve().parents[1]
        # 진짜 gpiozero 처럼 환경 변수가 있으면 그 공장을 쓴다 (노트북 .venv 에서 GPIOZERO_PIN_FACTORY=mock → MockFactory 확인)
        names = {"lgpio": "LGPIOFactory", "mock": "MockFactory", "native": "NativeFactory"}
        env = os.environ.get("GPIOZERO_PIN_FACTORY")
        name = names.get(env, env) if env else (site / "factory.txt").read_text(encoding="utf-8").strip()
        if (site / "noise.txt").exists():
            print("hello from sitecustomize")   # import 중에 stdout 에 찍히는 다른 줄
        if name == "HANG":
            import time
            time.sleep(30)
        if name != "LGPIOFactory":
            # 진짜 gpiozero 2.0.1.post3 가 남기는 줄 (devices.py:300, ssafy-03 에서 본 모양)
            reason = (site / "reason.txt").read_text(encoding="utf-8")
            sys.stderr.write(f"devices.py:300: PinFactoryFallback: Falling back from lgpio: {reason}\\n")
        if not name:
            raise BadPinFactory("Unable to load any default pin factory!")
        if name == "LGPIOFactory":
            # lgpio 흉내: import 할 때 알림 파이프 이름을 LG_WD(없으면 작업 폴더)에서 지우고 새로 만든다 (파이 lgpio.py 562행)
            pipe = Path(os.environ.get("LG_WD") or ".") / ".lgd-nfy0"
            pipe.unlink(missing_ok=True)
            pipe.write_text("", encoding="utf-8")
            (site / "cwd.txt").write_text(os.getcwd(), encoding="utf-8")
        Device.pin_factory = type(name, (), {})()
'''

FAKE_SSH = '''#!/bin/bash
while [ $# -gt 0 ]; do case "$1" in -o) shift 2 ;; -t) shift ;; *) break ;; esac; done
shift
exec bash -c "$*"
'''


def write_exec(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)


def make_venv(home, *, factory="LGPIOFactory", deps=True, system_site="true", backend=True, where="e111/venv-backend",
              reason="No module named 'lgpio'", site_outside=False, deps_error=None):
    """가짜 단말 venv. factory="" 면 공장을 못 찾는다. system_site=None 이면 pyvenv.cfg 가 없다.
    site_outside=True 면 패키지가 venv 밖에서 온다 (apt 판이 채운 venv 흉내).
    deps_error 를 주면 sounddevice 를 import 할 때 그 OSError 가 난다 (libportaudio2 가 없는 단말 흉내)."""
    venv = home / where
    site = (home / "apt-dist-packages") if site_outside else (venv / "fake-site")
    venv.mkdir(parents=True, exist_ok=True)
    for name in ("paho/__init__.py", "paho/mqtt/__init__.py", "aiohttp/__init__.py"):
        (site / name).parent.mkdir(parents=True, exist_ok=True)
        (site / name).write_text("", encoding="utf-8")
    (site / "gpiozero").mkdir()
    (site / "gpiozero/__init__.py").write_text(FAKE_GPIOZERO, encoding="utf-8")
    (site / "factory.txt").write_text(factory, encoding="utf-8")
    (site / "reason.txt").write_text(reason, encoding="utf-8")
    if deps:
        body = f"raise OSError({deps_error!r})\n" if deps_error else ""
        (site / "sounddevice.py").write_text(body, encoding="utf-8")
    if system_site is not None:
        # python3 -m venv 가 쓰는 모양 그대로 (3.13, ssafy-03 의 pyvenv.cfg 와 같은 줄)
        (venv / "pyvenv.cfg").write_text(
            f"home = /usr/bin\ninclude-system-site-packages = {system_site}\nversion = 3.13.5\n", encoding="utf-8")
    write_exec(venv / "bin/python", f'#!/bin/sh\nPYTHONPATH="{site}" exec "{sys.executable}" -S "$@"\n')
    if backend:
        (home / "e111/backend").mkdir(parents=True, exist_ok=True)
    return venv


def check(device, **env):
    return device.run(INSTALL_UNITS, "--check", env=env)


def out(r):
    return r.stdout + r.stderr


# ---------- install_units.sh --check ----------
#
# 조합 (venv 가 있고 backend 폴더·의존성이 있을 때)
#   핀 공장          pyvenv.cfg 플래그   기대
#   LGPIOFactory     true               0
#   LGPIOFactory     false              0   공장으로 가른다. 플래그는 고치는 명령을 고를 때만 본다
#   못 찾음          false              1   플래그 한 줄 · 다시 만들기
#   못 찾음          true               1   apt 의 python3-lgpio
#   못 찾음          파일 없음           1   플래그 한 줄 · 다시 만들기
#   NativeFactory    true               1   이름만 다른 공장도 통과시키지 않는다
# 그 앞에서 멈추는 셋: venv 없음 · backend 폴더 없음 · 의존성 부족(venv 밖 판 포함) — 이때는 공장을 안 본다
# 유닛이 받을 GPIOZERO_PIN_FACTORY(backend.env, 없으면 systemd 사용자 환경)가 있으면 그 값으로 공장을 본다

def test_check_passes_with_lgpio_factory(device):
    make_venv(device.home)
    r = check(device)
    assert r.returncode == 0, out(r)
    assert "핀 공장 LGPIOFactory" in r.stdout


@pytest.mark.parametrize("lg_wd", [None, "e111/backend"], ids=["no-LG_WD", "LG_WD=unit-folder"])
def test_check_leaves_the_running_units_notify_pipe_alone(device, lg_wd):
    # 11/11 ssafy-03: 점검을 유닛의 작업 폴더에서 돌렸더니 lgpio 가 유닛의 .lgd-nfy0 이름을 지우고 새로 만들었다
    # (유닛의 fd 가 「(deleted)」를 가리켰다). 환경에 LG_WD 가 유닛 폴더로 잡혀 있어도 마찬가지여야 한다
    venv = make_venv(device.home)
    unit_pipe = device.home / "e111/backend/.lgd-nfy0"
    unit_pipe.write_text("unit", encoding="utf-8")
    env = {"LG_WD": str(device.home / lg_wd)} if lg_wd else {}
    r = check(device, **env)
    assert r.returncode == 0, out(r)
    assert unit_pipe.read_text(encoding="utf-8") == "unit"   # 새로 만들어졌으면 비어 있다
    used = Path((venv / "fake-site/cwd.txt").read_text(encoding="utf-8"))
    assert used.parent != device.home / "e111"
    assert not used.exists()   # 점검이 쓴 임시 폴더는 지웠다
    assert not (device.home / ".lgd-nfy0").exists()


def test_check_judges_by_factory_not_by_flag(device):
    make_venv(device.home, system_site="false")
    r = check(device)
    assert r.returncode == 0, out(r)


def test_check_fails_when_venv_hides_apt_and_gives_both_fixes(device):
    venv = make_venv(device.home, factory="", system_site="false")
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "LGPIOFactory 가 아니다 (못 찾음, 끝 코드 1)" in r.stdout   # BadPinFactory 로 파이썬이 1 로 끝난다
    assert f"sed -i 's/^include-system-site-packages *=.*/include-system-site-packages = true/' {venv}/pyvenv.cfg" in r.stdout
    assert f"mv {venv} {venv}.old && python3 -m venv --system-site-packages {venv} && " in r.stdout
    assert "sudo apt install" not in r.stdout


def test_flag_fix_command_turns_the_flag_on(device):
    # 경고가 내는 한 줄을 그대로 돌리면 python3 -m venv 가 쓴 pyvenv.cfg 의 플래그가 true 가 된다
    venv = make_venv(device.home, factory="", system_site="false")
    line = next(s for s in check(device).stdout.splitlines() if "sed -i" in s)
    sed, lock = line[line.index("sed -i"):].split(" && ", 1)
    assert "--require-hashes --force-reinstall" in lock   # 플래그를 바꾼 뒤 lock 을 venv 안에 다시 깐다
    subprocess.run(["bash", "-c", sed], check=True)
    cfg = (venv / "pyvenv.cfg").read_text(encoding="utf-8")
    assert "include-system-site-packages = true\n" in cfg
    assert "version = 3.13.5" in cfg
    # 플래그가 서면 다음 점검은 apt 쪽을 가리킨다 (가짜 공장은 여전히 못 찾는다)
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "sudo apt install python3-lgpio" in r.stdout


def test_check_with_system_site_points_to_apt(device):
    make_venv(device.home, factory="", system_site="true")
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "sudo apt install python3-lgpio" in r.stdout
    assert "sed -i" not in r.stdout


def test_check_without_pyvenv_cfg_gives_both_fixes(device):
    make_venv(device.home, factory="", system_site=None)
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "sed -i" in r.stdout
    assert "python3 -m venv --system-site-packages" in r.stdout


def test_check_rejects_other_factory(device):
    make_venv(device.home, factory="NativeFactory")
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "LGPIOFactory 가 아니다 (NativeFactory)" in r.stdout


def test_check_without_venv_suggests_system_site(device):
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "venv 없음" in r.stdout
    assert f"python3 -m venv --system-site-packages {device.home}/e111/venv-backend && " in r.stdout


def test_check_without_backend_folder(device):
    make_venv(device.home, backend=False)
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "backend 없음" in r.stdout
    assert "핀 공장" not in r.stdout


def test_check_with_missing_deps_stops_before_factory(device):
    make_venv(device.home, deps=False)
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "의존성 부족" in r.stdout
    assert "핀 공장" not in r.stdout


def test_check_shows_lgpio_reason_and_skips_apt_advice_when_lgpio_is_there(device):
    # lgpio 는 보이는데 못 여는 경우 (권한 등). apt 설치를 권하면 아무것도 안 바뀐다 — 이유 줄을 보인다
    make_venv(device.home, factory="", system_site="true", reason="can not open gpiochip")
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "Falling back from lgpio: can not open gpiochip" in r.stdout
    assert "sudo apt install" not in r.stdout
    assert "위 줄이 이유다" in r.stdout


def test_check_shows_lgpio_reason_with_apt_advice_when_module_is_missing(device):
    make_venv(device.home, factory="", system_site="true")
    r = check(device)
    assert "Falling back from lgpio: No module named 'lgpio'" in r.stdout
    assert "sudo apt install python3-lgpio" in r.stdout


def test_check_gives_up_after_the_time_limit(device):
    # 공장 확인이 멈추면 deploy.sh 검증도 같이 멈춘다. 시간을 넘기면 실패로 끝낸다
    make_venv(device.home, factory="HANG")
    r = check(device, E111_PINCHECK_TIMEOUT="1")
    assert r.returncode == 1, out(r)
    assert "1초 안에 안 끝났다" in r.stdout


def test_check_ignores_pin_factory_from_the_callers_shell(device):
    # 유닛은 부른 사람의 셸 환경을 안 받는다. 셸에 mock 이 잡혀 있어도 유닛이 고를 공장을 본다
    make_venv(device.home)
    r = check(device, GPIOZERO_PIN_FACTORY="mock")
    assert r.returncode == 0, out(r)
    assert "핀 공장 LGPIOFactory" in r.stdout


def backend_env(device, line):
    env_file = device.home / ".config/e111/backend.env"
    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text(f'E111_BACKEND_ARGS="--log"\n{line}\n', encoding="utf-8")


def user_manager_env(device, line):
    # systemctl --user show-environment 만 답하는 가짜. 나머지 동사는 없다 (--check 는 안 부른다)
    write_exec(device.bin / "systemctl", f'#!/bin/sh\n[ "$2" = show-environment ] && echo "{line}"\nexit 0\n')


@pytest.mark.parametrize("line", ["GPIOZERO_PIN_FACTORY=lgpio", 'export GPIOZERO_PIN_FACTORY="lgpio"'])
def test_check_uses_the_factory_the_unit_gets_from_backend_env(device, line):
    # 유닛은 backend.env 를 EnvironmentFile 로 읽는다. lgpio 로 정해 두면 유닛도 LGPIOFactory 다 — 떨어뜨리지 않는다
    make_venv(device.home, factory="")   # 기본 순서로는 못 찾는 venv. 값이 넘어가야만 통과한다
    backend_env(device, line)
    r = check(device)
    assert r.returncode == 0, out(r)
    assert "핀 공장 LGPIOFactory (GPIOZERO_PIN_FACTORY=lgpio)" in r.stdout


def test_check_fails_when_backend_env_picks_another_factory(device):
    make_venv(device.home)
    backend_env(device, "GPIOZERO_PIN_FACTORY=mock")
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "LGPIOFactory 가 아니다 (MockFactory)" in r.stdout
    assert "GPIOZERO_PIN_FACTORY=mock 로 고른다" in r.stdout
    assert "sed -i" not in r.stdout and "sudo apt" not in r.stdout


def test_check_reads_the_systemd_user_environment_too(device):
    make_venv(device.home)
    user_manager_env(device, "GPIOZERO_PIN_FACTORY=mock")
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "(MockFactory)" in r.stdout


def test_check_prefers_backend_env_over_the_systemd_user_environment(device):
    # 유닛의 EnvironmentFile 이 사용자 매니저 환경보다 앞선다
    make_venv(device.home, factory="")
    user_manager_env(device, "GPIOZERO_PIN_FACTORY=mock")
    backend_env(device, "GPIOZERO_PIN_FACTORY=lgpio")
    r = check(device)
    assert r.returncode == 0, out(r)


def test_check_reads_only_the_last_line_of_stdout(device):
    make_venv(device.home)
    (device.home / "e111/venv-backend/fake-site/noise.txt").write_text("", encoding="utf-8")
    r = check(device)
    assert r.returncode == 0, out(r)


def test_check_fails_when_deps_come_from_outside_the_venv(device):
    # venv 가 apt 를 보면 venv 에 없는 것은 apt 판이 채운다 (apt gpiozero 2.0.1 ≠ lock 2.0.1.post3). 통과시키지 않는다
    make_venv(device.home, site_outside=True)
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "venv 밖에서 온다: aiohttp gpiozero paho.mqtt sounddevice" in r.stdout
    assert "--require-hashes --force-reinstall" in r.stdout
    assert "핀 공장" not in r.stdout


def test_check_shows_the_import_error_when_a_dep_fails_to_load(device):
    # libportaudio2 가 없으면 sounddevice 가 OSError 를 낸다. 「부족」만 말하면 lock 을 다시 깔아도 그대로다 — 진짜 이유를 보인다
    make_venv(device.home, deps_error="PortAudio library not found")
    r = check(device)
    assert r.returncode == 1, out(r)
    assert "OSError: PortAudio library not found" in r.stdout


def test_check_venv_can_be_pointed_elsewhere(device):
    # 기기 확인용: 단말 유닛의 venv 를 안 건드리고 다른 venv 를 본다
    other = make_venv(device.home, factory="", system_site="false", where="ljb/venv-nosys")
    r = check(device, E111_BACKEND_VENV=str(other))
    assert r.returncode == 1, out(r)
    assert f"{other}/pyvenv.cfg" in r.stdout


def test_install_warns_on_factory_and_still_goes_on(device, tmp_path):
    # 설치는 점검에서 멈추지 않는다 (전과 같다). 경고를 내고 시작 단계까지 간다
    # 스크립트를 임시 폴더로 옮겨 돌린다. 설치는 제 옆의 kiosk.sh 에 실행 권한을 주는데, 저장소에서 돌리면 저장소 파일이 바뀐다
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(INSTALL_UNITS, scripts / "install_units.sh")
    write_exec(scripts / "kiosk.sh", "#!/bin/sh\n")
    write_exec(device.bin / "loginctl", "#!/bin/sh\necho yes\n")
    make_venv(device.home, factory="", system_site="false")
    r = device.run(scripts / "install_units.sh", "--no-kiosk", env={"E111_UNITS_SRC": str(UNITS_SRC), "USER": "ssafy-00"})
    assert r.returncode == 0, out(r)
    assert "LGPIOFactory 가 아니다" in r.stdout
    assert "== 시작" in r.stdout


# ---------- deploy.sh ----------

@pytest.fixture
def src(device, tmp_path):
    """보낼 폴더. git 저장소가 아니다 (화면 앱을 빌드한 사본처럼)."""
    write_exec(device.bin / "ssh", FAKE_SSH)
    write_exec(device.bin / "curl", "#!/bin/sh\nexit 7\n")
    root = tmp_path / "src"
    (root / "infra/scripts").mkdir(parents=True)
    shutil.copy(INSTALL_UNITS, root / "infra/scripts/install_units.sh")
    (root / "backend").mkdir()
    (root / "backend/main.py").write_text("", encoding="utf-8")
    if shutil.which("git"):
        inside = subprocess.run(["git", "-C", str(root), "rev-parse", "--git-dir"], capture_output=True)
        assert inside.returncode != 0, "임시 폴더가 git 저장소 안에 있다 — 이 시험의 전제가 깨졌다"
    return root


def deploy(device, src, *args):
    return device.run(DEPLOY, "--target", "ssafy-00@fake", "--src", src, "--no-restart", *args)


def stamp(device):
    lines = (device.home / "e111/DEPLOYED").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines)


def test_deploy_from_non_git_folder_writes_stamp_and_verifies(device, src):
    make_venv(device.home)
    r = deploy(device, src)
    assert r.returncode == 0, out(r)
    got = stamp(device)
    assert got["git"].strip() == "none"
    assert got["dirty"] == "?"
    assert got["paths"] == "infra backend"
    assert "핀 공장 LGPIOFactory" in r.stdout
    assert "rc=0" in r.stdout


def test_deploy_fails_with_rc5_when_factory_missing(device, src):
    make_venv(device.home, factory="", system_site="false")
    r = deploy(device, src)
    assert r.returncode == 5, out(r)
    assert "백엔드 전제 부족" in r.stdout
    assert "sed -i" in r.stdout
    # 검증은 전송·기록 뒤다. 실패해도 기록은 남는다
    assert stamp(device)["dirty"] == "?"


def test_deploy_fails_when_check_script_is_not_there(device, src):
    # 못 본 것을 통과로 치지 않는다
    (src / "infra/scripts/install_units.sh").unlink()
    make_venv(device.home)
    r = deploy(device, src)
    assert r.returncode == 5, out(r)


def test_deploy_names_stale_infra_when_check_is_unknown(device, src):
    # --paths 에 infra 가 없으면 단말에는 -233 전 install_units.sh 가 남는다. 그건 --check 를 모른다
    write_exec(src / "infra/scripts/install_units.sh", '#!/bin/bash\necho "unknown: $1"; exit 2\n')
    make_venv(device.home)
    r = deploy(device, src)
    assert r.returncode == 5, out(r)
    assert "unknown: --check" in r.stdout
    assert "-233 전 판" in r.stdout


def test_deploy_no_verify_skips_the_check(device, src):
    make_venv(device.home, factory="")
    r = deploy(device, src, "--no-verify")
    assert r.returncode == 0, out(r)
    assert "백엔드 전제" not in r.stdout


@pytest.mark.skipif(shutil.which("git") is None, reason="git 이 없다 (CI python 이미지)")
def test_deploy_from_git_repo_records_commit_and_dirty_count(device, src):
    git = ["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "init", "-q", "-b", "develop"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "x"], check=True)
    (src / "backend/untracked.py").write_text("", encoding="utf-8")
    head = subprocess.run([*git, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    make_venv(device.home)
    r = deploy(device, src)
    assert r.returncode == 0, out(r)
    got = stamp(device)
    assert got["git"] == f"{head} develop"
    assert got["dirty"] == "1"


# ---------- e111 deploy (노트북 명령) ----------

STUB_DEPLOY = '''#!/bin/bash
cat >/dev/null   # ssh 처럼 표준 입력을 끝까지 읽는다
echo "$*" >> "$CALLS"
case "$*" in *ssafy-01@*) exit 5 ;; esac
'''


@pytest.fixture
def e111(tmp_path):
    """e111 을 임시 폴더로 옮기고 옆에 가짜 deploy.sh 를 둔다. 단말 둘(1호기 · 2호기)."""
    bin_dir = tmp_path / "e111bin"
    bin_dir.mkdir()
    shutil.copy(SCRIPTS / "e111", bin_dir / "e111")
    write_exec(bin_dir / "deploy.sh", STUB_DEPLOY)
    hosts = tmp_path / "hosts.json"
    hosts.write_text('[\n  {"label": "1호기", "host": "10.0.0.1", "user": "ssafy-01"},\n'
                     '  {"label": "2호기", "host": "10.0.0.2", "user": "ssafy-02"}\n]\n', encoding="utf-8")
    calls = tmp_path / "calls.log"

    def run(*args):
        r = subprocess.run(["bash", str(bin_dir / "e111"), *args], capture_output=True, text=True, timeout=30,
                           stdin=subprocess.DEVNULL, env={**os.environ, "E111_HOSTS": str(hosts), "CALLS": str(calls)})
        return r, (calls.read_text(encoding="utf-8").splitlines() if calls.exists() else [])
    return run


def test_e111_deploy_all_goes_on_after_a_failed_device(e111):
    # 1호기가 rc=5 여도 2호기까지 간다. 끝 코드는 처음 실패한 단말의 것
    # 전에는 set -e 아래 「targets | while」 이라 1호기에서 끝났고, 성공했어도 ssh 가 남은 줄을 읽어 갔다
    r, calls = e111("deploy", "all", "--no-restart")
    assert [c.split()[1] for c in calls] == ["ssafy-01@10.0.0.1", "ssafy-02@10.0.0.2"], out(r)
    assert all(c.endswith("--no-restart") for c in calls)
    assert r.returncode == 5, out(r)
    assert "1호기 끝 코드 5" in r.stdout


def test_e111_deploy_one_device_passes_its_code_through(e111):
    r, calls = e111("deploy", "2")
    assert r.returncode == 0, out(r)
    assert len(calls) == 1


def test_e111_deploy_unknown_device_fails_without_deploying(e111):
    r, calls = e111("deploy", "9")
    assert r.returncode != 0, out(r)
    assert "단말 못 찾음" in r.stderr
    assert calls == []


def test_e111_deploy_all_with_no_devices_does_nothing(e111, tmp_path):
    # 목록이 비어도 here-string 은 빈 줄 하나를 준다. 빈 --target 으로 deploy.sh 를 부르지 않는다
    (tmp_path / "hosts.json").write_text("[\n]\n", encoding="utf-8")
    r, calls = e111("deploy", "all")
    assert r.returncode == 0, out(r)
    assert calls == []
