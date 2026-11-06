#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""rig.py: E111 단말 여러 대를 노트북에서 띄우고 조작하고 증거를 남긴다 (verify-e111 스킬의 조종 도구).

실행 하나 = 폴더 하나 (RUN). 브로커는 실행마다 빈 포트에 새로 띄운다. 팀 저장소에는 아무것도 쓰지 않는다.

    rig.py up --repo <체크아웃> [--node 키[@단말번호]:역할:언어 ...] [--node-args=--log]   → RUN 경로를 찍는다 (값이 -- 로 시작하므로 = 로 붙인다)
                                       키는 rig 안의 이름이다. @단말번호 를 주면 그 번호(--name)로 띄운다(같은 번호 두 대 시험)
    rig.py doctor  --run RUN
    rig.py send    --run RUN 이름 "줄"                          표준 입력에 한 줄 (명령 /btn … 또는 발화)
    rig.py wait    --run RUN 이름 정규식 [--timeout 초]          마지막 send 뒤에 나온 줄에서 찾는다
    rig.py kill    --run RUN 이름 [--hard]                     --hard 는 SIGKILL (Will 이 나간다), 없으면 SIGINT (정상 종료)
    rig.py start   --run RUN 이름                              다시 켠다 (재접속)
    rig.py count   --run RUN "원문"                            단말마다 그 원문이 재생된 횟수
    rig.py down    --run RUN                                   이 실행이 띄운 것만 끈다. 증거는 남긴다

