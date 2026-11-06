# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""공개 주소 /ws 를 아무 상태 변경 없이 HOLD 초 붙들어 본다. nginx 기본 60초에 끊기면 실패다."""
import asyncio
import json
import sys
import time
from urllib.parse import quote

import aiohttp
from aiohttp import WSMsgType

BASE = "k15e111.p.ssafy.io"
HOLD = int(sys.argv[1]) if len(sys.argv) > 1 else 75


async def main():
    async with aiohttp.ClientSession() as session:
        ws = await session.ws_connect(f"wss://{BASE}/ws", autoping=False)
        print("연결", ws._response.status)
        started = time.monotonic()
        pings, messages, closed = 0, 0, None
        while True:
            left = HOLD - (time.monotonic() - started)
            if left <= 0:
                break
            try:
                msg = await asyncio.wait_for(ws.receive(), timeout=left)
            except asyncio.TimeoutError:
                break
            if msg.type is WSMsgType.PING:
                pings += 1
                await ws.pong(msg.data)
                print(f"{time.monotonic() - started:5.1f}s ping #{pings}")
            elif msg.type is WSMsgType.TEXT:
                messages += 1
                print(f"{time.monotonic() - started:5.1f}s {json.loads(msg.data)['type']}")
            else:
                closed = msg.type
                break
        held = time.monotonic() - started
        print(f"유지 {held:.1f}s, ping {pings}, 메시지 {messages}, 닫힘 {closed}")
        if closed is not None:
            sys.exit("끊겼다")
        # 오래 쉰 연결로 실제 상태 변경이 오는지 본다
        name = "참여자 대기"
        async with session.post(f"https://{BASE}/__state?name={quote(name)}") as response:
            print("상태 변경", response.status)
        msg = await asyncio.wait_for(ws.receive(), timeout=5)
        while msg.type is WSMsgType.PING:
            await ws.pong(msg.data)
            msg = await asyncio.wait_for(ws.receive(), timeout=5)
        print("쉰 뒤 받은 메시지", json.loads(msg.data)["type"])
        await ws.close()


asyncio.run(main())
