# conftest.py: 가짜 단말 하나를 임시 폴더에 만든다 (S15P31E111-65)
# 진짜 명령 대신 fake_system.py 를 PATH 앞에 둔다. /etc 는 E111_ROOT 아래로 옮겨 노트북 설정을 건드리지 않는다.

import json
import os
import stat
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
FAKE_NAMES = ("sudo", "systemctl", "nmcli", "id", "tcpdump", "ss", "ip", "ping", "journalctl")
# 가짜 sudo 는 적고 넘기기만 한다(fake_system.py 의 sudo 와 같은 동작). python3 으로 두면 `sudo X` 한 번에 python3 이 두 번 뜬다.
# offline_lockdown.sh 는 유닛마다 sudo systemctl 을 불러 시험 시간의 큰 몫이 이 시작 시간이었다 (-214)
FAKE_SUDO = '#!/bin/sh\nprintf "%s\\n" "sudo${1+ $*}" >>"$FAKE_STATE/calls.log"\n[ "${1:-}" = -v ] && exit 0\nexec "$@"\n'


class FakeDevice:
    def __init__(self, tmp_path):
        self.root = tmp_path / "root"
        self.home = tmp_path / "home"
        self.state_dir = tmp_path / "state"
        self.bin = tmp_path / "bin"
        for d in (self.root, self.home, self.state_dir, self.bin):
            d.mkdir()
        for name in FAKE_NAMES:
            path = self.bin / name
            body = FAKE_SUDO if name == "sudo" else f'#!/bin/sh\nFAKE_NAME={name} exec python3 -I -S "{HERE / "fake_system.py"}" "$@"\n'
            path.write_text(body, encoding="utf-8")
            path.chmod(path.stat().st_mode | stat.S_IXUSR)
        self.save({})

    def env(self, **extra):
        return {
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "HOME": str(self.home),
            "FAKE_STATE": str(self.state_dir),
            "E111_ROOT": str(self.root),
            "LANG": "C.UTF-8",
            "E111_CAPTURE_SETTLE": "0.1",   # offline_capture.sh 의 고정 기다림 1초 ×2 를 줄인다. 가짜 tcpdump 는 기다릴 것이 없다 (-214)
            **extra,
        }

    def save(self, state):
        (self.state_dir / "state.json").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    def load(self):
        return json.loads((self.state_dir / "state.json").read_text(encoding="utf-8"))

    def update(self, **fields):
        state = self.load()
        state.update(fields)
        self.save(state)

    def unit(self, scope, name):
        return self.load()["units"][scope][name]

    def calls(self):
        path = self.state_dir / "calls.log"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def clear_calls(self):
        (self.state_dir / "calls.log").write_text("", encoding="utf-8")

    def run(self, script, *args, env=None, timeout=60, cwd=None):
        return subprocess.run(
            ["bash", str(script), *map(str, args)],
            capture_output=True, text=True, timeout=timeout, env=self.env(**(env or {})), cwd=cwd,
        )


@pytest.fixture
def device(tmp_path):
    return FakeDevice(tmp_path)
