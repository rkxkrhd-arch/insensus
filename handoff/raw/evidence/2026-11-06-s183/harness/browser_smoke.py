#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""S15P31E111-183: 진짜 화면 앱 번들을 헤드리스 Chromium 으로 띄워 client.log 가 백엔드 줄이 되는지 본다.

엔진은 mock 이다. 세션 시작 버튼은 화면에 없어서 WS 로 보낸다. 참여자 요청은 MQTT 로 낸다 (run_mock.py 와 같다).
승인 · 진행자 발언 시작은 **화면 버튼을 눌러서** 보낸다.
쓰기: browser_smoke.py --run <폴더> --repo <워크트리> --python <ai venv python> --chromium <실행 파일>
"""
import argparse
import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run_mock import DEVICES, SPEAK_S, cpu_s, free_port, write_wav  # noqa: E402


async def scene(args, ports, broker_port, run):
    sys.path.insert(0, str(args.repo / "backend"))
    import aiohttp
    import paho.mqtt.client as mqtt
    from playwright.async_api import async_playwright

    from control.floor_link import CMD_FMT, REQUEST, cmd_message

    pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="driver", protocol=mqtt.MQTTv5)
    pub.connect("127.0.0.1", broker_port)
    pub.loop_start()
    notes = {}
    async with async_playwright() as p, aiohttp.ClientSession() as session:
        browser = await p.chromium.launch(executable_path=args.chromium, args=["--no-sandbox"])
        pages = {}
        errors = []
        for name in ("ssafy-01", "ssafy-03"):
            page = await browser.new_page(viewport={"width": 480, "height": 320})
            page.on("pageerror", lambda e: errors.append(str(e)))
            await page.goto(f"http://127.0.0.1:{ports[name]}/")
            await page.locator(".setup-screen__row--action").click()
            pages[name] = page
        mod = pages["ssafy-01"]
        ws = await session.ws_connect(f"http://127.0.0.1:{ports['ssafy-01']}/ws")
        await ws.send_json({"type": "session.start", "v": 3, "cmd_id": "drv-1"})
        await asyncio.sleep(0.5)
        await mod.screenshot(path=str(run / "moderator-host.png"))

        msg = cmd_message("ssafy-02", REQUEST)
        pub.publish(CMD_FMT.format("ssafy-02"), json.dumps(msg), qos=1)
        approve = mod.get_by_role("button", name=args.approve)
        await approve.wait_for(timeout=5000)
        await mod.screenshot(path=str(run / "moderator-queue.png"))
        await approve.click()
        notes["grant_clicked"] = time.time()
        await asyncio.sleep(SPEAK_S)
        await pages["ssafy-03"].screenshot(path=str(run / "participant-listening.png"))
        await ws.send_json({"type": "floor.revoke", "v": 3, "cmd_id": "drv-2", "payload": {"deviceNo": "ssafy-02"}})
        await asyncio.sleep(3.5)

        speak = mod.get_by_role("button", name=args.request_floor)
        await speak.wait_for(timeout=5000)
        await speak.click()
        await asyncio.sleep(SPEAK_S)
        await mod.screenshot(path=str(run / "moderator-talking.png"))
        turn = None
        async with session.ws_connect(f"http://127.0.0.1:{ports['ssafy-01']}/ws") as peek:
            for _ in range(6):
                body = await asyncio.wait_for(peek.receive_json(), 2)
                if body["type"] == "floor.state.moderator":
                    turn = body["payload"]["turn"]
                    break
        await ws.send_json({"type": "floor.moderator_speak", "v": 3, "cmd_id": "drv-3", "payload": {"turn": turn}})
        await asyncio.sleep(3.0)

        await pages["ssafy-03"].reload()  # 끊김·다시 붙음 자국
        await asyncio.sleep(2.5)
        await ws.send_json({"type": "session.end", "v": 3, "cmd_id": "drv-4"})
        await asyncio.sleep(2.0)
        await ws.close()
        notes["page_errors"] = errors
        await browser.close()
    pub.loop_stop()
    pub.disconnect()
    return notes


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True, type=Path)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--python", required=True)
    p.add_argument("--chromium", required=True)
    p.add_argument("--approve", default="승인")
    p.add_argument("--request-floor", default="발언")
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
    for name, role, lang in DEVICES:
        ports[name] = free_port()
        cmd = [args.python, "-m", "main", "--name", name, "--role", role, "--lang", lang, "--host", "127.0.0.1", "--port", str(broker_port),
               "--http-port", str(ports[name]), "--common", str(run / "없음.json"), "--mic", "--mic-wav", str(run / "mic.wav"), "--play",
               "--play-wav", str(run / f"{name}-ear.wav"), "--log", "--bundle", str(args.repo / "frontend" / "dist")]
        procs[name] = subprocess.Popen(cmd, cwd=args.repo / "backend", env=env, stdout=open(run / f"{name}.jsonl", "w"), stderr=open(run / f"{name}.err", "w"))
        if role == "moderator":
            time.sleep(1.0)
    time.sleep(1.5)
    notes = {}
    try:
        notes = asyncio.run(scene(args, ports, broker_port, run))
    finally:
        for proc in procs.values():
            proc.send_signal(signal.SIGTERM)
        for proc in procs.values():
            proc.wait(timeout=6)
        broker.terminate()
        broker.wait(timeout=3)
        (run / "notes.json").write_text(json.dumps(notes, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(notes, ensure_ascii=False))


if __name__ == "__main__":
    main()
