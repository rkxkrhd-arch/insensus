#!/usr/bin/env python3
# infra/preview/server.py: 화면 앱 미리보기용 가짜 서버 (S15P31E111-181)
#
# 단말 없이 develop 의 화면을 보려고 둔다. 번들(dist)을 내주고, /ws 로 정해 둔 상태를 민다.
# 값은 전부 가짜다. 발언권 판정도 없다. 화면이 보낸 명령은 로그에 적고 버린다.
#
# 메시지 모양의 정본은 backend/device/screen_ws.py 다. 저쪽이 바뀌면 여기를 손으로 맞춘다.
# 단말에서는 돌지 않는다. 운용 이미지에도 넣지 않는다.
#
# 돌려 보기
#   python3 infra/preview/server.py frontend/dist 8090   → http://127.0.0.1:8090/__panel

import asyncio
import html
import logging
import sys
from pathlib import Path

from aiohttp import WSMsgType, web

_log = logging.getLogger("preview")

V = 3  # 계약 판 번호 (screen_ws.py V)

# nginx 는 60초 동안 아무것도 안 오면 프록시 연결을 끊는다 (proxy_read_timeout 기본값).
# 상태를 안 바꾸는 동안에도 연결이 살아 있게 ping 을 보낸다. 값은 screen_ws.py HEARTBEAT_S 와 같다
HEARTBEAT_S = 20.0

# 못 받는 화면 하나가 다른 화면까지 붙잡지 않게 한다. 멎은 화면은 하트비트가 곧 끊는다
SEND_TIMEOUT_S = 2.0

# 공개 주소에서 받는다. 화면 명령은 짧다 (cmd_id 를 더해도 200바이트 안쪽)
MAX_MESSAGE_BYTES = 4096

MODERATOR_NO = "ssafy-01"
PARTICIPANT_NO = "ssafy-02"
OTHER_NO = "ssafy-03"


def message(kind, payload):
    return {"type": kind, "v": V, "payload": payload}


def device_info(role):
    no = MODERATOR_NO if role == "moderator" else PARTICIPANT_NO
    return message("device.info", {"deviceNo": no, "role": role, "lang": "ko", "configured": True})


def participant_floor(status, speaker=None, **extra):
    current = {"deviceNo": speaker} if speaker else None
    return message("floor.state.participant", {"status": status, "currentSpeaker": current, **extra})


def moderator_floor(session="running", speaker=None, queue=(), **extra):
    payload = {
        "session": session,
        "currentSpeaker": speaker,
        "turn": 5,
        "queue": list(queue),
        "devices": [
            {"deviceNo": PARTICIPANT_NO, "connection": "ok"},
            {"deviceNo": OTHER_NO, "connection": "ok"},
        ],
        **extra,
    }
    if session == "running":  # 세션이 돌 때만 붙는다 (screen_ws.py _moderator_message)
        payload["sessionElapsedSec"] = 134
    return message("floor.state.moderator", payload)


def connection(status="ok"):
    return message("connection.status", {"status": status})


def utterance(sender, text, role=None):
    """발화 한 줄. seq 는 보낼 때 매긴다. 역할은 진행자 단말에서만 싣는다 (screen_ws.py _peer_role)."""
    payload = {"fromDeviceNo": sender, "srcLang": "ko", "original": text}
    if role is not None:
        payload["fromRole"] = role
    return message("utterance", payload)


def _participant(*floor_args, status="ok", said=None, **floor_extra):
    events = [device_info("participant"), participant_floor(*floor_args, **floor_extra), connection(status)]
    return events + ([said] if said else [])


def _moderator(*floor_args, said=None, **floor_extra):
    events = [device_info("moderator"), moderator_floor(*floor_args, **floor_extra), connection()]
    return events + ([said] if said else [])


def _faulted(role, *floors):
    """마이크 열기 실패 반납 (S15P31E111-202). 발언권 상태 여럿을 차례로 민다.

    화면은 lastEndReason 이 device_fault 로 바뀌는 순간과 그 직전 발언자로 안내한다. 끝난 단말 번호는
    안 실려 온다 (screen_ws.py _participant_message · _moderator_message). 그래서 발언 시작을 먼저 보낸다
    """
    return [device_info(role), *floors, connection()]


