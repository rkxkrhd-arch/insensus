# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# !21 WavSource: stop() 의 join 이 시간 초과한 뒤 다시 열면 옛 스레드가 되살아나는지 본다
import sys, threading, time, wave, struct, tempfile, os
sys.path.insert(0, sys.argv[1])
from device.audio_in import WavSource, MicInput, BLOCK_FRAMES

path = os.path.join(tempfile.mkdtemp(), "t.wav")
with wave.open(path, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    for blk in range(1, 6):  # 블록 5개, 블록마다 샘플 값 = 블록 번호
        w.writeframes(struct.pack("<h", blk) * BLOCK_FRAMES)

got = []
first = [True]
def consumer(pcm):
    blk = struct.unpack("<h", pcm[:2])[0]
    got.append((threading.current_thread().name + "@" + str(threading.get_ident() % 1000), blk))
    if first[0]:
        first[0] = False
        time.sleep(1.5)  # 첫 블록에서 1.5초 멈춤 → stop() 의 join(1초) 이 시간 초과

src = WavSource(path)
mic = MicInput(src, consumer)
mic.open(); time.sleep(0.1)
mic.close()            # join 1초 시간 초과
mic.open()             # 다시 연다 (같은 발언자에게 다시 승인된 상황)
time.sleep(2.0)
mic.close()
threads = {t for t, _ in got}
print("받은 블록:", [b for _, b in got])
print("블록을 준 스레드 수:", len(threads), threads)
print("기대: 첫 개방 1블록 + 다시 연 뒤 1~5 = 6개, 스레드는 차례로 하나씩")
