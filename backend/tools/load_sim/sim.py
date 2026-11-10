# sim.py: 가상 단말 N대 부하 도구 (S15P31E111-140, 분담안 A-12 가상 단말, T-NET-06)
#
# 돌려 보기 (backend/ 에서 모듈로 실행한다. control.node 와 같은 방식)
#   cd backend && ../.venv/bin/python -m tools.load_sim --n 10 --rounds 5 --utts 5
#   ... --barge-every 2                 라운드 2번째마다 발화 중간에 진행자가 끼어든다
#   ... --host 10.42.0.1 --port 1883    그 브로커를 쓴다(Pi 실측). 안 주면 빈 포트에 mosquitto 를 직접 띄운다
#   ⚠️ 다른 브로커를 쓸 때 거기서 진짜 진행자 단말이 돌고 있으면 floor/state 가 섞인다. 토픽이 하나다
#
# 단말 프로그램(control.node)은 고치지 않고 --log 를 켜서 그대로 띄운다. 조종은 표준 입력으로만 한다(가짜 B 의 명령과 발화 줄).
# 줄을 보낸 뒤에는 그 결과 줄(표준 오류)을 기다리고 다음으로 간다. 시간 초과는 실패로 적고 시나리오를 거기서 멈춘다.
#
#   준비      브로커 → 진행자 sim-01 → 참여자 sim-02 … 모두 "나: 세션 대기"
#   시작      진행자 /start → 모두 "나: 대기"
#   라운드    참여자 하나(차례로 돈다) /btn → 진행자 /grant → 참여자 발화 U개 → 참여자 /btn(반납)
#   끼어들기  발화 절반이 모두에게 닿은 뒤 진행자 /btn → 참여자는 나머지를 바로 친다(회수와 경합)
#             → 진행자 발화 U개 → 진행자 /btn(반납)
#   다 받기   보낸 발화가 받아야 할 단말에 모두 닿을 때까지 기다린다(--drain 초까지). 남은 것은 유실로 센다
#   끝        진행자 /end → 모두 SIGINT(정상 종료, offline 을 보낸다) → 브로커를 끈다
#
# 출력 폴더(--out, 없으면 임시 폴더 아래 e111-load/시각)에 원본 로그와 summary.json · summary.md 를 남긴다 (count.py)
# 종료 코드: 0 문제 없음 · 1 유실·중복·순서 뒤바뀜·브로커 끊김·끼어들기 직후가 아닌 겹친 발언 · 2 시나리오 실패(시간 초과, 단말이 먼저 끝남)

import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from control.floor_link import MODERATOR, PARTICIPANT
from control.settings import COMMON_PATH
from tools.load_sim.count import delivery, parse, problems, write_summary

BACKEND = Path(__file__).resolve().parents[2]
E111_CONF = BACKEND.parent / "infra/scripts/mosquitto/e111.conf"  # 단말 브로커와 같은 설정. listener 만 바꾼다
MOSQUITTO = shutil.which("mosquitto") or "/usr/sbin/mosquitto"
LOCAL = "127.0.0.1"
STOP_WAIT = 5  # SIGINT 뒤 기다리는 초. 넘으면 SIGKILL 하고 실패로 적는다
POLL = 0.05  # 브로커 포트와 다 받기를 다시 보는 간격 (초)

# node.py 가 표준 오류에 찍는 줄
SESSION_WAIT = r"^나: 세션 대기$"
IDLE = r"^나: 대기$"
SPEAKING = r"^나: 발언 중$"
SENT = r"^보냄 #\d+:"
SENT_OR_NOT = r"^(보냄 #|못 보냄|연결 없음 #)"  # 회수와 겹친 발화. 마이크가 닫혔으면 가짜 B 가 "못 보냄: 마이크 닫힘"


class ScenarioError(Exception):
    """기다린 줄이 안 나왔다. 시나리오를 멈춘다."""