증거: RUN/<이름>.log (줄마다 시각과 out|·err|·exit| 표시), RUN/actions.log, RUN/broker.log, RUN/summary.txt
"""

import argparse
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

EVIDENCE_ROOT = Path(os.environ.get("E111_EVIDENCE_ROOT", Path.home() / "1557591/job/projects/S15P31E111/evidence")) / "verify-e111"
MOSQUITTO = os.environ.get("E111_MOSQUITTO", "/usr/sbin/mosquitto")
DEFAULT_NODES = ["ssafy-01:moderator:ko", "ssafy-02:participant:ko", "ssafy-03:participant:en"]
READY = re.compile(r"^구독: ")


def now():
    return datetime.now().isoformat(timespec="milliseconds")


def die(msg, code=2):
    print(msg, file=sys.stderr)
    sys.exit(code)


def load(run):
    p = Path(run) / "state.json"
    if not p.exists():
        die(f"실행 폴더가 아니다: {run}")
    return json.loads(p.read_text())


def save(run, state):
    tmp = Path(run) / "state.json.tmp"
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    tmp.replace(Path(run) / "state.json")


def alive(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    stat = Path(f"/proc/{pid}/stat")
    return not (stat.exists() and stat.read_text().split()[2] == "Z")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


def act(run, text):
    with open(Path(run) / "actions.log", "a", encoding="utf-8") as f:
        f.write(f"{now()} {text}\n")


def last_action_ts(run):
    p = Path(run) / "actions.log"
    lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
    return lines[-1].split(" ", 1)[0] if lines else ""


# ---------- 단말 하나를 감싸는 프로세스 (rig.py _node) ----------


def run_node(run, name):
    """node 를 띄우고, NAME.in 에 붙는 줄을 표준 입력으로 넣고, 출력에 시각을 붙여 NAME.log 에 쓴다."""
    state = load(run)
    spec = state["nodes"][name]
    repo = Path(state["repo"])
    env = dict(os.environ, XDG_CONFIG_HOME=str(Path(run) / "xdg"), PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1")
    cmd = [state["python"], "-u", "-m", state["entry"], "--name", spec.get("device", name), "--role", spec["role"],
           "--lang", spec["lang"], "--host", "127.0.0.1", "--port", str(state["port"])] + state.get("node_args", [])
    log = open(Path(run) / f"{name}.log", "a", encoding="utf-8", buffering=1)
    lock = threading.Lock()

    def write(tag, line):
        with lock:
            log.write(f"{now()} {tag}| {line}\n")

    proc = subprocess.Popen(cmd, cwd=repo / "backend", env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1)
    (Path(run) / f"{name}.pid").write_text(str(proc.pid))
    write("start", " ".join(cmd[2:]))

    def pump(stream, tag):
        for line in stream:
            write(tag, line.rstrip("\n"))

    threading.Thread(target=pump, args=(proc.stdout, "out"), daemon=True).start()
    threading.Thread(target=pump, args=(proc.stderr, "err"), daemon=True).start()

    inbox = Path(run) / f"{name}.in"
    inbox.touch()
    offset = inbox.stat().st_size  # 다시 켤 때 지난 명령을 다시 넣지 않는다

    def feed():
        nonlocal offset
        while proc.poll() is None:
            data = inbox.read_bytes()
            if len(data) > offset:
                chunk, offset = data[offset:], len(data)
                try:
                    proc.stdin.write(chunk.decode("utf-8"))
                    proc.stdin.flush()
                except (BrokenPipeError, ValueError):
                    return
            time.sleep(0.05)

    threading.Thread(target=feed, daemon=True).start()
    code = proc.wait()
    time.sleep(0.2)  # 남은 출력이 pump 로 다 들어오게
    write("exit", str(code))


# ---------- 명령 ----------


def cmd_up(a):
    repo = Path(a.repo).resolve()
    python = Path(a.python) if a.python else repo / ".venv/bin/python"
    if not (repo / "backend/control/node.py").exists():
        die(f"단말 코드가 없다: {repo}/backend/control/node.py")
    if not python.exists():
        die(f"파이썬이 없다: {python} (워크트리에서 uv venv --python 3.13 && uv pip install -r backend/requirements-dev.txt)")
    entry = "control.node"
    run = EVIDENCE_ROOT / datetime.now().strftime("%Y%m%d-%H%M%S")
    (run / "xdg").mkdir(parents=True)
    port = free_port()
    (run / "broker.conf").write_text(
        f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\nmax_keepalive 10\n"
        "log_dest stdout\nconnection_messages true\nlog_timestamp_format %H:%M:%S\n")
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    branch = subprocess.run(["git", "-C", str(repo), "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
    has_fake_b = (repo / "backend/control/fake_b.py").exists()
    nodes = {}
    for spec in a.node or DEFAULT_NODES:
        key, role, lang = spec.split(":")
        name, _, device = key.partition("@")
        nodes[name] = {"role": role, "lang": lang, "device": device or name, "wrappers": []}
    state = {"repo": str(repo), "head": head, "branch": branch, "python": str(python), "entry": entry, "port": port,
             "fake_b": has_fake_b, "nodes": nodes, "node_args": a.node_args.split() if a.node_args else [], "started": now()}
    blog = open(run / "broker.log", "a")
    broker = subprocess.Popen([MOSQUITTO, "-c", str(run / "broker.conf")], stdout=blog, stderr=subprocess.STDOUT,
                              start_new_session=True)
    state["broker_pid"] = broker.pid
    save(run, state)
    try:
        for _ in range(50):
            if port_open(port):
                break
            time.sleep(0.1)
        else:
            die(f"브로커가 {port} 에 안 떴다. {run}/broker.log 를 본다")
        act(run, f"up broker:{port} repo:{repo} {branch}@{head} fake_b:{has_fake_b}")
        order = sorted(nodes, key=lambda n: nodes[n]["role"] != "moderator")  # 진행자를 먼저 띄운다
        for name in order:
            _start(run, name)
            if nodes[name]["role"] == "moderator":
                _wait_line(run, name, re.compile(r"발언권: resync"), 10, "")
        for name in order:
            _wait_line(run, name, READY, 10, "")
    except SystemExit:
        # 띄우다 실패하면 이미 띄운 것을 남기지 않는다. 증거는 남긴다
        print(f"up 실패 → 정리한다. 증거: {run}", file=sys.stderr)
        _teardown(run)
        raise
    print(run)


def _start(run, name):
    state = load(run)
    w = subprocess.Popen([sys.executable, __file__, "_node", "--run", str(run), name], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=open(Path(run) / f"{name}.wrapper.err", "a"))
    state["nodes"][name]["wrappers"].append(w.pid)
    save(run, state)
    act(run, f"start {name}")


def _lines(run, name):
    p = Path(run) / f"{name}.log"
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def _wait_line(run, name, rx, timeout, since):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for line in _lines(run, name):
            ts, _, rest = line.partition(" ")
            text = rest.split("| ", 1)[1] if "| " in rest else rest
            if ts >= since and rx.search(text):
                return line
        time.sleep(0.1)
    die(f"{name}: {timeout}초 안에 /{rx.pattern}/ 가 안 나왔다 (since {since or '처음'}). {run}/{name}.log", 1)


def cmd_wait(a):
    print(_wait_line(a.run, a.name, re.compile(a.pattern), a.timeout, a.since or last_action_ts(a.run)))


def cmd_send(a):
    state = load(a.run)
    if a.name not in state["nodes"]:
        die(f"모르는 단말: {a.name}")
    act(a.run, f"send {a.name} <- {a.text}")
    with open(Path(a.run) / f"{a.name}.in", "a", encoding="utf-8") as f:
        f.write(a.text + "\n")


def _node_pid(run, name):
    p = Path(run) / f"{name}.pid"
    return int(p.read_text()) if p.exists() else None


def cmd_kill(a):
    pid = _node_pid(a.run, a.name)
    if not alive(pid):
        die(f"{a.name} 는 이미 꺼져 있다")
    sig = signal.SIGKILL if a.hard else signal.SIGINT
    act(a.run, f"kill {a.name} {sig.name} pid:{pid}")
    os.kill(pid, sig)
    for _ in range(50):
        if not alive(pid):
            break
        time.sleep(0.1)
    print(f"{now()} {a.name} 꺼짐 ({sig.name})")


def cmd_start(a):
    if alive(_node_pid(a.run, a.name)):
        die(f"{a.name} 는 아직 켜져 있다")
    since = now()
    _start(a.run, a.name)
    print(_wait_line(a.run, a.name, READY, 10, since))


def cmd_doctor(a):
    state = load(a.run)
    ok = True
    b = state["broker_pid"]
    good = alive(b) and port_open(state["port"])
    ok &= good
    print(f"{'ok ' if good else 'BAD'} 브로커 pid {b} 포트 {state['port']}")
    print(f"    코드 {state['branch']}@{state['head']} · 가짜 B {'있음' if state['fake_b'] else '없음 (develop 판: 무음 반납·재생 멈춤 줄 없음)'}")
    for name, spec in state["nodes"].items():
        pid = _node_pid(a.run, name)
        lines = _lines(a.run, name)
        ready = any(READY.search(l.split("| ", 1)[-1]) for l in lines)
        status = [l.split("| ", 1)[-1] for l in lines if "| 나: " in l]
        good = alive(pid) and ready
        ok &= good
        dev = f"(단말번호 {spec['device']}) " if spec.get("device", name) != name else ""
        print(f"{'ok ' if good else 'BAD'} {name} {dev}{spec['role']} {spec['lang']} pid {pid} 구독 {'예' if ready else '아니오'} · {status[-1] if status else '상태 줄 없음'}")
    sys.exit(0 if ok else 1)


def cmd_count(a):
    state = load(a.run)
    rx = re.compile(r"^\[(?P<sender>[^\]]+)\] " + re.escape(a.text) + r"(?: \(번역 [a-z]+→[a-z]+\))?$")
    for name in state["nodes"]:
        hits = [l for l in _lines(a.run, name) if " out| " in l and rx.match(l.split(" out| ", 1)[1])]
        tags = sorted({h.rsplit("(", 1)[1].rstrip(")") for h in hits if "(번역" in h})
        print(f"{name}\t{len(hits)}\t{' '.join(tags)}")


def _teardown(run):
    """이 실행이 띄운 것만 끈다 (state.json 의 pid). 남은 pid 목록을 돌려준다. 증거는 지우지 않는다."""
    state = load(run)
    for name in state["nodes"]:
        pid = _node_pid(run, name)
        if alive(pid):
            os.kill(pid, signal.SIGINT)  # 정상 종료: offline 을 보내고 끊는다
    time.sleep(2)
    left = []
    for name, spec in state["nodes"].items():
        for pid in [_node_pid(run, name)] + spec["wrappers"]:
            if alive(pid):
                os.kill(pid, signal.SIGKILL)
                left.append(pid)
    if alive(state.get("broker_pid")):
        os.kill(state["broker_pid"], signal.SIGTERM)
    time.sleep(0.5)
    still = [p for p in [state.get("broker_pid")] + [_node_pid(run, n) for n in state["nodes"]] if alive(p)]
    act(run, f"down 강제로 끈 것:{left} 남은 것:{still}")
    lines = [f"run {run}", f"code {state['branch']}@{state['head']} fake_b:{state['fake_b']} port:{state['port']}"]
    for name in state["nodes"]:
        ls = _lines(run, name)
        lines.append(f"{name}: 줄 {len(ls)} · out {sum(' out| ' in l for l in ls)} · 마지막 {ls[-1][:90] if ls else '-'}")
    (Path(run) / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), file=sys.stderr)
    print("남은 프로세스:", still or "없음", file=sys.stderr)
    return still


def cmd_down(a):
    still = _teardown(a.run)
    sys.exit(1 if still else 0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("up"); s.add_argument("--repo", required=True); s.add_argument("--python"); s.add_argument("--node", action="append"); s.add_argument("--node-args", help="모든 단말에 더 넘길 인자. 값이 -- 로 시작하므로 --node-args=--log 처럼 = 로 붙인다"); s.set_defaults(f=cmd_up)
    s = sub.add_parser("doctor"); s.add_argument("--run", required=True); s.set_defaults(f=cmd_doctor)
    s = sub.add_parser("send"); s.add_argument("--run", required=True); s.add_argument("name"); s.add_argument("text"); s.set_defaults(f=cmd_send)
    s = sub.add_parser("wait"); s.add_argument("--run", required=True); s.add_argument("name"); s.add_argument("pattern"); s.add_argument("--timeout", type=float, default=10); s.add_argument("--since"); s.set_defaults(f=cmd_wait)
    s = sub.add_parser("kill"); s.add_argument("--run", required=True); s.add_argument("name"); s.add_argument("--hard", action="store_true"); s.set_defaults(f=cmd_kill)
    s = sub.add_parser("start"); s.add_argument("--run", required=True); s.add_argument("name"); s.set_defaults(f=cmd_start)
    s = sub.add_parser("count"); s.add_argument("--run", required=True); s.add_argument("text"); s.set_defaults(f=cmd_count)
    s = sub.add_parser("down"); s.add_argument("--run", required=True); s.set_defaults(f=cmd_down)
    s = sub.add_parser("_node"); s.add_argument("--run", required=True); s.add_argument("name"); s.set_defaults(f=lambda a: run_node(a.run, a.name))
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
