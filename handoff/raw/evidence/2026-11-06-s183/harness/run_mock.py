#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""S15P31E111-183 검증 판: 브로커 1 + 단말 3(진짜 main.py --mic --play) + 화면 WS 클라이언트.

엔진은 전부 mock 이다. MT 조각당 20 ms, TTS 구당 150 ms 를 일부러 넣어 도구가 그 값을 되찾는지 본다.
참여자의 발언권 요청은 드라이버가 MQTT 로 낸다. develop 에는 --mic 판의 버튼·화면 요청 입구가 아직 없다 (!86).
화면 클라이언트는 frontend/src/net/clientLog.ts 와 같은 모양의 client.log 를 보낸다. 진짜 화면 앱은 browser_smoke.py 가 본다.

쓰기: run_mock.py --run <폴더> --repo <워크트리> --python <ai venv python> [--rounds 4] [--no-log] [--log-text]
"""
import argparse
import asyncio
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

DEVICES = (("ssafy-01", "moderator", "ko"), ("ssafy-02", "participant", "ko"), ("ssafy-03", "participant", "en"))
SPEAK_S = 3.4  # WAV 3.0 초 + 꼬리
GAP_S = 3.5  # 재생이 끝날 때까지 기다린다


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def write_wav(path, seconds=3.0, rate=16_000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", 800 if (i // 40) % 2 else -800) for i in range(int(seconds * rate))))


def cpu_s(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


class Screen:
    """화면 앱 자리. 받은 것을 clientLog.ts 와 같은 규칙으로 client.log 에 싣는다."""

    def __init__(self, ws):
        self.ws, self.state, self.buf, self.seen, self.seq = ws, {}, [], {}, 0

    def note(self, **entry):
        self.buf.append({"t_ms": time.time_ns() // 1_000_000, **entry})

    async def send(self, kind, **payload):
        self.seq += 1
        cmd_id = f"c-{self.seq}"
        self.note(ev="cmd", cmd_id=cmd_id, type=kind, device=payload.get("deviceNo"))
        await self.ws.send_json({"type": kind, "v": 3, "cmd_id": cmd_id, "payload": payload})

    async def reader(self):
        async for msg in self.ws:
            if msg.type.name != "TEXT":
                continue
            body = json.loads(msg.data)
            kind, p = body["type"], body.get("payload") or {}
            if kind == "floor.state.moderator":
                self.state = p
                entry = dict(type=kind, status=p.get("session"), speaker=(p.get("currentSpeaker") or {}).get("deviceNo"),
                             turn=p.get("turn"), queue=len(p.get("queue", [])))
            elif kind == "floor.state.participant":
                entry = dict(type=kind, status=p.get("status"), speaker=(p.get("currentSpeaker") or {}).get("deviceNo"))
            elif kind == "utterance":
                self.note(ev="state", type=kind, seq=p["seq"], from_device=p["fromDeviceNo"])
                continue
            elif kind == "command.rejected":
                self.note(ev="state", type=kind, cmd_id=p.get("cmd_id"), reason=p.get("reason"), device=p.get("deviceNo"))
                continue
            else:
                self.note(ev="state", type=kind)
                continue
            key = json.dumps(entry, sort_keys=True)
            if self.seen.get(kind) != key:
                self.seen[kind] = key
                self.note(ev="state", **entry)

    async def flusher(self):
        while not self.ws.closed:
            await asyncio.sleep(1.0)
            await self.flush()

    async def flush(self):
        if self.buf and not self.ws.closed:
            entries, self.buf = self.buf, []
            await self.ws.send_json({"type": "client.log", "v": 3, "payload": {"entries": entries}})


async def wait_state(screen, check, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if check(screen.state):
            return True
        await asyncio.sleep(0.01)
    raise TimeoutError(f"상태가 안 온다: {screen.state}")


async def attach(session, port, tasks):
    ws = await session.ws_connect(f"http://127.0.0.1:{port}/ws")
    screen = Screen(ws)
    screen.note(ev="ws", what="open", attempt=0)
    tasks += [asyncio.create_task(screen.reader()), asyncio.create_task(screen.flusher())]
    return screen


async def drive(args, ports, broker_port, sys_path):
    sys.path.insert(0, sys_path)
    import aiohttp
    import paho.mqtt.client as mqtt

    from control.floor_link import CMD_FMT, REQUEST, cmd_message

    pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="driver", protocol=mqtt.MQTTv5)
    pub.connect("127.0.0.1", broker_port)
    pub.loop_start()
    timeline, tasks = [], []
    async with aiohttp.ClientSession() as session:
        for _ in range(100):
            try:
                screens = {name: await attach(session, ports[name], tasks) for name, _, _ in DEVICES}
                break
            except aiohttp.ClientError:
                await asyncio.sleep(0.2)
        mod = screens["ssafy-01"]
        await wait_state(mod, lambda s: s.get("session") == "none", 15)
        await asyncio.sleep(1.0)  # 재생 모델·이어폰을 올릴 틈
        await mod.send("session.start")
        await wait_state(mod, lambda s: s.get("session") == "running")
        await mod.send("floor.grant", deviceNo="ssafy-09")  # 거부 대조군: 대기열에 없다

        for round_ in range(args.rounds):
            for speaker in ("ssafy-02", "ssafy-03", "ssafy-01"):
                t0 = time.time()
                if speaker == "ssafy-01":
                    turn = mod.state["turn"]
                    await mod.send("floor.moderator_speak", turn=turn)
                    await wait_state(mod, lambda s: (s.get("currentSpeaker") or {}).get("deviceNo") == speaker)
                    await asyncio.sleep(SPEAK_S)
                    await mod.send("floor.moderator_speak", turn=mod.state["turn"])
                else:
                    msg = cmd_message(speaker, REQUEST)
                    pub.publish(CMD_FMT.format(speaker), json.dumps(msg), qos=1)
                    await wait_state(mod, lambda s: any(q["deviceNo"] == speaker for q in s.get("queue", [])))
                    await mod.send("floor.grant", deviceNo=speaker)
                    await wait_state(mod, lambda s: (s.get("currentSpeaker") or {}).get("deviceNo") == speaker)
                    await asyncio.sleep(SPEAK_S)
                    await mod.send("floor.revoke", deviceNo=speaker)
                await wait_state(mod, lambda s: s.get("currentSpeaker") is None)
                timeline.append({"round": round_, "speaker": speaker, "t0": t0, "s": round(time.time() - t0, 2)})
                await asyncio.sleep(GAP_S)
            if round_ == 0:  # 화면이 끊겼다 다시 붙는 자국을 남긴다
                old = screens["ssafy-03"]
                old.note(ev="ws", what="close", attempt=1)
                await old.flush()
                await old.ws.close()
                screens["ssafy-03"] = await attach(session, ports["ssafy-03"], tasks)
        await mod.send("session.end")
        await asyncio.sleep(1.5)
        for screen in screens.values():
            await screen.flush()
        await asyncio.sleep(0.2)
    for task in tasks:
        task.cancel()
    pub.loop_stop()
    pub.disconnect()
    return timeline


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True, type=Path)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--python", required=True)
    p.add_argument("--rounds", type=int, default=4)
    p.add_argument("--no-log", action="store_true")
    p.add_argument("--log-text", action="store_true")
    p.add_argument("--bundle", type=Path)
    args = p.parse_args()
    run = args.run.resolve()
    run.mkdir(parents=True, exist_ok=True)
    (run / "xdg").mkdir(exist_ok=True)
    write_wav(run / "mic.wav")

    broker_port = free_port()
    (run / "broker.conf").write_text(f"listener {broker_port} 127.0.0.1\nallow_anonymous true\npersistence false\nmax_keepalive 10\n")
    broker = subprocess.Popen(["/usr/sbin/mosquitto", "-c", str(run / "broker.conf")], stdout=open(run / "broker.log", "w"), stderr=subprocess.STDOUT)
    time.sleep(0.3)

    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "XDG_CONFIG_HOME": str(run / "xdg"), "PYTHONUNBUFFERED": "1",
           "INTERP__MT__MOCK__LATENCY_S": "0.02", "INTERP__TTS__MOCK__LATENCY_S": "0.15"}
    env.pop("INTERP_PROFILE", None)
    ports, procs = {}, {}
    backend = args.repo / "backend"
    for name, role, lang in DEVICES:
        ports[name] = free_port()
        cmd = [args.python, "-m", "main", "--name", name, "--role", role, "--lang", lang, "--host", "127.0.0.1",
               "--port", str(broker_port), "--http-port", str(ports[name]), "--common", str(run / "없음.json"),
               "--mic", "--mic-wav", str(run / "mic.wav"), "--play", "--play-wav", str(run / f"{name}-ear.wav")]
        if args.bundle:
            cmd += ["--bundle", str(args.bundle)]
        if not args.no_log:
            cmd.append("--log")
        if args.log_text:
            cmd.append("--log-text")
        procs[name] = subprocess.Popen(cmd, cwd=backend, env=env, stdout=open(run / f"{name}.jsonl", "w"),
                                       stderr=open(run / f"{name}.err", "w"))
        if role == "moderator":
            time.sleep(1.0)

    started = time.time()
    summary = {"args": {k: str(v) for k, v in vars(args).items()}, "devices": DEVICES, "broker_port": broker_port}
    try:
        summary["timeline"] = asyncio.run(drive(args, ports, broker_port, str(backend)))
        summary["seconds"] = round(time.time() - started, 1)
        summary["cpu_s"] = {name: cpu_s(proc.pid) for name, proc in procs.items()}
    finally:
        stops = {}
        for name, proc in procs.items():
            t0 = time.monotonic()
            proc.send_signal(signal.SIGTERM)
            try:
                code = proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                code = "killed"
            stops[name] = {"code": code, "stop_s": round(time.monotonic() - t0, 3)}
        summary["stops"] = stops
        broker.terminate()
        broker.wait(timeout=3)
        (run / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: summary.get(k) for k in ("seconds", "cpu_s", "stops")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