class Broker:
    """빈 포트에 띄우는 mosquitto. 127.0.0.1 만 듣는다. persistence false · max_keepalive 10 은 e111.conf 값 그대로다."""

    def __init__(self, run_dir):
        with socket.socket() as s:
            s.bind((LOCAL, 0))
            self.port = s.getsockname()[1]
        lines = [f"listener {self.port} {LOCAL}" if line.startswith("listener ") else line
                 for line in E111_CONF.read_text(encoding="utf-8").splitlines()]
        self.conf = run_dir / "broker.conf"
        self.conf.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.log = open(run_dir / "broker.log", "w", encoding="utf-8")
        self.proc = None

    def start(self, timeout):
        self.proc = subprocess.Popen([MOSQUITTO, "-c", str(self.conf)], stdout=self.log, stderr=subprocess.STDOUT)
        end = time.monotonic() + timeout
        while True:
            try:
                socket.create_connection((LOCAL, self.port), timeout=POLL).close()
                return
            except OSError:
                if time.monotonic() > end or self.proc.poll() is not None:
                    raise ScenarioError(f"mosquitto 가 {LOCAL}:{self.port} 에서 안 뜸 (종료 코드 {self.proc.poll()})")
                time.sleep(POLL)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=STOP_WAIT)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.log.close()


class Device:
    """control.node 프로세스 하나. 표준 출력·오류를 줄마다 읽은 시각(mono_ns)과 함께 파일과 메모리에 남긴다."""

    def __init__(self, name, role, lang, host, port, run_dir, actions):
        self.name = name
        self.lang = lang
        self._actions = actions
        xdg = run_dir / "xdg" / name  # 빈 폴더. 이 PC 의 단말 설정 파일을 읽지 않게 한다
        xdg.mkdir(parents=True)
        env = {**os.environ, "XDG_CONFIG_HOME": str(xdg), "PYTHONDONTWRITEBYTECODE": "1"}
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "control.node", "--name", name, "--role", role, "--lang", lang,
             "--host", host, "--port", str(port), "--log"],
            cwd=BACKEND, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8",
        )
        self.out, self.err = [], []  # (읽은 시각, 줄)
        self._cv = threading.Condition()
        self._pumps = [
            threading.Thread(target=self._pump, args=(self.proc.stdout, self.out, run_dir / f"{name}.out"), daemon=True),
            threading.Thread(target=self._pump, args=(self.proc.stderr, self.err, run_dir / f"{name}.err"), daemon=True),
        ]
        for t in self._pumps:
            t.start()

    def _pump(self, stream, lines, path):
        with open(path, "w", encoding="utf-8") as f:
            for line in stream:
                ns = time.monotonic_ns()  # 단말의 mono_ns 와 같은 시계다 (한 PC)
                text = line.rstrip("\n")
                f.write(f"{ns}\t{text}\n")
                f.flush()
                with self._cv:
                    lines.append((ns, text))
                    self._cv.notify_all()
        with self._cv:
            self._cv.notify_all()  # 끝났다. 기다리는 쪽이 종료 코드를 보게

    def mark(self):
        """지금까지 읽은 표준 오류 줄 수. wait 의 since 로 쓴다."""
        with self._cv:
            return len(self.err)

    def type(self, line):
        self._actions.write(f"{time.monotonic_ns()}\t{self.name}\t{line}\n")
        self._actions.flush()
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def wait(self, pattern, since, timeout, count=1):
        """since 번째 줄부터 pattern 에 맞는 표준 오류 줄이 count 개 나올 때까지 기다린다."""
        rx = re.compile(pattern)
        end = time.monotonic() + timeout
        with self._cv:
            while True:
                hits = sum(1 for _, text in self.err[since:] if rx.search(text))
                if hits >= count:
                    return
                if self.proc.poll() is not None:
                    raise ScenarioError(f"{self.name} 이 먼저 끝남 (종료 코드 {self.proc.returncode}), 기다리던 줄 '{pattern}'")
                left = end - time.monotonic()
                if left <= 0:
                    last = self.err[-1][1] if self.err else "-"
                    raise ScenarioError(
                        f"{self.name}: '{pattern}' {count}번이 {timeout:g}초 안에 안 나옴 ({hits}번 나옴, 마지막 줄: {last})"
                    )
                self._cv.wait(left)

    def log(self):
        """지금까지 읽은 줄을 count.Log 로."""
        with self._cv:
            return parse(list(self.out), list(self.err))

    def interrupt(self):
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)

    def finish(self):
        """interrupt 뒤에 부른다. 정상 종료(종료 코드 0)면 True. STOP_WAIT 초 넘으면 SIGKILL."""
        try:
            code = self.proc.wait(timeout=STOP_WAIT)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            code = self.proc.wait()
        for t in self._pumps:
            t.join(timeout=STOP_WAIT)
        self.proc.stdin.close()
        return code == 0


