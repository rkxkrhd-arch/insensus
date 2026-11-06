# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""화면 앱 미리보기 전용 가짜 서버. 저장소 코드가 아니다. dist 를 내주고 /ws 로 정해 둔 상태를 민다."""
import json, sys, pathlib
from aiohttp import web, WSMsgType
DIST = pathlib.Path(sys.argv[1]); PORT = int(sys.argv[2])
def info(role, lang="ko", no=None):
    return {"type": "device.info", "v": 3, "payload": {"deviceNo": no or ("ssafy-01" if role == "moderator" else "ssafy-02"), "role": role, "lang": lang, "configured": True}}
def p(status, **k):
    return {"type": "floor.state.participant", "v": 3, "payload": {"status": status, "currentSpeaker": None, **k}}
def m(session="running", speaker=None, queue=(), **k):
    return {"type": "floor.state.moderator", "v": 3, "payload": {"session": session, "currentSpeaker": speaker, "turn": 5, "queue": list(queue),
            "devices": [{"deviceNo": "ssafy-02", "connection": "ok"}, {"deviceNo": "ssafy-03", "connection": "ok"}], "sessionElapsedSec": 134, **k}}
def conn(s): return {"type": "connection.status", "v": 3, "payload": {"status": s}}
def utt(no, text, lang="ko"): return {"type": "utterance", "v": 3, "payload": {"seq": 1, "fromDeviceNo": no, "srcLang": lang, "original": text}}
Q = [{"deviceNo": "ssafy-02", "waitingSec": 12}, {"deviceNo": "ssafy-03", "waitingSec": 4}]
S = {
 "참여자 세션 전": [info("participant"), p("session_idle")],
 "참여자 대기": [info("participant"), p("idle")],
 "참여자 요청 중": [info("participant"), p("requesting")],
 "참여자 발언 중": [info("participant"), p("speaking", currentSpeaker={"deviceNo": "ssafy-02"}, silenceSec=7, recognizedText="오늘 작업은 오른쪽부터 시작합니다.")],
 "참여자 수신 중": [info("participant"), p("idle", currentSpeaker={"deviceNo": "ssafy-01"}), utt("ssafy-01", "모니터를 잘 보세요.")],
 "참여자 연결 끊김": [info("participant"), p("disconnected"), conn("lost")],
 "진행자 세션 전": [info("moderator"), m("none")],
 "진행자 세션 중": [info("moderator"), m()],
 "진행자 대기열 2명": [info("moderator"), m(queue=Q)],
 "진행자 참여자 수신": [info("moderator"), m(speaker={"deviceNo": "ssafy-02", "role": "participant"}, queue=Q[1:]), utt("ssafy-02", "출구는 어디에 있나요")],
 "진행자 본인 발언": [info("moderator"), m(speaker={"deviceNo": "ssafy-01", "role": "moderator", "silenceSec": 3}, recognizedText="진행자 공지입니다.")],
}
# --- 여기부터 측정용 추가 (5199 서버에는 없다). 긴 문장은 2026-11-05 실기기 시험 5회차 받아쓰기 그대로.
LONG = "오늘 작업은 1 층부터 시작해서 2 층에서 끝나고 3 층에서는 콘크리트를 마련 르는 작업을 하고 있습니다."
Q5 = [{"deviceNo": f"ssafy-0{i}", "waitingSec": 40 - i * 5} for i in range(2, 7)]
S["E 참여자 수신 긴 문장"] = [info("participant"), p("idle", currentSpeaker={"deviceNo": "ssafy-01"}), utt("ssafy-01", LONG)]
S["E 참여자 발언 긴 문장"] = [info("participant"), p("speaking", currentSpeaker={"deviceNo": "ssafy-02"}, silenceSec=7, recognizedText=LONG)]
S["E 진행자 대기열 5명"] = [info("moderator"), m(queue=Q5)]
for n in [k for k in S if not k.startswith("E ")]:
    S["E en " + n] = [info(e["payload"]["role"], "en") if e["type"] == "device.info" else e for e in S[n]]
cur = "참여자 대기"; socks = set(); got = []
async def ws(r):
    s = web.WebSocketResponse(); await s.prepare(r); socks.add(s)
    for e in S[cur]: await s.send_json(e)
    await s.send_json(conn("ok")) if cur != "참여자 연결 끊김" else None
    async for msg in s:
        if msg.type is WSMsgType.TEXT: got.append(json.loads(msg.data)); print("화면 명령:", msg.data, flush=True)
    socks.discard(s); return s
async def state(r):
    global cur
    cur = r.query["name"]
    for s in list(socks):
        if cur != "참여자 연결 끊김": await s.send_json(conn("ok"))
        for e in S[cur]: await s.send_json(e)
    return web.json_response({"ok": True, "state": cur})
async def names(r): return web.json_response(list(S))
PANEL = """<!doctype html><meta charset=utf-8><title>화면 미리보기</title><style>
body{font:15px/1.5 'Malgun Gothic',sans-serif;margin:18px;background:#f4f4f2;color:#222}h1{font-size:19px;margin:0 0 4px}p{margin:0 0 10px;color:#555}
button{font:inherit;margin:2px;padding:5px 10px;border:1px solid #aaa;background:#fff;border-radius:3px;cursor:pointer}button.on{background:#1b3a5c;color:#fff;border-color:#1b3a5c}
.row{display:flex;gap:18px;flex-wrap:wrap;margin-top:12px}figure{margin:0}figcaption{font-size:13px;color:#555;margin-bottom:3px}iframe{width:480px;height:320px;border:1px solid #888;background:#000}
</style><h1>화면 앱 미리보기 · develop 6cc7930</h1><p>데이터는 미리보기용 가짜 서버가 보냅니다. 화면이 설정 화면이면 프레임 안의 입장 줄을 누르세요.</p><div id=b></div>
<div class=row><figure><figcaption>V1 ( / )</figcaption><iframe src="/"></iframe></figure><figure><figcaption>V2 ( /v2.html )</figcaption><iframe src="/v2.html"></iframe></figure></div>
<script>fetch('/__names').then(r=>r.json()).then(ns=>{for(const n of ns){const x=document.createElement('button');x.textContent=n;x.onclick=()=>{fetch('/__state?name='+encodeURIComponent(n));[...b.children].forEach(c=>c.className='');x.className='on'};b.append(x)}})</script>"""
async def panel(r): return web.Response(text=PANEL, content_type="text/html")
async def index(r): return web.FileResponse(DIST / "index.html")
app = web.Application()
app.router.add_get("/ws", ws); app.router.add_get("/__state", state); app.router.add_get("/__names", names); app.router.add_get("/__panel", panel)
app.router.add_get("/", index); app.router.add_static("/", DIST)
web.run_app(app, host="0.0.0.0", port=PORT, print=None)
