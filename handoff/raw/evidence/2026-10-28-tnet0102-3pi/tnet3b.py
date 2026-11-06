# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
import json, subprocess, time, sys
terms = dict(l.split() for l in open(sys.argv[1]))
def orca(*a):
    r = subprocess.run(["orca-ide", *a, "--json"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return json.loads(r.stdout[r.stdout.find("{"):])
def cursor(h): return orca("terminal","read","--terminal",h,"--limit","1")["result"]["terminal"]["latestCursor"]
def since(h,c):
    t=orca("terminal","read","--terminal",h,"--cursor",c,"--limit","500")["result"]["terminal"]; return t.get("lines") or t.get("tail") or []
st={n:cursor(h) for n,h in terms.items()}
for k in (1,2):
    orca("terminal","send","--terminal",terms["ssafy-03"],"--text",f"다른세션-발화{k} {time.strftime('%H%M%S')}","--enter"); time.sleep(1)
orca("terminal","send","--terminal",terms["ssafy-01"],"--text",f"세션a-발화 {time.strftime('%H%M%S')}","--enter"); time.sleep(3)
for n,h in terms.items():
    print("==",n); [print("  ",l[-140:]) for l in since(h,st[n]) if l.strip()]
