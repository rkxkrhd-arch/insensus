# feeder.py: 단말 프로그램 하나를 띄우고 시각표(plan.py)대로 가짜 B 표준 입력을 넣는다 (S15P31E111-156)
#
# Pi 마다 하나씩 돌린다. 노트북에서는 local.py 가 브로커와 함께 셋을 띄운다.
#   cd ~/e111/backend && ~/e111/venv-backend/bin/python -m tools.floor_scenario.feeder --who mod --host <브로커> --out <폴더>
# 단말 프로그램은 python -m control.node --log 다(가짜 B). 실물 버튼·마이크·LED 는 쓰지 않는다.
#
# 순서: 단말을 켠다 → (진행자) 참여자 둘의 online 을 보고 /screen start → 모두 session_start 줄로 T0 를 잡는다
#       → T0 + T 마다 Step 하나 → T0 + END 에 정상 종료
#
# <폴더>/<단말>.log 한 줄 = "벽시계 단조초 표시| 본문". 단조초는 이 프로그램이 켜진 때부터다. 표시:
#   start 단말 프로그램을 켬 · in 넣은 줄 · act ! 조작 · out 표준 출력(재생 줄과 JSON 계측 줄) · err 표준 오류(상태 줄)
#   xout · xerr  !spawn 으로 더 켠 진행자의 출력 · exit 종료 코드 · t0 시각표 기준 · note 이 도구의 알림
# <폴더>/<단말>.meta.json  호스트, 코드 해시, 공통 설정(Keep Alive·Will Delay), T0 벽시계

import argparse
import hashlib
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from control.settings import COMMON_PATH, read_common
from tools.floor_scenario.plan import END, READY_PAUSE, START, WHO, Cast, steps_for

BACKEND = Path(__file__).resolve().parents[2]
SUBSCRIBED = re.compile(r"^구독: ")
SESSION_START = re.compile(r"^발언권: session_start ")
# 구독 직후 이만큼 안에 온 session_start 는 브로커에 남은(retained) 지난 상태로 보고 T0 로 쓰지 않는다.
# 진행자는 참여자 online 을 본 뒤 READY_PAUSE 를 기다려 START 를 넣으므로 진짜 session_start 는 이보다 늦다
RETAINED_GAP = 1.0
STOP_WAIT = 5.0  # 초. 정상 종료(SIGINT)를 기다리는 최대 시간. 넘으면 SIGKILL


def wall():
    return datetime.now().isoformat(timespec="milliseconds")


class Log:
    """한 단말의 로그 파일. 여러 스레드가 쓰고, 시각표 스레드가 줄을 기다린다."""

    def __init__(self, path):
        self._file = open(path, "a", encoding="utf-8", buffering=1)
        self._cond = threading.Condition()
        self._lines = []  # (단조초, 표시, 본문)
        self._origin = time.monotonic()

    def now(self):
        return time.monotonic() - self._origin

    def write(self, tag, text):
        with self._cond:
            mono = self.now()
            self._file.write(f"{wall()} {mono:.3f} {tag}| {text}\n")
            self._lines.append((mono, tag, text))
            self._cond.notify_all()
        return mono

    def wait(self, test, timeout):
        """test(줄 목록)이 None 이 아닌 값을 돌려줄 때까지 기다린다. 시간이 다 되면 None."""
        end = time.monotonic() + timeout
        with self._cond:
            while (got := test(self._lines)) is None:
                left = end - time.monotonic()
                if left <= 0:
                    return None
                self._cond.wait(left)
        return got

    def sleep_until(self, mono):
        time.sleep(max(0.0, mono - self.now()))


