#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""S15P31E111-184 재현 도구. 실제 mosquitto 와 단말 프로세스 3개로 끊김 장면을 돌리고 표를 만든다.

쓰는 법
  python rig.py --backend <저장소 사본의 뿌리> --label before --out <폴더> [--repeat 3] [--only restart3,cut3]

배선
  진행자 M, 듣는 단말 B ──────────────→ mosquitto (e111.conf, 빈 포트)
  말하는 단말 A ──→ Proxy(이 스크립트) ─→ mosquitto
  M 장면에서는 M 도 Proxy 를 거친다.

Proxy 가 만드는 것
  cut    TCP 를 닫고 포트도 닫는다. 단말이 바로 끊김을 안다 (접속 거부).
  pause  TCP 를 연 채 전달만 멈춘다. 단말과 브로커 모두 끊김을 모른다.

⚠️ paho 재접속은 끊긴 뒤 약 1, 3, 7, 15초에 시도한다. 그래서 "끊김 3초"는 포트를 2.8초 닫는다.
   3.0초면 3초 시도와 경합한다. 8초는 15초 시도에서 돌아온다. 실제 복귀 시각은 표의 복귀 칸이 잰다.
"""

import argparse
import json
import queue
import select
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

HOST = "127.0.0.1"
WILL_DELAY = 5
MOSQUITTO = shutil.which("mosquitto") or "/usr/sbin/mosquitto"


def free_port():
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


class Broker:
    def __init__(self, conf_src, workdir):
        self.port = free_port()
        lines = [f"listener {self.port} {HOST}" if l.startswith("listener ") else l
                 for l in Path(conf_src).read_text(encoding="utf-8").splitlines()]
        self.conf = workdir / "e111-test.conf"
        self.conf.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.log = workdir / "mosquitto.log"
        with open(self.log, "a", encoding="utf-8") as log:
            self.proc = subprocess.Popen([MOSQUITTO, "-c", str(self.conf)], stdout=log, stderr=subprocess.STDOUT)
        end = time.monotonic() + 5
        while True:
            try:
                socket.create_connection((HOST, self.port), timeout=0.5).close()
                return
            except OSError:
                if time.monotonic() > end:
                    raise
                time.sleep(0.05)

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=5)


class Proxy:
    def __init__(self, target_port):
        self.target = target_port
        self.port = free_port()
        self.listener = None
        self.pairs = []
        self.lock = threading.Lock()
        self.flowing = threading.Event()
        self.flowing.set()
        self.open()

    def open(self):
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, self.port))
        s.listen(16)
        self.listener = s
        threading.Thread(target=self._accept, args=(s,), daemon=True).start()

    def _accept(self, listener):
        while True:
            try:
                down, _ = listener.accept()
            except OSError:
                return
            try:
                up = socket.create_connection((HOST, self.target), timeout=2)
            except OSError:
                down.close()
                continue
            with self.lock:
                self.pairs.append((down, up))
            threading.Thread(target=self._relay, args=(down, up), daemon=True).start()

    def _relay(self, a, b):
        while True:
            self.flowing.wait()
            try:
                ready, _, _ = select.select([a, b], [], [], 0.05)
                if not self.flowing.is_set():
                    continue
                for s in ready:
                    data = s.recv(65536)
                    if not data:
                        raise OSError
                    (b if s is a else a).sendall(data)
            except (OSError, ValueError):
                for s in (a, b):
                    try:
                        s.close()
                    except OSError:
                        pass
                return

    def cut(self):
        """TCP 를 닫고 포트도 닫는다."""
        if self.listener:
            # close() 만 하면 다른 스레드의 accept() 가 깨지 않아 포트가 계속 받는다. shutdown 이 깨운다
            try:
                self.listener.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.listener.close()
            self.listener = None
        with self.lock:
            pairs, self.pairs = self.pairs, []
        for a, b in pairs:
            for s in (a, b):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    s.close()
                except OSError:
                    pass
        self.flowing.set()  # 닫은 뒤에 푼다. 먼저 풀면 멈춰 둔 문장이 브로커로 빠져나간다

    def pause(self):
        self.flowing.clear()

    def resume(self):
        self.flowing.set()


class Node:
    def __init__(self, backend, name, role, port, lang="ko", env=None):
        self.name = name
        self.t0 = None
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "control.node", "--name", name, "--role", role,
             "--host", HOST, "--port", str(port), "--lang", lang,
             "--common", "/nonexistent", "--config", "/nonexistent"],
            cwd=Path(backend) / "backend", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8",
        )
        self.lines = []  # (시각, 'err'|'out', 줄)
        self.lock = threading.Lock()
        threading.Thread(target=self._pump, args=(self.proc.stderr, "err"), daemon=True).start()
        threading.Thread(target=self._pump, args=(self.proc.stdout, "out"), daemon=True).start()

    def _pump(self, stream, kind):
        for line in stream:
            with self.lock:
                self.lines.append((time.monotonic(), kind, line.rstrip("\n")))

    def seen(self, prefix, kind="err", since=0.0):
        with self.lock:
            return [t for t, k, l in self.lines if k == kind and l.startswith(prefix) and t >= since]

    def wait(self, prefix, timeout=8, count=1, since=0.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            got = self.seen(prefix, since=since)
            if len(got) >= count:
                return got[count - 1]
            time.sleep(0.02)
        raise AssertionError(f"{self.name}: '{prefix}' 가 {timeout}초 안에 {count}번 안 나옴\n" + self.dump())

    def text(self, kind="err", since=0.0):
        with self.lock:
            return [l for t, k, l in self.lines if k == kind and t >= since]

    def say(self, text):
        self.proc.stdin.write(text + "\n")
        self.proc.stdin.flush()

    def kill(self):
        self.proc.kill()
        self.proc.wait(timeout=5)

    def stop(self):
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def dump(self, base=None):
        with self.lock:
            base = base if base is not None else (self.lines[0][0] if self.lines else 0)
            return "\n".join(f"{t - base:8.3f} {k} {l}" for t, k, l in self.lines)


def last_state(node):
    """마지막 '발언권:' 줄에서 발언자 칸을 읽는다."""
    lines = [l for l in node.text() if l.startswith("발언권:")]
    if not lines:
        return "-", ""
    line = lines[-1]
    return line.split("발언자 ")[1].split(" · ")[0], line


def run_scene(backend, scene, workdir, log_base=None):
    kind, seconds = scene["kind"], scene.get("seconds", 0)
    workdir.mkdir(parents=True, exist_ok=True)
    broker = Broker(Path(backend) / "infra/scripts/mosquitto/e111.conf", workdir)
    proxy = Proxy(broker.port)
    tag = uuid.uuid4().hex[:6]
    m, a, b = f"ssafy-m{tag}", f"ssafy-a{tag}", f"ssafy-b{tag}"
    mod_via_proxy = kind.startswith("mod")
    mod_port = proxy.port if mod_via_proxy else broker.port
    nodes = {}
    result = {"scene": scene["name"], "seconds": seconds}
    try:
        mod = nodes["M"] = Node(backend, m, "moderator", mod_port)
        mod.wait("발언권: resync")
        pa = nodes["A"] = Node(backend, a, "participant", proxy.port if not mod_via_proxy else broker.port)
        pb = nodes["B"] = Node(backend, b, "participant", broker.port)
        for n in (pa, pb):
            n.wait("나: 세션 대기")
        mod.say("/start")
        for n in (pa, pb):
            n.wait("발언권: session_start")

        if kind in ("restart", "cut", "pause"):
            return_scene_participant(backend, proxy, mod, pa, pb, kind, seconds, a, m, nodes, result, scene)
        else:
            moderator_scene(backend, proxy, mod, pa, pb, kind, seconds, a, m, nodes, result, mod_port)
    finally:
        for name, node in nodes.items():
            node.stop()
        for key, node in list(nodes.items()) + list(result.pop("_old", {}).items()):
            (workdir / f"{key}.log").write_text(node.dump(result.get("_t0")), encoding="utf-8")
        result.pop("_t0", None)
        proxy.cut()
        broker.stop()
    return result


def return_scene_participant(backend, proxy, mod, pa, pb, kind, seconds, a, m, nodes, result, scene):
    """A 가 발언 중일 때 끊고, 돌아온 뒤 친 문장이 B 에 닿는지 본다."""
    pa.say("/btn")
    mod.wait(f"발언권: request {a}")
    mod.say(f"/grant {a}")
    pa.wait("나: 발언 중")
    pa.say("끊기기 전 하나")
    pa.say("끊기기 전 둘")
    pa.wait("보냄 #2")
    pb.wait_out = lambda text, timeout=3: wait_out(pb, text, timeout)
    wait_out(pb, f"[{a}] 끊기기 전 둘")

    t0 = time.monotonic()
    result["_t0"] = t0
    old = {}
    if kind == "restart":
        pa.kill()
        time.sleep(seconds)
        old["A-old"] = pa
        pa = nodes["A"] = Node(backend, a, "participant", proxy.port)
        pa.wait("접속:", timeout=20)
        back = pa.seen("접속:")[-1]
    elif kind == "cut":
        proxy.pause()
        time.sleep(0.05)
        pa.say("끊기는 순간 문장")  # 브로커에 안 닿은 QoS 1. 프로세스가 살아 있으면 paho 가 다시 보낸다
        pa.wait("보냄 #3")
        time.sleep(0.2)
        t0 = time.monotonic()
        result["_t0"] = t0
        proxy.cut()
        pa.wait("나: 연결 끊김", since=t0)
        pa.say("끊긴 동안 문장")  # 마이크가 닫혀 있다. 이 말은 어디로도 안 간다
        pa.wait("못 보냄", since=t0)
        result["끊긴 동안 문장 마이크 닫힘"] = len(pa.seen("못 보냄", since=t0))
        time.sleep(max(0, seconds - (time.monotonic() - t0)))
        proxy.open()
        back = pa.wait("접속:", timeout=25, count=2)
    else:  # pause. TCP 는 그대로다
        proxy.pause()
        time.sleep(0.05)
        pa.say("멈춘 동안 문장")
        pa.wait("보냄 #3")
        time.sleep(seconds)
        proxy.resume()
        back = time.monotonic()
    result["_old"] = old

    time.sleep(1.5)  # 돌아온 뒤 상태가 가라앉을 시간
    settled = time.monotonic()
    speaker, line = last_state(mod)
    result["복귀(초)"] = round(back - t0, 2)
    result["진행자 offline 수신(초)"] = next(iter([round(t - t0, 2) for t in mod.seen(f"presence: {a} offline", since=t0)]), None)
    result["진행자 변화"] = [l.split(" · ")[0].removeprefix("발언권: ") for l in mod.text(since=t0) if l.startswith("발언권:")]
    result["진행자 발언자"] = "A" if speaker == a else ("-" if speaker == "-" else speaker)
    result["A 마지막 상태"] = next((l for l in reversed(pa.text()) if l.startswith("나:")), "-")
    result["돌아온 뒤 마이크 열림 횟수"] = len([t for t in pa.seen("나: 발언 중", since=back - 0.05)])
    result["B 가 본 끝난 사유"] = [l.split(" · ")[0].removeprefix("발언권: ") for l in pb.text(since=t0)
                               if l.startswith("발언권:") and (" release " in l or " revoke " in l)]

    # 돌아온 뒤 A 가 말한다
    before_sent = len(pa.seen("보냄 #"))
    before_refused = len(pa.seen("못 보냄"))
    pa.say("돌아온 뒤 셋")
    pa.say("돌아온 뒤 넷")
    time.sleep(1.5)
    sent = len(pa.seen("보냄 #")) - before_sent
    refused = len(pa.seen("못 보냄")) - before_refused
    played = [l for l in pb.text("out") if "돌아온 뒤" in l]
    dropped = [l for l in pb.text(since=settled) if l.startswith("버림:")]
    result["돌아온 뒤 보냄/2"] = sent
    result["돌아온 뒤 마이크 닫힘/2"] = refused
    result["돌아온 뒤 B 재생"] = len(played)
    result["B 버림"] = dropped
    result["보내고 못 들은 발화"] = sent - len(played)

    # 끊기는 순간의 QoS 1 문장
    if kind in ("cut", "pause"):
        word = "끊기는 순간 문장" if kind == "cut" else "멈춘 동안 문장"
        at = [t for t, k, l in pb.lines if k == "out" and word in l]
        result["끊기는 순간 문장 B 재생"] = len(at)
        result["끊기는 순간 문장 지연(초)"] = round(at[0] - t0, 2) if at else None
        result["끊기는 순간 문장 버림"] = [l for l in pb.text(since=t0) if l.startswith("버림:")]

    # 다시 신청하면 말할 수 있나. 아직 발언자면 그대로 말한다
    if speaker != a:
        pa.say("/btn")
        mod.wait(f"발언권: request {a}", since=settled)
        mod.say(f"/grant {a}")
        pa.wait("나: 발언 중", since=settled)
    before_sent = len(pa.seen("보냄 #"))
    pa.say("다시 말한다")
    time.sleep(1.0)
    result["다시 말하기 B 재생"] = len([l for l in pb.text("out") if "다시 말한다" in l])
    result["전체 B 재생"] = len(pb.text("out"))
    result["A 번호"] = [l.split(":")[0].removeprefix("보냄 ") for l in pa.text() if l.startswith("보냄 #")]


def wait_out(node, text, timeout=3):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if any(text in l for l in node.text("out")):
            return
        time.sleep(0.02)
    raise AssertionError(f"{node.name}: 표준 출력에 '{text}' 없음\n" + node.dump())


def moderator_scene(backend, proxy, mod, pa, pb, kind, seconds, a, m, nodes, result, mod_port):
    """진행자 단말 자신의 장면. modself*: 진행자가 발언 중, modpart*: 참여자 A 가 발언 중."""
    speaker_is_mod = kind.startswith("modself")
    if speaker_is_mod:
        mod.say("/btn")
        mod.wait("나: 발언 중")
        mod.say("진행자 끊기기 전")
        mod.wait("보냄 #1")
        wait_out(pb, "진행자 끊기기 전")
    else:
        pa.say("/btn")
        mod.wait(f"발언권: request {a}")
        mod.say(f"/grant {a}")
        pa.wait("나: 발언 중")
        pa.say("참여자 끊기기 전")
        pa.wait("보냄 #1")
        wait_out(pb, "참여자 끊기기 전")

    t0 = time.monotonic()
    result["_t0"] = t0
    if kind.endswith("restart"):
        mod.kill()
        result["_old"] = {"M-old": mod}
        time.sleep(seconds)
        mod = nodes["M"] = Node(backend, m, "moderator", mod_port)
        back = mod.wait("접속:", timeout=20)
    else:  # cut
        proxy.cut()
        time.sleep(seconds)
        proxy.open()
        back = mod.wait("접속:", timeout=25, count=2)
    time.sleep(1.5)
    speaker, _ = last_state(mod)
    result["복귀(초)"] = round(back - t0, 2)
    result["진행자 변화"] = [l.split(" · ")[0].removeprefix("발언권: ") for l in mod.text(since=t0) if l.startswith("발언권:")]
    result["진행자 발언자"] = "M" if speaker == m else ("A" if speaker == a else speaker)
    result["진행자 세션"] = next((l.split("세션 ")[1].split(" ")[0] for l in reversed(mod.text()) if l.startswith("발언권:")), "-")
    result["A 마지막 상태"] = next((l for l in reversed(pa.text()) if l.startswith("나:")), "-")
    result["M 마지막 상태"] = next((l for l in reversed(mod.text()) if l.startswith("나:")), "-")
    result["B 가 본 변화"] = [l.split(" · ")[0].removeprefix("발언권: ") for l in pb.text(since=t0) if l.startswith("발언권:")]
    talker = mod if speaker_is_mod else pa
    before = len(talker.seen("보냄 #"))
    refused = len(talker.seen("못 보냄"))
    talker.say("돌아온 뒤 문장")
    time.sleep(1.5)
    result["돌아온 뒤 보냄/1"] = len(talker.seen("보냄 #")) - before
    result["돌아온 뒤 마이크 닫힘/1"] = len(talker.seen("못 보냄")) - refused
    result["돌아온 뒤 B 재생"] = len([l for l in pb.text("out") if "돌아온 뒤 문장" in l])
    result["돌아온 뒤 번호"] = [l.split(":")[0].removeprefix("보냄 ") for l in talker.text() if l.startswith("보냄 #")]


SCENES = {
    "restart3": {"kind": "restart", "seconds": 3},
    "restart8": {"kind": "restart", "seconds": 8},
    "cut3": {"kind": "cut", "seconds": 2.8},
    "cut8": {"kind": "cut", "seconds": 8},
    "pause3": {"kind": "pause", "seconds": 3},
    "pause8": {"kind": "pause", "seconds": 8},
    "modself-restart3": {"kind": "modself-restart", "seconds": 3},
    "modself-cut3": {"kind": "modself-cut", "seconds": 2.8},
    "modpart-restart3": {"kind": "modpart-restart", "seconds": 3},
    "modpart-cut3": {"kind": "modpart-cut", "seconds": 2.8},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    out = Path(args.out) / args.label
    out.mkdir(parents=True, exist_ok=True)
    wanted = args.only.split(",") if args.only else list(SCENES)
    rows = []
    for name in wanted:
        scene = {**SCENES[name], "name": name}
        for i in range(args.repeat):
            where = out / name / f"run{i + 1}"
            try:
                row = run_scene(args.backend, scene, where)
            except AssertionError as e:
                row = {"scene": name, "실패": str(e)[:3000]}
            row["run"] = i + 1
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    (out / "rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