def utterance(device, r, i):
    return f"{device.name} 라운드 {r + 1} 발화 {i + 1}" if device.lang == "ko" else f"{device.name} round {r + 1} utterance {i + 1}"


def say(device, r, indices, timeout):
    """발화를 한꺼번에 치고, 모두 "보냄 #" 이 찍힐 때까지 기다린다."""
    m = device.mark()
    for i in indices:
        device.type(utterance(device, r, i))
    device.wait(SENT, m, timeout, count=len(indices))


def scenario(mod, parts, args):
    """시작 → 라운드 → (끼어들기). 끝내기와 다 받기는 부르는 쪽이 한다."""
    t = args.timeout
    marks = [(d, d.mark()) for d in (mod, *parts)]
    mod.type("/start")
    for d, m in marks:
        d.wait(IDLE, m, t)

    for r in range(args.rounds):
        p = parts[r % len(parts)]
        name = re.escape(p.name)
        barge = args.barge_every and (r + 1) % args.barge_every == 0

        m = mod.mark()
        p.type("/btn")
        mod.wait(rf"^발언권: request {name} ", m, t)
        m = p.mark()
        mod.type(f"/grant {p.name}")
        p.wait(SPEAKING, m, t)

        first = max(1, args.utts // 2) if barge else args.utts
        say(p, r, range(first), t)
        if not barge:
            m = mod.mark()
            p.type("/btn")
            mod.wait(rf"^발언권: release {name} self", m, t)
            continue

        drain((mod, *parts), args.drain)  # 앞 절반은 회수 전에 닿게 한다. 회수와 겹치는 것은 뒤 절반만이다
        mm, pm = mod.mark(), p.mark()
        mod.type("/btn")
        for i in range(first, args.utts):
            p.type(utterance(p, r, i))  # 회수보다 늦게 닿은 단말은 barge_in 으로 버리고, 먼저 닿은 단말은 재생한다
        mod.wait(rf"^발언권: revoke {name} barge_in", mm, t)
        mod.wait(SPEAKING, mm, t)
        p.wait(IDLE, pm, t)
        p.wait(SENT_OR_NOT, pm, t, count=args.utts - first)
        say(mod, r, range(args.utts), t)
        m = mod.mark()
        mod.type("/btn")
        mod.wait(rf"^발언권: release {re.escape(mod.name)} self", m, t)


def drain(devices, timeout):
    """보낸 발화가 받아야 할 단말 모두에 닿을 때까지 기다린다. 못 닿은 수를 돌려준다."""
    end = time.monotonic() + timeout
    while True:
        rows = delivery({d.name: d.log() for d in devices})
        left = sum(row["missing"] for row in rows.values())
        if left == 0 or time.monotonic() > end:
            return left
        time.sleep(POLL)


def code_version():
    """브랜치@커밋. 커밋 안 한 변경이 있으면 표시한다."""
    def git(*a):
        return subprocess.run(["git", "-C", str(BACKEND), *a], capture_output=True, text=True).stdout.strip()
    try:
        dirty = " (커밋 안 한 변경 있음)" if git("status", "--porcelain") else ""
        return f"{git('rev-parse', '--abbrev-ref', 'HEAD')}@{git('rev-parse', '--short', 'HEAD')}{dirty}"
    except OSError:
        return "?"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="가상 단말 N대 부하 시험 (S15P31E111-140)")
    parser.add_argument("--n", type=int, default=10)  # 단말 수 = 진행자 1 + 참여자 N-1
    parser.add_argument("--rounds", type=int, default=5)  # 참여자 발언 수. 참여자를 차례로 돈다
    parser.add_argument("--utts", type=int, default=5)  # 발언 하나의 발화 수
    parser.add_argument("--barge-every", type=int, default=0)  # 라운드 몇 번째마다 끼어드나. 0 이면 안 한다
    parser.add_argument("--host")  # 주면 그 브로커를 쓴다
    parser.add_argument("--port", type=int, default=1883)  # --host 와 같이
    parser.add_argument("--timeout", type=float, default=10.0)  # 결과 줄 하나를 기다리는 초
    parser.add_argument("--drain", type=float, default=5.0)  # 다 받기를 기다리는 초
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.n < 2:
        parser.error("--n 은 2 이상이다 (진행자 1 + 참여자 1)")
    if args.rounds < 0 or args.utts < 1 or args.barge_every < 0:
        parser.error("--rounds 는 0 이상, --utts 는 1 이상, --barge-every 는 0 이상이다")
    return args


