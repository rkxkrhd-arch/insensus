# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
import json, subprocess, time, sys
terms = dict(l.split() for l in open(sys.argv[1]))
def orca(*a):
    r = subprocess.run(["orca-ide", *a, "--json"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return json.loads(r.stdout[r.stdout.find("{"):])
def cursor(h):
    return orca("terminal", "read", "--terminal", h, "--limit", "1")["result"]["terminal"]["latestCursor"]
def lines_since(h, c):
    t = orca("terminal", "read", "--terminal", h, "--cursor", c, "--limit", "500")["result"]["terminal"]
    return t.get("lines") or t.get("tail") or []
start = {n: cursor(h) for n, h in terms.items()}
t0 = time.strftime("%H:%M:%S")
sent = []
for n, h in terms.items():
    for k in range(1, 4):
        text = f"{n}-발화{k} 시험 {time.strftime('%H%M%S')}"
        orca("terminal", "send", "--terminal", h, "--text", text, "--enter")
        sent.append((n, text))
        time.sleep(0.7)
time.sleep(3)
out = {n: lines_since(h, start[n]) for n, h in terms.items()}
print("시작", t0, "보낸 발화", len(sent))
for n in terms:
    print(f"\n== {n} 창 (새 줄)")
    for l in out[n]:
        if l.strip(): print("  ", l[-150:])
print("\n== 집계: 발화마다 각 단말에 찍힌 횟수")
for sender, text in sent:
    counts = {n: sum(1 for l in out[n] if text in l and not l.lstrip().startswith(("보냄", text))) for n in terms}
    print(f"  {sender} → {text[:20]}: " + " ".join(f"{n}={c}" for n, c in counts.items()))
