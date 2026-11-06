# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# swallow.py <backend 경로>: 고친 _to_loop 가 콜백 안의 진짜 오류까지 삼키는지 본다.
# command 가 ZeroDivisionError 를 내게 하고 /x 한 줄을 넣는다. 루프의 예외 처리기에 닿으면 안 삼킨 것이다.
import asyncio
import queue
import sys
import threading

sys.path.insert(0, sys.argv[1])
from control.fake_b import FakeB  # noqa: E402

seen, thread_errors = [], []
threading.excepthook = lambda a: thread_errors.append(a.exc_type.__name__)


async def scenario():
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(lambda loop, ctx: seen.append(type(ctx.get("exception")).__name__))
    lines = queue.Queue()
    b = FakeB("ko", iter(lines.get, None), lambda line: 1 / 0)
    b.start(lambda e: None)
    lines.put("/x\n")
    lines.put(None)
    for _ in range(100):
        if len(seen) >= 2:
            break
        await asyncio.sleep(0.01)


asyncio.run(scenario())
print(f"루프 예외 처리기가 받은 것 {seen} · 스레드에서 샌 것 {thread_errors or '없음'}")
