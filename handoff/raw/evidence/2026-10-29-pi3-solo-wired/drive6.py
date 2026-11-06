# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# drive6.py: 발언 N 개를 차례로 돌린다. 말하는 창 /btn → 진행자 창 /grant ssafy-04 → 듣는 쪽 TTS 줄 → 재생 끝까지 기다림
#   python3 drive6.py [N] [앞 발언 번호]
import json
import re
import subprocess
import sys
import time

SPK = "term_adcdf8e5-9971-40d2-82f8-265494a47e48"
LIS = "term_185a0860-b2e4-4911-8bec-6747c572dc7b"
MOD = "term_5e728ea0-a45b-4afa-b547-6ae2751f3066"


def tail(term, n=80):
    for _ in range(5):  # 읽기가 가끔 빈 응답을 준다 (17:30 실측)
        out = subprocess.run(["orca-ide", "terminal", "read", "--terminal", term, "--limit", str(n), "--json"],
                             capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
        try:
            return json.loads(out)["result"]["terminal"]["tail"] or []
        except (ValueError, KeyError):
            time.sleep(1)
    raise SystemExit(f"창 읽기 실패: {term[:13]}")


def send(term, text):
    subprocess.run(["orca-ide", "terminal", "send", "--terminal", term, "--text", text, "--enter", "--json"],
                   capture_output=True, stdin=subprocess.DEVNULL)


def wait(term, pattern, timeout, n=80):
    end = time.time() + timeout
    while time.time() < end:
        for line in reversed(tail(term, n)):
            if re.search(pattern, line):
                return line
        time.sleep(1)
    raise SystemExit(f"시간 초과: {term[:13]} {pattern!r}")


def one(k, prev):
    """prev = 앞 발언 번호. 새 줄만 잡으려고 발언 번호로 거른다 (노트북·Pi 시계를 비교하지 않는다)."""
    turn = prev + 1
    send(SPK, "/btn")
    wait(MOD, rf"request ssafy-04 · 발언자 - · 발언 {prev} ", 15)
    send(MOD, "/grant ssafy-04")
    wait(SPK, rf"grant ssafy-04 · 발언자 ssafy-04 · 발언 {turn} ", 15)
    wait(SPK, r"무음 신호로 반납", 60)
    lines = tail(SPK, 40)
    start = max(i for i, l in enumerate(lines) if f"발언 {turn} " in l and "grant" in l)
    while not any("무음 신호로 반납" in l for l in lines[start:]):
        time.sleep(1)
        lines = tail(SPK, 40)
        start = max(i for i, l in enumerate(lines) if f"발언 {turn} " in l and "grant" in l)
    print(f"--- 발언 {k} (turn {turn})", flush=True)
    for l in lines[start:]:
        if "입력" in l or "STT" in l or "보냄 #" in l or "WAV 끝" in l:
            print("  말:", l, flush=True)
    last = sum("보냄 #" in l for l in lines[start:])
    t = wait(LIS, rf"\[데모 B TTS .*ssafy-04-{turn}-{last}-en\.wav", 120)
    lis = tail(LIS, 80)
    lstart = max(i for i, l in enumerate(lis) if f"발언 {turn} " in l and "grant" in l)
    for l in lis[lstart:]:
        if re.search(r"MT |TTS |\[ssafy-04\]|버림|실패", l):
            print("  듣:", l[:220], flush=True)
    m = re.search(r"TTS\s+([\d.]+)s\] 첫 소리 준비 ([\d.]+)s · 길이 ([\d.]+)s", t)
    total, first, length = map(float, m.groups())
    rest = max(0.0, first + 0.2 + length - total)  # 합성이 재생보다 먼저 끝났으면 남은 재생
    time.sleep(rest + 3)
    return turn


prev = int(sys.argv[2]) if len(sys.argv) > 2 else 4
for k in range(1, int(sys.argv[1]) + 1 if len(sys.argv) > 1 else 7):
    prev = one(k, prev)
print(time.strftime("%T"), "DRIVE-DONE", flush=True)