class Program:
    """단말 프로그램 하나 (python -m control.node --log). 출력 줄마다 시각을 붙여 Log 에 쓴다."""

    def __init__(self, log, name, role, lang, host, port, prefix=""):
        self.log = log
        self.cmd = [sys.executable, "-u", "-m", "control.node", "--name", name, "--role", role, "--lang", lang,
                    "--host", host, "--log"] + (["--port", str(port)] if port else [])
        self.prefix = prefix
        self.proc = None

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self):
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
        self.proc = subprocess.Popen(self.cmd, cwd=BACKEND, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1)
        self.log.write(self.prefix + "start", f"pid {self.proc.pid} {' '.join(self.cmd[3:])}")
        pumps = [threading.Thread(target=self._pump, args=(s, self.prefix + t), daemon=True)
                 for s, t in ((self.proc.stdout, "out"), (self.proc.stderr, "err"))]
        for p in pumps:
            p.start()
        threading.Thread(target=self._reap, args=(self.proc, pumps), daemon=True).start()

    def _pump(self, stream, tag):
        for line in stream:
            self.log.write(tag, line.rstrip("\n"))

    def _reap(self, proc, pumps):
        code = proc.wait()
        for p in pumps:
            p.join(1.0)  # 남은 출력을 다 쓴 뒤 exit 줄
        self.log.write(self.prefix + "exit", str(code))

    def send(self, line):
        if not self.alive():
            self.log.write("note", f"꺼져 있어 못 넣음: {line}")
            return
        self.log.write("in", line)
        try:
            self.proc.stdin.write(line + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, ValueError):
            self.log.write("note", f"넣다가 끊김: {line}")

    def kill(self, sig):
        if self.alive():
            self.proc.send_signal(sig)

    def stop(self):
        """정상 종료(SIGINT: offline 을 보내고 끝, node.py:552-558). STOP_WAIT 안에 안 끝나면 SIGKILL."""
        if not self.alive():
            return
        self.proc.send_signal(signal.SIGCONT)  # 멈춘 채면 SIGINT 를 못 받는다
        self.proc.send_signal(signal.SIGINT)
        try:
            self.proc.wait(STOP_WAIT)
        except subprocess.TimeoutExpired:
            self.log.write("note", "정상 종료가 늦어 SIGKILL")
            self.proc.kill()
            self.proc.wait()
        time.sleep(0.3)  # _reap 이 exit 줄을 쓰게


def busy(me):
    """이 컴퓨터에서 이미 도는 단말 프로그램. e111-backend(python -m main)와 --name <me> 로 띄운 것."""
    found = []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit() or int(p.name) == os.getpid():
            continue
        try:
            words = [w.decode(errors="replace") for w in (p / "cmdline").read_bytes().split(b"\0") if w]
        except OSError:
            continue
        pairs = set(zip(words, words[1:]))
        if ("-m", "main") in pairs or ("--name", me) in pairs:
            found.append(f"pid {p.name}: {' '.join(words)[:120]}")
    return found


