# 기기 내부 통신: Python 백엔드 ↔ React 키오스크 (HTTP + WebSocket)

> 작성일: 2026-10-12 · 대상 트랙: 네트워크·프로토콜
> 1차 출처
> - RFC 6455 The WebSocket Protocol: https://www.rfc-editor.org/rfc/rfc6455.html
> - FastAPI WebSockets: https://fastapi.tiangolo.com/advanced/websockets/
> - aiohttp WebSockets: https://docs.aiohttp.org/en/stable/web_quickstart.html#websockets
> - MDN WebSocket API: https://developer.mozilla.org/en-US/docs/Web/API/WebSocket
> - Python asyncio `call_soon_threadsafe`: https://docs.python.org/3/library/asyncio-eventloop.html#asyncio.loop.call_soon_threadsafe

---

## 1. HTTP vs WebSocket

| | HTTP (REST) | WebSocket |
|---|---|---|
| 방향 | 클라이언트 요청 → 서버 응답 | **양방향**, 서버가 언제든 push |
| 연결 | 요청마다(keep-alive로 재사용 가능) | HTTP **Upgrade** 핸드셰이크 후 한 TCP 연결 유지 (RFC 6455 §1.3, §4) |
| 프레이밍 | 요청/응답 메시지 | text/binary 프레임, ping/pong 제어 프레임 (§5.5.2–5.5.3) |
| 적합 용도 | 설정 조회·변경, "발언권 요청 버튼" 같은 명령 | 발화 텍스트 도착, 발언권 상태 변화, RSSI 경고 같은 **이벤트 스트림** |

- 우리 구조에서는 React와 백엔드가 **같은 Pi의 localhost** 에서 통신 → 지연·손실은 사실상 없음. 문제는 **프로세스 재시작/브라우저 새로고침**뿐.
- 흔한 패턴: **명령은 HTTP POST, 이벤트는 WebSocket push**. (모든 것을 WS로 해도 되지만 요청-응답 매칭을 직접 구현해야 함)
- 대안: SSE(Server-Sent Events) — 서버→클라 단방향이면 충분하고 브라우저 자동 재연결 내장. 명령은 HTTP로 보내므로 SSE로도 충분할 수 있음.

## 2. 디바이스에서의 서버
```python
# FastAPI (Starlette 기반) — 개념 스케치
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
app = FastAPI()
clients: set[WebSocket] = set()

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "snapshot", **current_state()})   # 접속 즉시 현재 상태
    try:
        while True:
            await ws.receive_text()        # 클라→서버 메시지(있다면), 끊김 감지 용도
    except WebSocketDisconnect:
        clients.discard(ws)

async def broadcast(event: dict):
    for ws in list(clients):
        try:
            await ws.send_json(event)
        except Exception:
            clients.discard(ws)
```
- aiohttp도 `web.WebSocketResponse()`로 동일 패턴 구현 가능. 팀이 익숙한 쪽 선택.
- 키오스크는 localhost 전용이므로 `127.0.0.1` 바인딩 권장 (외부 노출 불필요).

## 3. MQTT 이벤트 → React로 push (스레드 경계 주의)
```
 paho 네트워크 스레드                asyncio 이벤트 루프(FastAPI)            React
 on_message(msg) ──call_soon_threadsafe──▶ queue.put_nowait(evt) ──▶ broadcast() ──WS──▶ setState
```
- paho `loop_start()`의 콜백은 **별도 스레드**에서 실행된다. 여기서 `await ws.send_json()`을 직접 부를 수 없다.
- `loop.call_soon_threadsafe(queue.put_nowait, evt)` 로 asyncio 큐에 넣고, 루프 쪽 태스크가 꺼내 브로드캐스트. (또는 asyncio 네이티브 MQTT 클라이언트 aiomqtt 사용)
- 백엔드는 MQTT 메시지를 그대로 넘기지 말고 **UI용 이벤트로 변환**(번역 결과 포함, 내부 필드 제거)하는 것이 계층 분리에 좋다.

## 4. 재연결
- 브라우저 `WebSocket`은 **자동 재연결이 없다**(MDN). React 쪽에서 `onclose` → 지수 백오프(예: 0.5s, 1s, 2s … 최대 5s) 재연결 구현.
- 재연결 직후 서버가 **snapshot**을 보내 상태를 통째로 동기화 → 끊긴 동안 놓친 이벤트를 따로 재전송할 필요 없음 (floor-control.md의 "상태 스냅샷" 원칙과 같음).
- 서버 측 생존 확인: WS ping/pong(RFC 6455 §5.5.2–3) 또는 앱 레벨 heartbeat. localhost라 길게 잡아도 됨.
- UI에는 **세 가지 연결 상태를 구분 표시**: ① UI↔백엔드 끊김(로컬 문제), ② 백엔드↔브로커 끊김(네트워크/사회자 문제), ③ 신호 약함(RSSI 경고).

## 설계 시 결정해야 할 질문
1. 명령은 HTTP, 이벤트는 WS로 나눌 것인가, 전부 WS로 할 것인가? (또는 SSE)
2. UI 이벤트 스키마(타입 목록, snapshot 포맷)는 누가, 언제 확정하는가? (프론트 트랙과 합의)
3. FastAPI vs aiohttp, paho(스레드) vs aiomqtt(asyncio)?
4. 백엔드 재시작 시 키오스크 화면 동작(재연결 중 표시, 자동 새로고침)?
5. 연결 상태 3종(UI-백엔드 / 백엔드-브로커 / RSSI)을 UI에서 어떻게 구분 표시할 것인가?