QUEUE = [{"deviceNo": PARTICIPANT_NO, "waitingSec": 12}, {"deviceNo": OTHER_NO, "waitingSec": 4}]

# 상태 이름 → 그 상태에서 화면이 받는 메시지. 패널의 버튼 순서가 이 순서다
STATES = {
    "참여자 세션 전": _participant("session_idle"),
    "참여자 대기": _participant("idle"),
    "참여자 요청 중": _participant("requesting"),
    "참여자 발언 중": _participant(
        "speaking", PARTICIPANT_NO, silenceSec=7, recognizedText="오늘 작업은 오른쪽부터 시작합니다."
    ),
    "참여자 수신 중": _participant("idle", MODERATOR_NO, said=utterance(MODERATOR_NO, "모니터를 잘 보세요.")),
    "참여자 연결 끊김": _participant("disconnected", status="lost"),
    # 승인 → 단말이 스스로 대기로 돌림(진행자 확인 전, control/device_link.py _give_up) → 진행자 확인
    "참여자 마이크 실패": _faulted(
        "participant",
        participant_floor("speaking", PARTICIPANT_NO),
        participant_floor("idle", PARTICIPANT_NO),
        participant_floor("idle", lastEndReason="device_fault"),
    ),
    "진행자 세션 전": _moderator("none"),
    "진행자 세션 중": _moderator(),
    "진행자 대기열 2명": _moderator(queue=QUEUE),
    "진행자 참여자 수신": _moderator(
        speaker={"deviceNo": PARTICIPANT_NO, "role": "participant"},
        queue=QUEUE[1:],
        said=utterance(PARTICIPANT_NO, "출구는 어디에 있나요", "participant"),
    ),
    "진행자 본인 발언": _moderator(
        speaker={"deviceNo": MODERATOR_NO, "role": "moderator", "silenceSec": 3},
        recognizedText="진행자 공지입니다.",
    ),
    "진행자 참여자 마이크 실패": _faulted(
        "moderator",
        moderator_floor(speaker={"deviceNo": PARTICIPANT_NO, "role": "participant"}, queue=QUEUE[1:]),
        moderator_floor(queue=QUEUE[1:], lastEndReason="device_fault"),
    ),
}
FIRST_STATE = "참여자 대기"

PANEL = """<!doctype html>
<html lang="ko">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>화면 앱 미리보기</title>
<style>
  body { font: 15px/1.5 system-ui, sans-serif; margin: 18px; background: #f4f4f2; color: #222; }
  h1 { font-size: 19px; margin: 0 0 8px; }
  p { margin: 0 0 10px; color: #555; }
  .fake { padding: 8px 12px; background: #fff3cd; border: 1px solid #d9b44a; color: #5c4400; }
  button { font: inherit; margin: 2px; padding: 5px 10px; border: 1px solid #aaa; background: #fff;
           border-radius: 3px; cursor: pointer; }
  button.on { background: #1b3a5c; color: #fff; border-color: #1b3a5c; }
  .row { display: flex; gap: 18px; flex-wrap: wrap; margin-top: 12px; }
  figure { margin: 0; max-width: 100%%; overflow-x: auto; }
  figcaption { font-size: 13px; color: #555; margin-bottom: 3px; }
  .frame { width: 480px; height: 320px; border: 1px solid #888; background: #000; overflow: hidden; }
  iframe { width: 800px; height: 480px; border: 0; transform: scale(.6, .6667); transform-origin: 0 0; }
</style>
<h1>화면 앱 미리보기 · develop %(version)s</h1>
<p class="fake"><strong>이 화면의 데이터는 전부 가짜입니다.</strong>
미리보기용 서버가 정해 둔 상태를 보냅니다. 실제 단말·백엔드와 연결되어 있지 않고, 화면의 버튼을 눌러도 상태가 바뀌지 않습니다.</p>
<p><strong>화면 조건:</strong> 800×480 으로 그린 뒤 가로 0.6, 세로 0.6667 로 줄여 480×320 프레임에 넣었습니다.
800×480 은 단말 기록(10/15)에서 온 값이고 Pi 에서 직접 재지 않았습니다. 기준은 S15P31E111-69 에서 정합니다.</p>
<p>아래 버튼으로 상태를 바꿉니다. 지금 이 주소를 보는 사람 모두에게 같은 상태가 갑니다.
화면이 설정 화면이면 프레임 안의 입장 줄을 누르세요.</p>
<div id="states"></div>
<div class="row">
  <figure><figcaption>V1 ( / ) · 800×480 → 480×320</figcaption><div class="frame"><iframe src="/" title="V1"></iframe></div></figure>
  <figure><figcaption>V2 ( /v2.html ) · 800×480 → 480×320</figcaption><div class="frame"><iframe src="/v2.html" title="V2"></iframe></div></figure>
</div>
<script>
  const box = document.getElementById("states");
  fetch("/__names").then((r) => r.json()).then(({ names, current }) => {
    for (const name of names) {
      const button = document.createElement("button");
      button.textContent = name;
      button.className = name === current ? "on" : "";
      button.onclick = async () => {
        await fetch("/__state?name=" + encodeURIComponent(name), { method: "POST" });
        for (const other of box.children) other.className = "";
        button.className = "on";
      };
      box.append(button);
    }
  });
</script>
</html>
"""