def code_hash():
    """단말 프로그램 코드(control·contract) 해시 앞 12자. Pi 세 대와 노트북이 같은 코드인지 본다."""
    h = hashlib.sha256()
    for path in sorted(BACKEND.glob("control/*.py")) + sorted(BACKEND.glob("contract/*.py")):
        h.update(path.relative_to(BACKEND).as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()[:12]


def find_t0(lines):
    """T0 = 마지막 구독 줄보다 RETAINED_GAP 이상 늦게 온 첫 session_start 줄의 단조초."""
    subscribed = None
    for mono, tag, text in lines:
        if tag != "err":
            continue
        if SUBSCRIBED.match(text):
            subscribed = mono
        elif SESSION_START.match(text) and subscribed is not None and mono - subscribed >= RETAINED_GAP:
            return mono
    return None


def all_online(*names):
    """참여자 둘의 「presence: <단말> online」 줄이 다 나왔으면 True."""
    rx = re.compile(rf"^presence: ({'|'.join(map(re.escape, names))}) online$")

    def test(lines):
        seen = {m.group(1) for _, tag, text in lines if tag == "err" and (m := rx.match(text))}
        return True if len(seen) == len(names) else None

    return test


def while_alive(node, test):
    """단말 프로그램이 죽으면 기다리지 않는다(주소·의존성 문제로 바로 끝난 경우). 그때는 False."""
    return lambda lines: test(lines) if node.alive() else False


def before_t0(log, node, cast, who, ready):
    """진행자는 참여자 둘이 붙은 것을 보고 START 를 넣는다. 모두 session_start 줄을 기다린다. T0 단조초나 None."""
    if who == "mod":
        if not log.wait(while_alive(node, all_online(cast.ko, cast.en)), ready):
            log.write("note", f"{ready:.0f}초 안에 {cast.ko}·{cast.en} online 이 다 안 왔다(또는 단말이 끝남). 시작하지 않는다")
            return None
        time.sleep(READY_PAUSE)
        node.send(START)
    t0 = log.wait(while_alive(node, find_t0), ready + 60)
    if not t0:
        log.write("note", "session_start 가 안 왔다(또는 단말이 끝남). 시작하지 않는다")
        return None
    return t0


def act(log, node, extra, cast, step):
    """Step 하나. 표준 입력 한 줄이거나 ! 조작."""
    line = step.line
    if not line.startswith("!"):
        node.send(cast.fill(line))
        return
    if line == "!kill9":
        log.write("act", f"{line} pid {node.proc.pid}")
        node.kill(signal.SIGKILL)
    elif line == "!start":
        log.write("act", line)
        if node.alive():
            log.write("note", "아직 켜져 있어 다시 켜지 않음")
        else:
            node.start()
    elif line in ("!stop", "!cont"):
        log.write("act", f"{line} pid {node.proc.pid}")
        node.kill(signal.SIGSTOP if line == "!stop" else signal.SIGCONT)
    elif line == "!spawn":
        log.write("act", line)
        extra.start()
    elif line == "!unspawn":
        log.write("act", line)
        extra.stop()
    else:
        log.write("note", f"모르는 조작: {line}")


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="발언권 시나리오 S1~S11 무인 실행: 단말 하나 (S15P31E111-156)")
    p.add_argument("--who", choices=WHO, required=True, help="mod 진행자 · ko 참여자(ko) · en 참여자(en)")
    p.add_argument("--host", required=True, help="브로커 주소. SSAFY_202 는 ssafy-01 IP, 핫스팟은 10.42.0.1")
    p.add_argument("--port", type=int, help="없으면 공통 설정(/etc/e111/common.json), 거기도 없으면 1883")
    p.add_argument("--out", required=True, type=Path, help="로그 폴더. 세 Pi 가 같은 이름을 쓰면 모으기 쉽다")
    p.add_argument("--ready", type=float, default=300, help="참여자 online·session_start 를 기다리는 초")
    p.add_argument("--force", action="store_true", help="이미 도는 단말 프로그램이 있어도 돌린다")
    for who in (*WHO, "extra"):
        p.add_argument(f"--{who}-name", default=getattr(Cast, who), help=f"{who} 단말 번호")
    return p.parse_args(argv)


def main(argv=None):
    a = parse_args(argv)
    cast = Cast(a.mod_name, a.ko_name, a.en_name, a.extra_name)
    me = cast.name(a.who)
    others = busy(me)
    if others and not a.force:
        print(f"이미 도는 단말 프로그램이 있다 (같은 번호면 서로 끊는다). 끄고 다시: systemctl --user stop e111-backend\n  "
              + "\n  ".join(others), file=sys.stderr)
        return 2
    out = a.out.expanduser()
    out.mkdir(parents=True, exist_ok=True)
    log = Log(out / f"{me}.log")
    common, problem = read_common(COMMON_PATH)
    meta = {"device": me, "who": a.who, "cast": vars(cast), "hostname": socket.gethostname(),
            "broker": f"{a.host}:{a.port or '공통 설정'}",
            "python": sys.version.split()[0], "code": code_hash(), "common": common, "common_problem": problem,
            "started": wall()}
    node = Program(log, me, cast.role(a.who), cast.lang(a.who), a.host, a.port)
    extra = Program(log, cast.extra, "moderator", "ko", a.host, a.port, prefix="x")
    log.write("note", f"{me} {a.who} 코드 {meta['code']} 브로커 {meta['broker']}")
    node.start()
    code = 1
    try:
        t0 = before_t0(log, node, cast, a.who, a.ready)
        if t0 is not None:
            meta["t0"] = wall()
            log.write("t0", f"단조초 {t0:.3f}")
            for step in steps_for(a.who):
                log.sleep_until(t0 + step.t)
                act(log, node, extra, cast, step)
            log.sleep_until(t0 + END)
            log.write("note", "시각표 끝")
            code = 0
    except KeyboardInterrupt:
        log.write("note", "Ctrl+C 로 멈춤")
    finally:
        extra.stop()
        node.stop()
        meta["ended"] = wall()
        (out / f"{me}.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{me}: {'시각표 끝' if code == 0 else '중간에 멈춤'} → {out / (me + '.log')}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
