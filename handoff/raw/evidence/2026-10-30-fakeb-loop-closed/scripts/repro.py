# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# repro.py <backend 경로>: 루프를 닫은 "뒤에" 가짜 B 표준 입력에 줄을 넣는다. 경합을 확정적으로 만든다.
# 스레드에서 새어 나온 예외를 threading.excepthook 으로 받아 (예외, fake_b.py 함수:줄) 로 찍는다.
import asyncio
import queue
import sys
import threading
import time

sys.path.insert(0, sys.argv[1])
from control.fake_b import FakeB  # noqa: E402

caught = []


def hook(args):
    where = None
    tb = args.exc_traceback
    while tb:
        if tb.tb_frame.f_code.co_filename.endswith("fake_b.py"):
            where = f"{tb.tb_frame.f_code.co_name}:{tb.tb_lineno}"
        tb = tb.tb_next
    caught.append(f"{args.exc_type.__name__}('{args.exc_value}') at fake_b.py {where}")


threading.excepthook = hook


def case(name, after_close, then=()):
    caught.clear()
    lines = queue.Queue()
    got = {}

    async def scenario():
        b = FakeB("ko", iter(lines.get, None), lambda line: got.setdefault("cmd", []).append(line))
        b.start(lambda e: None)
        got["loop"] = asyncio.get_running_loop()
        got["thread"] = [t for t in threading.enumerate() if t.name.endswith("(_read)")][-1]

    asyncio.run(scenario())  # 여기서 루프가 닫힌다. 스레드는 lines.get() 에서 막혀 있다
    assert got["loop"].is_closed()
    for item in after_close:
        lines.put(item)
    got["thread"].join(1)
    alive = got["thread"].is_alive()
    for item in then:  # 아직 살아 있으면 마저 끝낸다
        lines.put(item)
    got["thread"].join(1)
    print(f"{name:<28} 스레드 예외 {caught or '없음'} · 줄 넣은 뒤 1초에 스레드 {'살아 있음(다음 줄을 기다림)' if alive else '끝남'}"
          f" · 끝에 {'살아 있음' if got['thread'].is_alive() else '끝남'}")


case("A 닫힌 뒤 None(입력 끝)", [None])
case("B 닫힌 뒤 줄 하나 + None", ["하나\n", None])
case("C 닫힌 뒤 줄 하나만", ["하나\n"], then=[None])
