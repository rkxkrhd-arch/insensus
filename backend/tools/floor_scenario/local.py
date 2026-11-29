# local.py: 노트북에서 브로커 1 + 단말 3 으로 무인 시나리오를 돌리고 판정한다 (S15P31E111-156)
#
#   cd backend && ../.venv/bin/python -m tools.floor_scenario.local [--out 폴더]
#   Pi 에 올리기 전에 이것이 PASS 여야 한다. 세 단말은 Pi 와 같은 feeder.py 로 돈다.
#
# 브로커는 빈 포트에 새로 띄운다(127.0.0.1 만, persistence false, max_keepalive 10 = Pi 의 e111.conf 와 같은 값).
# 단말은 XDG_CONFIG_HOME=<폴더>/xdg 로 돌아 이 PC 의 단말 설정 파일을 읽지 않는다.

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from tools.floor_scenario import judge
from tools.floor_scenario.feeder import BACKEND
from tools.floor_scenario.plan import END, WHO

MOSQUITTO = os.environ.get("E111_MOSQUITTO") or shutil.which("mosquitto") or "/usr/sbin/mosquitto"
READY = 30  # 초. 노트북에서는 세 단말이 몇 초 안에 붙는다


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_port(port, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def main(argv=None):
    p = argparse.ArgumentParser(description="노트북에서 브로커 + 단말 3 으로 발언권 시나리오 S1~S11 (S15P31E111-156)")
    p.add_argument("--out", type=Path, default=Path.home() / "e111-s156" / f"local-{datetime.now():%Y%m%d-%H%M%S}")
    a = p.parse_args(argv)
    out = a.out.expanduser()
    (out / "xdg").mkdir(parents=True, exist_ok=True)
    port = free_port()
    conf = out / "broker.conf"
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\nmax_keepalive 10\n"
                    "log_dest stdout\nconnection_messages true\nlog_timestamp_format %Y-%m-%dT%H:%M:%S\n")
    with open(out / "broker.log", "a") as blog:
        broker = subprocess.Popen([MOSQUITTO, "-c", str(conf)], stdout=blog, stderr=subprocess.STDOUT)
    feeders = []
    try:
        if not wait_port(port):
            print(f"브로커가 {port} 에 안 떴다: {out / 'broker.log'}", file=sys.stderr)
            return 2
        env = dict(os.environ, XDG_CONFIG_HOME=str(out / "xdg"), PYTHONDONTWRITEBYTECODE="1")
        for who in WHO:
            cmd = [sys.executable, "-m", "tools.floor_scenario.feeder", "--who", who, "--host", "127.0.0.1",
                   "--port", str(port), "--out", str(out), "--ready", str(READY)]
            feeders.append(subprocess.Popen(cmd, cwd=BACKEND, env=env))
        print(f"돌리는 중: 약 {END + 5}초. 로그 {out}", file=sys.stderr)
        for f in feeders:
            f.wait(timeout=READY + 60 + END + 30)
    finally:
        for f in feeders:
            if f.poll() is None:
                f.send_signal(signal.SIGINT)  # feeder 가 단말을 정상 종료하고 meta 를 쓴다
                f.wait(10)
        broker.terminate()
        broker.wait(5)
    return judge.main([str(out)])


if __name__ == "__main__":
    sys.exit(main())