def main(argv=None):
    args = parse_args(argv)
    out = args.out or Path(tempfile.gettempdir()) / "e111-load" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=False)  # 지난 실행과 섞지 않는다

    names = [f"sim-{i:02d}" for i in range(1, args.n + 1)]
    langs = {name: "en" if i % 2 else "ko" for i, name in enumerate(names)}  # 진행자 ko, 참여자 en·ko 번갈아
    meta = {
        "n": args.n, "rounds": args.rounds, "utts": args.utts, "barge_every": args.barge_every,
        "moderator": names[0], "code": code_version(), "started": datetime.now().astimezone().isoformat(timespec="seconds"),
        "common": str(COMMON_PATH) if COMMON_PATH.exists() else None,  # node 가 --common 기본값으로 읽는 파일. 노트북에는 없다
        "devices": [{"name": n, "role": MODERATOR if i == 0 else PARTICIPANT, "lang": langs[n]} for i, n in enumerate(names)],
        "failures": [],
    }

    broker, devices = None, []
    actions = open(out / "actions.log", "w", encoding="utf-8")  # 띄우는 쪽이 친 줄: mono_ns<탭>단말<탭>줄
    try:
        if args.host is None:
            broker = Broker(out)
            broker.start(args.timeout)
            host, port = LOCAL, broker.port
            meta["broker"] = f"{host}:{port} (이 도구가 띄운 mosquitto, e111.conf)"
        else:
            host, port = args.host, args.port
            meta["broker"] = f"{host}:{port}"

        def start(name, role):
            device = Device(name, role, langs[name], host, port, out, actions)
            devices.append(device)
            return device

        mod = start(names[0], MODERATOR)
        mod.wait(SESSION_WAIT, 0, args.timeout)  # 진행자의 floor_state 가 retained 로 남은 뒤에 참여자를 띄운다
        parts = [start(name, PARTICIPANT) for name in names[1:]]
        for p in parts:
            p.wait(SESSION_WAIT, 0, args.timeout)

        scenario(mod, parts, args)
        meta["undelivered_after_drain"] = drain(devices, args.drain)
        marks = [(d, d.mark()) for d in devices]
        mod.type("/end")
        for d, m in marks:
            d.wait(SESSION_WAIT, m, args.timeout)
    except ScenarioError as e:
        meta["failures"].append(str(e))
    finally:
        for d in devices:
            d.interrupt()
        killed = [d.name for d in devices if not d.finish()]
        if killed:
            meta["failures"].append(f"정상 종료 안 됨: {', '.join(killed)}")
        if broker:
            broker.stop()
        actions.close()
        (out / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary = write_summary(out)
    print((out / "summary.md").read_text(encoding="utf-8"))
    print(out)
    if meta["failures"]:
        return 2
    return 1 if problems(summary) else 0


if __name__ == "__main__":
    sys.exit(main())