class Preview:
    """지금 상태 하나와 붙어 있는 화면들. 상태는 보는 사람 모두가 함께 쓴다."""

    def __init__(self, dist):
        self.dist = Path(dist)
        self.current = FIRST_STATE
        self.sockets = set()
        self.seq = 0

    def _events(self):
        """지금 상태의 메시지. 발화에는 보낼 때 순번을 매긴다 (계약 §5-4)."""
        events = []
        for event in STATES[self.current]:
            if event["type"] == "utterance":
                self.seq += 1
                event = message("utterance", {"seq": self.seq, **event["payload"]})
            events.append(event)
        return events

    async def _send(self, sock, events):
        try:
            async with asyncio.timeout(SEND_TIMEOUT_S):
                for event in events:
                    await sock.send_json(event)
        except (ConnectionError, TimeoutError):
            self.sockets.discard(sock)

    async def ws(self, request):
        sock = web.WebSocketResponse(heartbeat=HEARTBEAT_S, max_msg_size=MAX_MESSAGE_BYTES)
        await sock.prepare(request)
        self.sockets.add(sock)
        try:
            await self._send(sock, self._events())
            async for msg in sock:
                if msg.type is WSMsgType.TEXT:
                    _log.info("화면 명령 (버린다): %.200s", msg.data)
        finally:
            self.sockets.discard(sock)
        return sock

    async def set_state(self, request):
        name = request.query.get("name")
        if name not in STATES:
            raise web.HTTPNotFound(text="모르는 상태다")
        self.current = name
        events = self._events()
        await asyncio.gather(*(self._send(sock, events) for sock in list(self.sockets)))
        return web.json_response({"ok": True, "state": name})

    async def names(self, _request):
        return web.json_response({"names": list(STATES), "current": self.current})

    async def panel(self, _request):
        return web.Response(text=PANEL % {"version": html.escape(self._version())}, content_type="text/html")

    async def index(self, _request):
        return web.FileResponse(self.dist / "index.html")

    def _version(self):
        """배포할 때 dist 옆에 적어 둔 커밋. 없으면 모른다고 쓴다."""
        try:
            return (self.dist.parent / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            return "커밋 모름"


async def _no_cache_html(_request, response):
    """HTML 은 매번 확인하게 한다. 안 그러면 배포한 뒤에도 웹 브라우저가 옛 화면을 보여 줄 수 있다."""
    if response.content_type == "text/html":
        response.headers["Cache-Control"] = "no-cache"


def build_app(dist):
    preview = Preview(dist)
    app = web.Application()
    app.on_response_prepare.append(_no_cache_html)
    app.router.add_get("/ws", preview.ws)
    app.router.add_post("/__state", preview.set_state)
    app.router.add_get("/__names", preview.names)
    app.router.add_get("/__panel", preview.panel)
    app.router.add_get("/", preview.index)
    app.router.add_static("/", preview.dist)
    return app


def main():
    if len(sys.argv) != 3:
        sys.exit("사용법: server.py <dist 폴더> <포트>")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    # 끊을 때 붙어 있는 화면을 오래 기다리지 않는다. docker stop 은 10초 뒤 강제로 끝낸다
    web.run_app(build_app(sys.argv[1]), host="0.0.0.0", port=int(sys.argv[2]),
                print=None, access_log=None, shutdown_timeout=2)


if __name__ == "__main__":
    main()
