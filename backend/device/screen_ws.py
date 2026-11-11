# screen_ws.py: 화면 앱이 붙는 WebSocket 서버 (S15P31E111-163)
#
# ---- 이 파일은 무엇인가 ----
#
# 단말 안에서 도는 화면 앱(Chromium 키오스크의 React 번들)과 백엔드를 잇는 자리다.
# 화면 앱을 내주는 HTTP 서버(httpd.py)와 **같은 포트에 /ws 를 더 단다.** 그래야 화면 앱이
# 자기를 내려받은 주소를 그대로 ws 로 바꿔 붙을 수 있다.
#
# 메시지 모양은 화면 쪽과 합의한 계약 v3 (2026-11-03, 이승현님께 전달) 이다.
# 그 문서는 저장소에 없다 (팀 결정 2026-10-27). 여기 주석이 저장소 쪽 정본이다.
#
# ---- ⚠️ 길을 새로 내는 것이 아니다 ----
#
# 화면이 누른 것을 A(control/)에 넘기는 길은 **전부터 있었다.** control/fake_b.py 가
# 키보드로 그 길을 밟고 있고(`/screen grant ssafy-02`), 받는 자리도 control/node.py 의
# on_screen 이 이미 서 있다. 사건 종류도 contract/events.py 에 다 있다.
#
#   지금까지   사람이 키보드로 친다 → fake_b 가 ScreenGrant 로 바꾼다 → to_control → A
#   여기부터   화면 앱이 JSON 을 보낸다 → **이 파일이** ScreenGrant 로 바꾼다 → to_control → A
#
# 그래서 이 파일이 하는 일은 둘뿐이다 — **JSON 을 사건으로** 바꾸는 것과 **사건을 JSON 으로**
# 바꾸는 것. 발언권 규칙은 하나도 들어오지 않는다. 받을지 말지는 전부 A 가 판정한다.
# ⚠️ 예외가 셋 있다 - 밑줄 명령(suggest.*)은 사건으로 안 바꾸고 B 에 넘긴다 (아래 "오인식 의심 단어 밑줄").
#
# ---- 누가 이 객체를 들고 있나 ----
#
# 진짜 B(device/device_b.py)가 들고 있고, A 는 이 파일을 모른다. B 가 A 에게서 받은 사건을
# 그대로 넘겨 주고, 이 파일이 넘긴 화면 조작은 B 의 입구로 A 에 올라간다.
#
#   main.py          httpd 의 app 에 /ws 를 단다 (attach)
#   DeviceB.start    to_control 과 루프, 밑줄 명령을 받을 함수를 받는다 (start)
#   DeviceB.handle   A → B 사건을 그대로 넘겨받는다 (handle)
#   DeviceB.close    붙은 화면을 닫고 1초 타이머를 세운다 (close)
#
# **왜 B 안인가.** 2026-11-04 에 저장소 밖 사본에 세워 두 가지로 재 봤다. 화면 둘이 승인을
# 거의 같이 보내는 판에서, 서버를 B 밖에 따로 두고 사건을 B 와 양쪽에 넘기면 **거부가 두
# 곳에서 나고 한 곳은 주인이 없다** — 그쪽은 화면을 모르니 어느 화면 것인지 적을 수가 없다.
# B 안에 두면 한 곳에서만 난다. 나머지 둘(발언권이 한 번만 옮겨지나 · 답이 보낸 화면에
# 돌아가나)은 양쪽이 같았다.
#
# ---- 스레드 ----
#
# **거의 전부 루프 스레드다.** attach · start · handle · close 와 WebSocket 처리기가 다
# A 의 asyncio 루프 위에서 돈다. 다른 스레드에서 불리는 함수는 아래 일곱이다. attached() 말고는 call_soon_threadsafe 로
# 루프에 넘기고, attached() 만 넘기지 않고 그 자리에서 읽는다.
#
#   spoken()          받아 적는 쪽의 작업 스레드
#   translated()      재생 스레드
#   suggest_done()    보류 타이머 · 루프 · 끝내기(close) 스레드 (device_b.py _release)
#   dial() · select() gpiozero 스레드 (아래 "다이얼")
#   audio()           카드 감시 스레드 (아래 "오디오 장치", S15P31E111-218)
#   attached()        받아 적는 쪽의 작업 스레드. _loop 과 화면 목록을 락 없이 읽기만 한다 (device_b.py _suspects)
#
# ---- 오디오 장치 (S15P31E111-218) ----
#
# 오디오 장치(USB 카드)가 빠지면 device.info 에 audio 칸을 실어 다시 민다. 새 메시지를 안 만든다 - device.info 가
# 이 단말의 상태를 담는 메시지이고, 붙자마자 미는 묶음(_snapshot)에도 이미 들어 있다.
#
#   audio   "ok" (있다) · "missing" (없다 - 화면이 「오디오 장치 없음」을 그릴 값)
#           카드를 안 보는 회차(감시가 없다 · /proc/asound 가 없다)에는 **칸째로 뺀다** (위 "못 채우는 칸"과 같은 규칙)
#   보내는 때  바뀔 때만. 감시 스레드가 0.25초마다 보지만 바뀐 때만 부른다 (device_b.py _on_card)
#
# ⚠️ 화면 앱은 아직 이 칸을 안 읽는다 (frontend/src/types/protocol.ts DeviceInfo 에 칸이 없다). 그리는 일은 화면 쪽 스토리다
#
# ---- 오인식 의심 단어 밑줄 (S15P31E111-191) ----
#
# 받아 적은 문장에 의심 단어가 있으면 B 가 그 문장을 상대에게 보내기 전에 잠시 보류한다
# (device_b.py 머리 "-191"). 그동안 말한 사람 화면이 밑줄을 보이고 후보를 고르게 한다.
#
#   B → 화면   utterance 에 suspects · localId · holdSec 을 더 싣는다. 보류한 문장에만 붙는다
#              suspects = [{start, end, heard, cands}]  start·end 는 원문 글자 위치(0부터, end 는 그 앞까지)
#              holdSec  보류 시간(초). 화면이 남은 시간 막대를 그릴 때 쓸 값이다 (S15P31E111-201).
#                       ⚠️ 지금 화면 앱은 안 읽는다
#              suggest.done {localId, text, by}  보류가 풀린 순간 한 번 (S15P31E111-201)
#                text 는 상대에게 나가는 글, by 는 pick · keep · timeout · end
#                ⚠️ 실제로 나간 때가 아니라 **정해진 때**다. 앞에 보류 문장이 있으면 Spoken 은 더 늦게 나간다
#                받아 적힌 글(recognizedText)의 그 문장도 text 로 바꾼다. 이번 발언의 문장일 때만 (_suggest_done)
#                ⚠️ end(단말이 끝나며 보냄)는 화면에 닿지 않는다 - DeviceB.close 가 화면부터 닫는다.
#                   화면은 끊기면 덮개를 스스로 닫는다 (이승현님 11/09). 다시 보내지 않는다
#   화면 → B   suggest.pick {localId, start, end, term}  이 후보로 고쳐 보낸다
#              suggest.touch {localId}                   보류 타이머를 처음부터 다시 잰다
#              suggest.keep {localId}                    원래 문장 그대로 보낸다
#
# ⚠️ **이 셋은 A 로 안 간다.** 발언권과 상관없는 B 안의 일이라 계약(contract/events.py)에 사건이
#    없다. 다른 화면 명령은 전부 사건으로 바뀌어 A 로 가는데, 이 셋만 start() 가 받은 함수로 넘긴다.
#    결과(command.result)도 안 돌려준다 - 받을지 말지를 A 가 판정하는 명령이 아니다.
#
# ⚠️ localId 는 화면이 매기는 seq 와 **다른 번호**다. seq 는 화면 줄 번호이고, localId 는 B 가
#    상대에게 보낼 문장(Spoken.local_id)에 붙인 번호라 고른 결과가 **어느 보류 문장**인지 가리킨다.
#
# ---- 다이얼 (S15P31E111-206) ----
#
# 다이얼은 A 를 안 거치고 화면으로만 간다. 메뉴를 움직이는 것은 화면 앱 혼자 하는 일이고,
# 발언권과는 무관하다 (device/gpio_in.py 머리). 그래서 contract/events.py 에 사건이 없다.
#
#   B → 화면   input.dial    {step: 1 | -1}   한 스텝에 하나. 시계방향 +1. 모아서 보내지 않는다
#              input.select  {}               다이얼을 눌렀다
#
# 붙은 화면 **모두에게** 민다. 붙은 화면이 없거나 start() 전·close() 뒤면 버린다 - 쌓아 두지 않는다.
# 뜻(이동인지 값 바꾸기인지)은 화면이 읽는다. 이 층은 「한 스텝 돌았다 / 눌렸다」까지다.
#
# ---- ⚠️ 계약이 정했는데 **아직 못 채우는 칸** ----
#
# 빈 칸은 **칸째로 뺀다.** 그럴듯한 값으로 채우지 않는다 — 채우면 화면이 그것을 값으로 그린다.
# 이 단말 언어를 남의 언어 자리에 넣으면 「남이 다 나와 같은 언어」로 보이는데, 통역 단말에서
# 그보다 나쁜 거짓말이 없다.
#
#   단말별 언어        FloorView 에 칸이 없다. 참여자 단말은 단말 정보를 구독조차 안 한다 → 김상해님 자리
#   연결 숫자         재시도 횟수 · 마지막 수신 후 경과가 B 에 넘어오는 사건에 없다 → ok · lost 둘만
#   남의 발언자 무음    무음은 말하는 단말이 제 시계로 잰다. 진행자 단말은 남의 무음 경과를 모른다
#   남의 발화 역할     진행자 단말에서만 가린다 (아래 _peer_role)
#
# ⚠️ **반대 방향으로 빈 칸이 하나 더 있다** — 값은 오는데 내릴 자리가 없다.
#    FloorView.warnings(진행자 둘 · 단말 번호 겹침)와 FloorView.leaving(범위 이탈)은
#    계약 v3 에 칸이 아예 없다. 지금은 **안 내린다.** 칸이 생기면 여기서 실으면 된다.
#
# ---- 발화 한 줄은 메시지 **둘 이상**으로 간다 (S15P31E111-178) ----
#
# 원문과 번역문이 나는 시각이 다르다. 원문은 발화가 도착한 그 순간 나오고(루프 스레드),
# 번역문은 번역기가 구를 내놓을 때마다 나온다(재생 스레드, 중앙 0.21초·최악 0.37초).
# 한 메시지에 같이 실으면 원문이 번역을 기다려 0.77초 늦는다 (티켓 2-2 실측). 그래서 나눈다.
#
#   utterance              원문 한 줄. seq 를 **여기서** 매긴다
#   utterance.translated   그 seq 의 번역문. 구가 나올 때마다 한 번씩
#
# ⚠️ **번역문은 지금까지 옮긴 전부를 담는다** - 구 하나가 아니다. 통이 차서 하나가 버려져도
#    다음 것이 메운다 (아래 OUT_MAX 주석: 자막은 한 번뿐이고 다시 안 보낸다).
#
# ⚠️ **마침 신호가 메시지 하나를 더 쓴다.** done=true 를 마지막 구에 얹으려면 「이것이
#    마지막인가」를 알아야 하는데, 구를 하나 쥐고 다음 구를 기다려야 알 수 있다. 그러면
#    첫 자막이 0.21초에서 0.4초 안팎으로 밀린다(짐작) - 티켓이 (다)를 고른 까닭이 그 0.21초라 안 쥔다.
#    그래서 발화 하나가 쓰는 번역 메시지는 **구 수 + 1** 이다 (최악 4+1).
#
#   willTranslate=false   번역문이 영영 안 온다 (원래 같은 언어). 화면이 안 기다린다
#   willTranslate=true    뒤따라 온다. done=true 가 올 때까지 「번역 중」이다
#
# ⚠️ **자기 발화에는 번역문이 없다.** 번역은 듣는 단말이 한다 - 말하는 사람은 제 번역을
#    모른다 (계약 v3 §5-2). 그래서 _spoken 이 내리는 줄은 늘 willTranslate=false 다.
#
# ⚠️ **willTranslate=true 로 나간 줄은 반드시 닫힌다.** 그것이 약속이라, 번역을 못 하게 된
#    길에서도 done=true 가 간다 (device_b.py _close_subtitle). 닫는 메시지 넷을 이렇게 읽는다.
#
#   translated     stopped   화면이 읽을 말
#   차 있다         false     다 왔다
#   차 있다         true      끼어들기로 **중간에** 잘렸다
#   비어 있다       true      끼어들기로 **첫 구가 나오기도 전에** 잘렸다
#   비어 있다       false     번역을 **아예 못 했다** (번역기가 없거나 안 올라간 단말)
#
#    stopped 를 따로 둔 까닭은 **빈 글로 닫히는 일이 흔해서**다. 2026-11-06 노트북 회차에서
#    진행자가 끼어드니 구가 하나도 안 끝난 채 잘려 translated 가 "" 로 갔다. 발화 하나가 보통
#    구 하나라(실측 중앙 1개) 문장 중간에 끼어들면 **거의 늘 그렇게 된다.** stopped 가 없으면
#    화면이 그 줄을 「번역 결과가 빈 글」로 읽어, 아래 두 칸이 한 칸으로 뭉개진다.
#    ⚠️ 계약 v3 에 없는 칸이다. 이승현님과 맞출 자리다 (「중단됨」으로 보일지, 줄째로 지울지).
#
# ---- 대기 시간 · 세션 경과는 **B 가 제 시계로 잰다** ----
#
# A 가 넘기는 묶음에 시각이 없다. 그런데 대기열이 바뀌는 것도 세션이 시작되는 것도 B 가 보고
# 있으므로, 처음 본 때를 적어 두고 거기서부터 센다.
#
# ⚠️ 이 두 값은 **보낼 때 한 번 찍은 값**이다. 계약이 주기 전송을 「발언 중일 때」로만 정해
#    두어서, 아무도 말하지 않는 동안에는 다시 안 간다. 화면이 제 시계로 이어 세면 된다.
#
# ---- 계측 줄과 client.log (S15P31E111-183) ----
#
# 화면 앱은 파일을 못 쓴다. 그래서 본 것을 **작은 묶음으로 보내고 B 가 같은 JSON 줄로 적는다** (frontend/src/net/clientLog.ts).
#
#   화면 앱 → {"type": "client.log", "v": 3, "payload": {"entries": [{"ev", "t_ms", …}], "dropped": n}}
#     ev     cmd(명령 보냄) · state(받음) · ws(연결·끊김) → client_cmd · client_state · client_ws 줄
#     t_ms   화면 앱의 Date.now(). 같은 단말의 벽시계라 그 시각으로 줄을 찍는다. 원래 값은 extra.client_ms 에 둔다
#
# ⚠️ **계약 v3 을 안 바꾼다.** 이 type 을 모르는 백엔드는 위 "모르는 type" 길로 버린다. 답도 안 보낸다.
# ⚠️ **명령이 아니다.** A 로 안 올라가고 _pending 에도 안 든다.
# ⚠️ **허용한 칸에 정한 꼴의 값만 적는다** (CLIENT_FIELDS 위 표). 낱말 칸(type · what · status · reason)은 이 B 가
#    화면에 보내는 낱말만, 번호 칸(cmd_id · device …)은 영문·숫자 번호 꼴만 받는다. 그래서 한글이나 빈칸이 든
#    자막은 어느 칸으로도 못 들어온다. 뺀 칸은 이름만 그 줄의 cut 에 남는다.
#    ⚠️ 숫자가 든 영어 한 낱말(예: 「B2」)은 번호 칸으로 들어올 수 있다.
# B 가 본 것은 screen_cmd · screen_result · screen_push 다. 화면 쪽 줄과 cmd_id · seq 로 이어진다.
#
# ---- 돌려 보기 ----
#
#   cd backend && python -m main --name ssafy-01 --role moderator --lang ko --mic --mic-wav ko.wav
#   붙어 보기: python -c "import asyncio,aiohttp; ..."  (device/tests/test_screen_ws.py 가 그 모양이다)

import asyncio
import json
import logging
import re
import time

from aiohttp import WSMsgType, web

from contract.eventlog import EventLog, Stage, utt_key
from contract.events import (
    ButtonIntent,
    ButtonPress,
    CommandResult,
    DeviceState,
    DeviceStatus,
    FloorView,
    MicOpen,
    Play,
    RejectReason,
    ScreenGrant,
    ScreenRevoke,
    ScreenSessionEnd,
    ScreenSessionStart,
    ScreenToggle,
    SessionEnded,
    SessionStarted,
)
from device.log_gate import LogGate

_log = logging.getLogger(__name__)

PATH = "/ws"
V = 3  # 계약 판 번호. 봉투마다 실어 보낸다 - 화면 앱만 먼저 갱신된 회차를 로그로 잡으려고

TICK_S = 1.0  # 발언 중일 때 발언권 상태를 다시 보내는 주기 (계약 §5 "보내는 시점")


# 화면이 살아 있는지 보는 주기. 답이 없으면 aiohttp 가 그 연결을 닫고, 처리기가 끝나며 치워진다.
# ⚠️ 이것이 잡는 것은 **멎은 화면**이지 끊긴 망이 아니다 - 이 서버는 단말 안(127.0.0.1)에서만
#    들어서 망이 끊겨 조용해지는 길이 아예 없다. 브라우저 탭이 멎어 답을 안 하면 처리기가
#    영영 안 끝나고, 그 화면이 **붙은 수와 기다리는 명령 칸을 계속 차지한다.** 로그의 「지금 n개」도
#    그만큼 거짓이 된다. 멎은 화면은 돌아오면 제 재연결 규칙으로 다시 붙는다 (계약 §3)
HEARTBEAT_S = 20.0

# 역할·언어 값. control/floor_link.py 의 MODERATOR · PARTICIPANT 와 같은 글자다.
# device 는 control 을 import 하지 않아서(패키지 경계) 값을 옮겨 적었다 - contract 의
# EndReason 이 control/floor.py 의 Reason 을 옮겨 적은 것과 같은 자리다.
MODERATOR = "moderator"
PARTICIPANT = "participant"

# 참여자 화면이 그리는 다섯 상태. ⚠️ **계약의 글자가 contract 의 글자와 하나 다르다** -
# 세션 전이 계약에서는 session_idle 이고 contract/events.py 에서는 session_wait 다.
# 옮기는 자리가 여기다 (내부 사건 이름 ≠ WS 메시지 이름).
_STATUS = {
    DeviceStatus.SESSION_WAIT: "session_idle",
    DeviceStatus.IDLE: "idle",
    DeviceStatus.REQUESTING: "requesting",
    DeviceStatus.SPEAKING: "speaking",
    DeviceStatus.DISCONNECTED: "disconnected",
}

# 참여자 화면 버튼 셋이 싣는 뜻 (S15P31E111-187). 물리 버튼과 **같은 사건(ButtonPress)** 으로
# 가고, 화면 버튼만 뜻(intent)을 싣는다 - 받을지는 A 가 그 뜻과 지금 상태를 맞춰 본다
# (contract/events.py ButtonPress "판정", control/node.py on_button).
_INTENT = {
    "floor.request": ButtonIntent.REQUEST,
    "floor.cancel": ButtonIntent.CANCEL,
    "floor.release": ButtonIntent.RELEASE,
}

# 지금 받는 명령 여덟 - 진행자 화면 다섯 + 참여자 화면 버튼 셋. to_event 가 옮기는 것과
# **같아야 한다** - 어긋나면 모양이 틀린 명령이 「모르는 명령」으로 적혀, 화면이 이름을 틀리게
# 보낸 줄 알고 그쪽을 먼저 뒤지게 된다. 둘이 같은지는 device/tests/test_screen_ws.py 가 본다
COMMANDS = ("floor.grant", "floor.revoke", "session.start", "session.end", "floor.moderator_speak",
            *_INTENT)

# A 로 안 가고 B 안에서 끝나는 화면 명령 셋 (S15P31E111-191, 머리 "오인식 의심 단어 밑줄").
# COMMANDS 와 겹치면 안 된다 - 겹치면 어느 쪽으로 갈지가 _receive 의 순서에 달린다
SUGGEST_COMMANDS = ("suggest.pick", "suggest.touch", "suggest.keep")

# 화면 앱이 보내는 로그 묶음 (머리 "계측 줄과 client.log")
CLIENT_LOG = "client.log"
CLIENT_LOG_MAX = 100  # 묶음 하나에서 적는 줄 수. 넘는 것은 세어서 한 줄로 남긴다
CLIENT_VALUE_MAX = 64  # 번호 칸 값 하나의 글자 수. 모르는 명령 이름(screen_cmd kind)도 여기서 자른다
CLIENT_STAGES = {"cmd": Stage.CLIENT_CMD, "state": Stage.CLIENT_STATE, "ws": Stage.CLIENT_WS}

# 이 B 가 화면에 보내는 메시지 이름. 아래 message(...) 를 부르는 자리와 같아야 한다 - device/tests/test_screen_ws.py 가 본다
# 다이얼 둘(input.*)도 넣는다 - 화면 앱이 받은 메시지를 type 가리지 않고 client.log 에 남겨서, 빠지면 스텝마다 type 이 잘린다
SCREEN_TYPES = ("device.info", "connection.status", "floor.state.participant", "floor.state.moderator", "session",
                "utterance", "utterance.translated", "command.rejected", "suggest.done", "input.dial", "input.select")

# client.log 에서 적는 칸과 받는 값 (!116 리뷰 1). 안 맞는 값은 그 칸을 빼고, 뺀 칸 이름을 그 줄의 cut 에 남긴다.
# 화면 앱이 새 낱말을 보내기 시작하면 cut 에서 보인다. 그때 아래 목록에 더한다.
#
#   낱말 칸  type · what · status · reason   아래 _CLIENT_WORDS. 이 B 가 화면에 보내는 낱말과 화면 앱의 연결 낱말
#   번호 칸  cmd_id · session_id · device · from_device · speaker
#            영문·숫자를 - _ . : 로 이은 꼴, 숫자가 하나는 든다, 64자까지 (c-12 · s-e0000001-1 · ssafy-02)
#   수 칸    attempt · seq · queue   정수
#
# ⚠️ 글자 수만 보면 안 된다. 64자 아래 값을 다 받던 때는 짧은 자막이 what · reason 같은 칸에 실려 그대로 남았다
CLIENT_FIELDS = ("cmd_id", "type", "what", "attempt", "seq", "status", "speaker", "reason", "device", "from_device",
                 "session_id", "queue")
_CLIENT_WORDS = {
    "type": frozenset((*SCREEN_TYPES, *COMMANDS, *SUGGEST_COMMANDS)),  # 받은 메시지 이름 · 보낸 명령 이름
    "what": frozenset(("open", "close", "started", "ended")),  # 연결 (clientLog.ts ws) · 세션 (_session_message)
    # 참여자 (_STATUS) · 진행자 세션 (_moderator_message) · 연결 (_connection_message)
    "status": frozenset((*_STATUS.values(), "running", "none", "ok", "lost")),
    "reason": frozenset(r.value for r in RejectReason),
}
_CLIENT_NUMBERS = ("attempt", "seq", "queue")
_CLIENT_ID = re.compile(r"(?=[^0-9]*[0-9])[A-Za-z0-9]+(?:[-_.:][A-Za-z0-9]+)*")

# 화면 하나에 밀린 채 기다릴 수 있는 메시지 수. 여기까지 차면 **그 화면을 끊는다.**
#
# ⚠️ **버리고 이어 가지 않는다.** 상태 메시지는 늘 전부를 담아서(계약 §5) 버려도 다음 것이
#    바로잡지만, **발화 자막과 명령 거부는 한 번뿐이고 다시 안 보낸다** - 붙자마자 미는 묶음에도
#    자막은 없다(_snapshot). 조용히 버리면 받아 적힌 줄이 영영 사라지고, 거부가 버려진 쪽이면
#    누른 사람은 **버튼이 아무 일도 안 한 것으로** 본다. 끊으면 화면이 제 재연결 규칙으로 다시
#    붙어 상태를 받는다 - 자막의 빈 자리는 그대로지만 **빈 자리가 생긴 것이 보인다.**
OUT_MAX = 64

# 답을 기다리는 명령 수의 한도. 계약대로면 조작 하나에 결과 하나가 꼭 오므로 쌓일 수 없는데,
# 0 이 아닌 쪽으로 틀리면 눈에 띄고 이쪽으로 틀리면 조용히 샌다. 넘으면 오래된 것부터 버린다
PENDING_MAX = 64


def message(kind, payload):
    """화면에 보낼 봉투 하나. 계약 §4 의 모양이다."""
    return {"type": kind, "v": V, "payload": payload}


def to_event(body):
    """화면이 보낸 봉투 하나를 `contract/events.py` 의 사건으로 옮긴다. 못 옮기면 None.

    ⚠️ **여기서 받을지 말지를 가리지 않는다.** 모양이 맞으면 그대로 A 에 올리고, 받을지는
    A 가 판정한다 (contract/events.py "화면 조작" 절: "B 가 화면 앱에서 받아 그대로 넘긴다").
    여기서 거르는 것은 **사건으로 옮길 수조차 없는 것**뿐이다 - 모르는 이름, 빠진 필드.
    """
    payload = body.get("payload")
    if not isinstance(payload, dict):
        payload = {}
    kind = body.get("type")
    if kind in _INTENT:
        # turn 은 선택이다 - 지금 화면 앱은 안 싣는다 (contract ButtonPress.turn). 실려 있어도
        # 모양이 틀리면 **명령을 버리지 않고** 칸만 비운다. 안 실은 것과 같게 읽힌다
        return ButtonPress(_INTENT[kind], _turn(payload))
    match kind:
        case "floor.grant":
            return _with_device(ScreenGrant, payload)
        case "floor.revoke":
            return _with_device(ScreenRevoke, payload)
        case "session.start":
            return ScreenSessionStart()
        case "session.end":
            return ScreenSessionEnd()
        case "floor.moderator_speak":
            turn = _turn(payload)
            return ScreenToggle(turn) if turn is not None else None  # 진행자 토글은 turn 이 필수다
    return None


def _turn(payload):
    """payload 의 발언 번호. 정수가 아니면 None.

    ⚠️ bool 을 먼저 거른다. 파이썬에서 True 는 int 라 isinstance 를 통과하는데,
       그대로 실으면 A 가 발언 번호 1 과 못 가린다.
    """
    turn = payload.get("turn")
    return turn if isinstance(turn, int) and not isinstance(turn, bool) else None


def _with_device(make, payload):
    """대상 단말 번호를 싣는 명령(승인 · 회수) 하나."""
    device = payload.get("deviceNo")
    return make(device) if isinstance(device, str) and device else None


def _whole(value):
    """정수면 그대로, 아니면 None. 파이썬에서 True 는 int 라 먼저 거른다."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _client_value(field, value):
    """client.log 의 칸 하나에 적어도 되는 값인가 (CLIENT_FIELDS 위 표). value 는 None 이 아니다."""
    if field in _CLIENT_NUMBERS:
        return _whole(value) is not None
    if not isinstance(value, str):
        return False
    words = _CLIENT_WORDS.get(field)
    if words is not None:
        return value in words
    return len(value) <= CLIENT_VALUE_MAX and _CLIENT_ID.fullmatch(value) is not None


def target(event):
    """이 명령의 대상 단말 번호. 대상이 없는 명령이면 None (계약 §7 "deviceNo 는 대상이 있는 명령일 때만")."""
    return event.device if isinstance(event, (ScreenGrant, ScreenRevoke)) else None


class _Screen:
    """붙어 있는 화면 하나.

    ⚠️ **내보낼 것을 큐에 넣고 쓰는 일은 제 작업이 한다.** 보낼 때마다 작업을 새로 띄우면
    둘이 겹쳐 **순서가 뒤집힐 수 있다** - 상태 메시지는 늘 전부를 담으므로 옛 것이 나중에
    닿으면 화면이 지나간 상태를 그린 채로 멈춘다.
    """

    def __init__(self, ws, name):
        self.ws = ws
        self.name = name
        self.out = asyncio.Queue(maxsize=OUT_MAX)
        self.writer = None
        self.dropped = 0  # 통이 차서 비운 메시지 수. 누계다 - 끊긴 자국이 로그에 남는다
        self.closing = False  # 못 따라와서 끊는 중이다. 두 번 걸지 않는다

    def put(self, body):
        """내보낼 봉투 하나. **통이 찼으면 참** - 부르는 쪽이 그 화면을 끊는다 (OUT_MAX 주석).

        끊기로 했어도 통은 여기서 비워 둔다. 끊는 일은 루프가 이어 돌 때 끝나는데, 그동안
        미는 값이 더 들어오면 안 자라야 한다. 비우는 쪽은 **오래된 것부터**다.
        """
        dropped = False
        while True:
            try:
                self.out.put_nowait(body)
                return dropped
            except asyncio.QueueFull:
                try:
                    self.out.get_nowait()
                except asyncio.QueueEmpty:
                    continue  # ⚠️ 그 사이에 비었다. **돌아가면 이 봉투를 잃는다** - 다시 넣어 본다
                self.dropped += 1
                dropped = True


class ScreenServer:
    """화면 앱이 붙는 자리. 진짜 B 가 하나 들고 있는다.

    device_no · role · lang 은 이 단말의 설정이다 (main.py 의 --name · --role · --lang).
    lang 은 화면에서 고르면 DeviceB.set_lang 이 바꾼다 (S15P31E111-203). device.info 에만 쓰인다.
    configured 는 role · lang 이 둘 다 인자나 설정 파일에서 왔나다 (device/configured.py, main.py 가 판정).
    ⚠️ 기본값이 False 다. 판정을 빠뜨린 자리를 「설정됨」으로 덮지 않으려고 그렇게 뒀다
    silence_elapsed 는 "지금 발언에서 무음이 몇 초 흘렀나"를 돌려주는 함수다. 재고 있지
    않으면 None 을 돌려준다 (device/silence.py SilenceWatch.elapsed_s).
    now 는 시험에서 시계를 대신 주려고 둔다.
    """

    def __init__(self, device_no, role, lang, *, configured=False, silence_elapsed=None, now=None, log=None):
        self._log = log if log is not None else EventLog(device_no)
        self.device_no = device_no
        self.role = role
        self.lang = lang
        self.configured = configured
        self._silence_elapsed = silence_elapsed if silence_elapsed is not None else lambda: None
        self._now = now if now is not None else time.monotonic
        self._loop = None
        self._to_control = None
        self._on_suggest = None  # suggest.* 명령을 받는 함수 (kind, payload). start() 가 받는다
        self._screens = []  # 붙어 있는 화면들. 순서는 붙은 순서다
        self._numbered = 0  # 화면에 붙이는 번호. 로그에서만 쓴다
        self._tick = None  # 발언 중일 때 도는 1초 타이머
        # ⚠️ 닫는 작업을 **들고 있는다.** asyncio 는 작업을 약한 참조로만 쥐어서, 아무도 안
        #    들고 있으면 도는 중에 거둬질 수 있다 (쓰는 작업은 screen.writer 가 들고 있다)
        self._closers = set()
        # --- A 에게서 받아 들고 있는 것. 새 화면이 붙으면 이것을 다시 민다 ---
        self._state = None  # 마지막 DeviceState
        self._connection = None  # 마지막으로 보낸 연결 상태 봉투. 같으면 다시 안 보낸다
        self._floor = None  # 마지막 FloorView
        self._session = None  # 열려 있는 세션 ID. 없으면 None
        self._session_at = None  # 그 세션을 받은 때
        self._queued = {}  # 대기열 단말 → 처음 본 때
        self._last_end = None  # 직전 발언이 끝난 사유
        self._audio = None  # 오디오 장치 "ok" · "missing". 카드를 안 보면 None - device.info 에서 칸째로 뺀다 (머리 "오디오 장치")
        # --- 발화 ---
        self._seq = 0  # 화면이 쓰는 수신 순번. B 가 매긴다 (계약 §5-4)
        self._said = []  # 이번 발언에서 받아 적힌 문장들
        self._said_held = {}  # 보류한 문장의 localId → _said 안 자리. 고르면 그 자리를 고친 글로 바꾼다 (_suggest_done)
        self._said_turn = None  # 지금 열려 있는 개방의 발언 번호 (MicOpen 이 준다). 닫혀 있어도 남는다
        # --- 답을 기다리는 명령. ⚠️ 사전이 아니라 **목록**이다 (아래 _result) ---
        self._pending = []
        self._bad_gate = LogGate()  # 못 읽은 메시지
        self._slow_gate = LogGate()  # 못 따라와서 끊었다
        self._tick_gate = LogGate()  # 주기 전송에서 터졌다
        self._late_gate = LogGate()  # 주인을 못 찾은 결과
        self._lost_gate = LogGate()  # 넘칠 때 버린 기다리는 명령

    # ---- 세울 때 (루프 스레드) ----

    def attach(self, app, path=PATH):
        """화면 앱을 내주는 HTTP 서버에 /ws 를 더 단다. 서버를 세울 때 한 번.

        ⚠️ **정적 파일 라우트와 순서를 다툴 일이 없다.** aiohttp 3.10 부터 주소를 뒤에서부터
           잘라 가며 찾아서(UrlDispatcher.resolve), /ws 가 add_static("/") 보다 먼저 걸린다.
           2026-11-04 에 양쪽 순서를 다 세워 보고 확인했다 - 번들 폴더에 ws 라는 파일을 두어도
           여기가 받는다. 저장소는 aiohttp 3.14.5 로 고정돼 있다 (backend/requirements.txt).
           ℹ️ 그 전 판(3.10 미만)은 등록 순서대로 훑는다. 올리거나 내릴 때 이 줄을 같이 본다.

        on_shutdown 에도 단다. **안 달면 끝내기가 늘어진다** - 붙어 있는 WebSocket 처리기가
        살아 있으면 AppRunner.cleanup() 이 그것을 기다리는데, 단말에 주어진 시간은 5초다.
        close() 가 먼저 닫지만, close() 를 안 거치고 서버만 내리는 길(시험·예외)도 막는다.
        """
        app.router.add_get(path, self._serve)
        app.on_shutdown.append(self._shutdown)

    def attached(self):
        """붙어 있는 화면이 하나라도 있나. B 가 밑줄 문장을 보류할지 가를 때 본다 (device_b.py _suspects).

        ⚠️ **받아 적는 쪽의 작업 스레드**에서 불린다. 목록의 길이만 읽으므로 락 없이 된다. 읽은 직후에
           화면이 끊겨도 보류 시간이 지나면 그대로 나가므로 문장을 잃지 않는다.
        """
        return self._loop is not None and bool(self._screens)

    def start(self, to_control, on_suggest=None):
        """B 가 start(to_control) 을 받을 때 한 번. **루프 스레드**에서 불린다.

        on_suggest 는 suggest.* 명령을 받는 함수다 (kind, payload). A 로 안 가는 명령이라 to_control
        과 따로 받는다 (머리 "오인식 의심 단어 밑줄"). 안 주면 그 명령을 버리고 적는다.

        ⚠️ 루프 밖에서 불리는 길이 하나 있다 - 화면 서버를 안 세우고 B 만 띄우는 회차(시험)다.
           그때는 루프를 안 쥐고, 붙을 화면도 없어 미는 쪽이 전부 조용히 지나간다.
        """
        self._to_control = to_control
        self._on_suggest = on_suggest
        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            self._loop = None

    def close(self):
        """B 가 close() 를 받을 때 한 번. **루프 스레드**에서 불린다.

        1초 타이머를 세우고 붙어 있는 화면을 닫으라고 걸어 둔다. **기다리지 않는다** -
        닫히는 일은 루프가 이어서 돌 때 끝난다. 2026-11-04 실측으로 화면 스무 개가 붙은
        서버를 닫는 데 7 ms 였다 (단말에 주어진 5초의 0.2%).
        ⚠️ 그 값은 **멀쩡한 화면**으로만 잰 것이다. 브라우저가 멈춰 답이 없는 화면은 안 재 봤다.
        """
        self._stop_tick()
        loop, self._loop = self._loop, None
        if loop is None or loop.is_closed():
            return  # start() 전이거나 루프가 이미 닫혔다
        for screen in list(self._screens):
            if screen.writer is not None:
                screen.writer.cancel()
            self._close_later(loop, screen)

    def _close_later(self, loop, screen):
        """이 화면을 닫으라고 걸어 둔다. 기다리지 않는다. 작업은 끝날 때까지 들고 있는다."""
        screen.closing = True
        closer = loop.create_task(screen.ws.close())
        self._closers.add(closer)
        closer.add_done_callback(self._closers.discard)

    async def _shutdown(self, _app):
        """aiohttp 가 서버를 내릴 때. 남아 있는 화면에 닫으라고 **걸어 두고 기다리지 않는다.**

        ⚠️ **여기서 기다려도 시한이 안 묶인다.** aiohttp 는 이 신호를 부른 **뒤에** 처리기가
           끝나기를 따로 기다리는데(BaseRunner.cleanup 의 Server.shutdown), 그 시한은 여기와
           별개다. 앞서 여기에 2초를 걸어 두고 「시한을 묶었다」고 적었던 것이 **틀렸다** —
           그 뒤가 기본 60초였다. 기다리는 일은 한 자리에서 한 번만 한다: httpd.start 의
           cleanup_s 다. 여기서는 닫으라고 걸어 두기만 해서 그 기다림이 짧게 끝나게 돕는다.
        """
        loop = asyncio.get_running_loop()
        for screen in list(self._screens):
            if not screen.closing:
                self._close_later(loop, screen)

    # ---- A → B 사건 (루프 스레드) ----

    def handle(self, event):
        """B 가 A 에게서 받은 사건 하나. **루프 스레드**에서 불린다. 밀고 바로 돌아온다.

        발화(Play)면 그 줄에 매긴 seq 를 돌려준다. 그 밖에는 None 이다.
        ⚠️ **돌려주는 까닭**: 번역문이 뒤따라 갈 때 **같은 seq** 를 가리켜야 하는데(머리 "발화 한
           줄은 메시지 둘 이상으로 간다"), seq 를 매기는 곳이 여기라서다. B 가 받아 쥐고 있다가
           재생 스레드에 넘긴다 (device_b.py _Incoming). 사전에 적어 두고 나중에 찾는 길도 있는데,
           그러면 언제 지우나가 또 하나의 규칙이 된다.
        """
        match event:
            case DeviceState():
                self._state = event
                self._push_floor()
                # ⚠️ **값이 바뀔 때만** 보낸다 (계약 §5 "보내는 시점"). A 는 대기열만 바뀌어도
                #    단말 상태를 다시 보내는데, 그때 연결 상태는 그대로다 - 그대로 흘려보내면
                #    같은 줄이 회의 내내 쌓인다
                connection = self._connection_message()
                if connection != self._connection:
                    self._connection = connection
                    self._send_all(connection)
                self._tick_if_speaking()
            case FloorView():
                self._floor = event
                if event.ended is not None and event.reason is not None:
                    self._last_end = event.reason.value
                elif event.speaker is not None:
                    # ⚠️ 누가 말하기 시작했다. 「직전 발언이 이렇게 끝났다」는 지금 상태가 아니다 -
                    #    안 지우면 **회의 내내 남는다.** 계약이 이 칸을 언제까지 보일지는 안 적어
                    #    두었다. 여기서 정한 것이고 화면 쪽과 맞출 자리다
                    self._last_end = None
                self._push_floor()
            case MicOpen():
                # ⚠️ **받아 적힌 글을 여기서 비운다.** 발언권 쪽은 마이크 열기를 단말 상태·발언권
                #    상태보다 **먼저** 보낸다 (control/device_link.py sync). 그래서 새 발언의 첫
                #    화면 메시지가 만들어질 때 이미 비어 있다. 발언권 상태로 비우면 그 사이에
                #    끼는 단말 상태 한 장이 **앞 발언의 글**을 싣고 나간다
                self._said, self._said_turn, self._said_held = [], event.turn, {}
            case SessionStarted():
                self._session, self._session_at = event.session_id, self._now()
                self._last_end = None  # 새 세션이다. 지난 세션의 끝난 사유를 들고 가지 않는다
                self._send_all(self._session_message("started"))
            case SessionEnded():
                self._send_all(message("session", {"state": "ended", "sessionId": event.session_id}))
                if self._session == event.session_id:
                    # ⚠️ 다른 번호의 끝이면 그대로 둔다 (!116 리뷰 3). B(device_b.py _session_id)와
                    #    session_log.py ended 가 같은 규칙이다. 여기만 비우면 그 뒤 발화를 screen_push 는
                    #    세션 없이, B 의 play_cmd 는 그 세션으로 적어 두 줄이 한 발화로 안 이어진다
                    self._session, self._session_at = None, None
            case CommandResult():
                self._result(event)
            case Play():
                # 남이 보낸 발화. 원문을 **즉시** 내린다 - 번역문은 구가 나올 때마다 뒤따라 간다
                seq = self._utterance(event.sender, self._peer_role(), event.lang, event.text,
                                      translate=event.translate)
                self._log.event(Stage.SCREEN_PUSH, utt_key(self._session, event.turn, event.sender, event.index), seq=seq)
                return seq
            case _:
                pass  # 마이크 지시 · 재생 중단은 화면과 상관없다. 조용히 지나간다
        return None

    def mark_configured(self):
        """설정 파일에 role · lang 을 저장했다 (device/rest_api.py PUT /api/config). **루프 스레드**에서 불린다.

        configured 를 true 로 바꾸고 붙은 화면 모두에 device.info 를 다시 보낸다 (계약 v3 §7).
        이미 true 여도 보낸다 — PUT 에 대한 답을 화면이 WS 로도 한 번 받는 자리라서, 보내고 안 보내고가
        저장 전 값에 따라 갈리지 않게 했다.

        ⚠️ role 은 **안 바꾼다.**  저장한 역할은 다시 띄운 뒤부터 적용되므로, 그 전까지 화면이 받는
           역할은 지금 돌고 있는 역할이다 (rest_api.py 머리, 2026-11-09 결정).
           단말 유닛 안에서 역할이 바뀐 PUT 이면 이것을 안 부르고 유닛을 다시 띄운다 (rest_api.py on_role, S15P31E111-221).
           lang 은 바로 앞에서 DeviceB.set_lang 이 바꿨다 (S15P31E111-203). 이 device.info 가 새 언어를 싣는다.
        """
        self.configured = True
        self._send_all(self._device_info_message())

    def spoken(self, turn, lang, text, suspects=None, local_id=None, hold_s=None):
        """받아 적힌 문장 하나. ⚠️ **받아 적는 쪽의 작업 스레드**에서 불린다.

        suspects 는 의심 단어 목록(interp.asr.suggest.Suspect)이고, 있으면 local_id · hold_s 와 함께
        utterance 에 싣는다 (머리 "오인식 의심 단어 밑줄"). B 가 보류한 문장에만 준다.

        여기서 화면에 바로 쓰면 안 된다 - WebSocket 은 루프 스레드 것이다. 루프에 넘긴다.
        """
        loop = self._loop
        if loop is None:
            return  # start() 전이거나 이미 닫았다
        try:
            loop.call_soon_threadsafe(self._spoken, turn, lang, text, suspects, local_id, hold_s)
        except RuntimeError:
            pass  # 루프가 닫혔다. 끝내는 중에 마지막 문장이 오는 자리다 (device_b.py _send 와 같다)

    def _spoken(self, turn, lang, text, suspects, local_id, hold_s):
        """위 spoken() 이 루프 스레드에서 이어 도는 자리."""
        # 자기 발화도 화면에 올린다 (계약 §5-4). MQTT 를 돌아오지 않고 이 단말의 인식 결과를 그대로 쓴다 -
        # 그래서 화면에 뜬 자기 발화는 "내가 말한 것"이지 "실제로 나간 것"이 아니다.
        # ⚠️ **늦게 온 문장도 올린다.** 그 말은 실제로 했다
        # ⚠️ translate 는 **늘 거짓**이다. 번역은 듣는 단말이 하므로 말하는 사람은 제 번역을
        #    모른다 (머리 "자기 발화에는 번역문이 없다")
        extra = None
        if suspects:
            extra = {"localId": local_id,
                     "suspects": [{"start": x.start, "end": x.end, "heard": x.heard,
                                   "cands": [c.term for c in x.candidates]} for x in suspects]}
            if hold_s is not None:
                extra["holdSec"] = hold_s
        self._utterance(self.device_no, self.role, lang, text, translate=False, extra=extra)
        if turn != self._said_turn:
            # ⚠️ 마이크를 닫은 뒤에 하던 문장 하나가 더 온다 (D-32, device_b.py _stop_mic).
            #    그 문장은 **지난 발언 것**인데, 루프 스레드는 벌써 다음 발언을 받았을 수 있다.
            #    그대로 담으면 **지난 발언의 글이 지금 발언의 「받아 적힌 글」로 뜬다.**
            #    자막에는 올리고 지금 발언의 글로는 안 쓴다.
            #    ⚠️ **번호 크기로 가르면 안 된다.** 세션이 시작되면 발언 번호가 **0 으로 돌아간다**
            #       (control/floor.py SessionStart). 「지금 열린 개방의 번호와 같은가」로 가른다
            _log.info("지금 개방(%s)의 것이 아닌 문장이 왔다. 자막에만 올린다 (문장은 발언 %s)",
                      self._said_turn, turn)
            return
        if extra is not None:
            self._said_held[local_id] = len(self._said)
        self._said.append(text)
        self._push_floor()  # 받아 적힌 글이 늘었다. 1초를 기다리지 않고 바로 민다

    def dial(self, step):
        """다이얼 한 스텝 (+1 시계방향 / -1 반대). ⚠️ **gpiozero 스레드**에서 불린다 (머리 "다이얼")."""
        self._post_input(message("input.dial", {"step": step}))

    def select(self):
        """다이얼 누름. ⚠️ **gpiozero 스레드**에서 불린다 (머리 "다이얼")."""
        self._post_input(message("input.select", {}))

    def audio(self, present):
        """오디오 장치(USB 카드)가 있나 (머리 "오디오 장치"). ⚠️ **카드 감시 스레드**에서 불린다. 바뀌면 device.info 를 다시 민다.

        start() 전(루프가 없다)이면 값만 적어 둔다 - 붙는 화면이 _snapshot 으로 받는다.
        """
        value = "ok" if present else "missing"
        loop = self._loop
        if loop is None:
            self._audio = value
            return
        try:
            loop.call_soon_threadsafe(self._set_audio, value)
        except RuntimeError:
            pass  # 루프가 닫혔다 (spoken() 과 같다)

    def _set_audio(self, value):
        """위 audio() 가 루프 스레드에서 이어 도는 자리."""
        if value == self._audio:
            return
        self._audio = value
        self._send_all(self._device_info_message())

    def _post_input(self, body):
        loop = self._loop
        if loop is None:
            return  # start() 전이거나 이미 닫았다. 다이얼 입력은 버린다
        try:
            loop.call_soon_threadsafe(self._send_all, body)
        except RuntimeError:
            pass  # 루프가 닫혔다 (spoken() 과 같다)

    def suggest_done(self, local_id, text, by):
        """보류한 문장 하나가 정해졌다 (머리 "오인식 의심 단어 밑줄"). 어느 스레드에서 불러도 된다.

        ⚠️ 루프 스레드에서 불려도 바로 쓰지 않고 넘긴다. B 는 utterance(spoken)를 넘긴 **뒤에만** 이것을
           부르므로(device_b.py _on_text 가 _out_lock 안에서 spoken 을 부른다), 같은 큐를 타야 화면에
           utterance 보다 먼저 닿지 않는다.
        """
        loop = self._loop
        if loop is None:
            return  # start() 전이거나 이미 닫았다. 끝내기(by=end)는 여기서 버려진다 (머리)
        try:
            loop.call_soon_threadsafe(self._suggest_done, local_id, text, by)
        except RuntimeError:
            pass  # 루프가 닫혔다 (spoken() 과 같다)

    def _suggest_done(self, local_id, text, by):
        """위 suggest_done() 이 루프 스레드에서 이어 도는 자리."""
        self._send_all(message("suggest.done", {"localId": local_id, "text": text, "by": by}))
        # ⚠️ 받아 적힌 글(recognizedText)도 고친 글로 바꾼다. 안 바꾸면 1초마다 미는 발언권 상태가
        #    말하는 화면에 **고르기 전 글**을 계속 다시 그린다. 지난 발언의 문장이면 자리가 없다 - 지나간다
        at = self._said_held.pop(local_id, None)
        if at is not None and self._said[at] != text:
            self._said[at] = text
            self._push_floor()

    def translated(self, seq, text, done, stopped=False):
        """번역문 한 줄. ⚠️ **재생 스레드**에서 불린다 (device_b.py _play).

        seq 는 이 번역이 달릴 원문 줄의 번호다. handle(Play) 가 돌려준 값을 B 가 쥐고 있다가
        그대로 넘긴다. text 는 **지금까지 옮긴 전부**이고, done 은 더 올 것이 없다는 뜻이다
        (머리 "발화 한 줄은 메시지 둘 이상으로 간다").
        stopped 는 **끼어들기로 잘려서** 끝났다는 뜻이다. done 일 때만 싣는다.

        여기서 화면에 바로 쓰면 안 된다 - WebSocket 은 루프 스레드 것이다. spoken() 과 같다.
        """
        loop = self._loop
        if loop is None or seq is None:
            # seq 가 None 인 회차: 원문을 내리다 터졌다 (device_b.py handle 의 경계). 그 줄이
            # 화면에 없으므로 번역문만 보내면 어디에도 안 붙는다 - 조용히 버린다
            return
        try:
            loop.call_soon_threadsafe(self._translated, seq, text, done, stopped)
        except RuntimeError:
            pass  # 루프가 닫혔다. 끝내는 중에 마지막 구가 오는 자리다 (spoken() 과 같다)

    def _translated(self, seq, text, done, stopped):
        """위 translated() 가 루프 스레드에서 이어 도는 자리."""
        payload = {"seq": seq, "translated": text, "done": done}
        if done:
            # ⚠️ 닫는 메시지에만 싣는다. done=false 는 「아직 안 끝났다」라 어떻게 끝났나를 물을 자리가 아니다
            payload["stopped"] = stopped
        self._send_all(message("utterance.translated", payload))

    # ---- 화면 → B (루프 스레드, WebSocket 처리기) ----

    async def _serve(self, request):
        ws = web.WebSocketResponse(heartbeat=HEARTBEAT_S)
        await ws.prepare(request)
        self._numbered += 1
        screen = _Screen(ws, f"화면{self._numbered}")
        screen.writer = asyncio.create_task(self._write(screen), name=f"screen-ws-{self._numbered}")
        self._screens.append(screen)
        _log.info("화면이 붙었다 (%s, 지금 %d개)", screen.name, len(self._screens))
        for body in self._snapshot():
            screen.put(body)
        try:
            async for msg in ws:
                if msg.type is WSMsgType.TEXT:
                    self._receive(screen, msg.data)
                elif msg.type is WSMsgType.ERROR:
                    _log.warning("화면 연결에 오류가 났다 (%s): %r", screen.name, ws.exception())
        finally:
            self._forget(screen)
        return ws

    def _forget(self, screen):
        """끊긴 화면 하나를 치운다. **기다리던 명령도 같이 치운다** - 안 그러면 돌려줄 데가 없는
        채로 목록에 남아, 같은 명령이 다시 왔을 때 `is` 로 찾다가 죽은 칸을 먼저 만난다."""
        if screen.writer is not None:
            screen.writer.cancel()
        if screen in self._screens:
            self._screens.remove(screen)
        left = [item for item in self._pending if item[1] is not screen]
        waiting = len(self._pending) - len(left)
        self._pending = left
        _log.info("화면이 끊겼다 (%s, 남은 %d개, 답 못 준 명령 %d개, 버린 메시지 %d개)",
                  screen.name, len(self._screens), waiting, screen.dropped)

    def _receive(self, screen, data):
        """화면이 보낸 글 한 덩이."""
        try:
            body = json.loads(data)
        except ValueError:
            if self._bad_gate.fail():
                _log.warning("화면이 보낸 것을 못 읽었다 (%s): %.200r", screen.name, data)
            return
        if not isinstance(body, dict):
            if self._bad_gate.fail():
                _log.warning("화면이 보낸 것이 봉투가 아니다 (%s): %.200r", screen.name, body)
            return
        self._bad_gate.clear()
        kind = body.get("type")
        if kind in SUGGEST_COMMANDS:
            self._suggest(screen, kind, body.get("payload"))
            return
        if kind == CLIENT_LOG:
            self._client_log(body.get("payload"))
            return
        event = to_event(body)
        if event is None:
            # ⚠️ **모르는 type 은 조용히 버린다** (계약 §4). 양쪽 다 그렇게 하기로 했다.
            #    조용히란 "안 죽는다"는 뜻이고, 로그까지 안 남기는 것은 아니다.
            #    ⚠️ 그리고 **버리는 까닭 둘을 가려 적는다.** 한 줄로 뭉치면 찾는 자리가 달라진다
            if kind in COMMANDS:
                # 이름은 맞는데 실을 것이 빠졌거나 모양이 틀렸다. 뒤질 자리는 **화면의 payload** 다
                _log.warning("명령의 모양이 틀렸다 (%s): %s %.200r", screen.name, kind, body.get("payload"))
                why = "bad_shape"
            else:
                _log.info("모르는 명령이라 버린다 (%s): %.200r", screen.name, kind)
                why = "unknown"
            self._log.event(Stage.SCREEN_CMD, session=self._session, cmd_id=body.get("cmd_id"),
                            kind=str(kind)[:CLIENT_VALUE_MAX], dropped=why)
            return
        to_control = self._to_control
        if to_control is None:
            # start() 전이다. 계약대로면 날 수 없는 자리라 버리고 적는다 (device_b.py _send 와 같다)
            _log.warning("A 쪽 입구가 아직 없다. 명령을 버린다: %r", event)
            return
        # cmd_id 는 **화면이 붙인 글자를 그대로** 들고 있다가 거부에 되싣는다 (계약 §7).
        # 계약은 명령마다 붙이라고 하지만, 안 붙여 보내도 받는다 - 그때는 거부에도 안 실린다
        self._pending.append((event, screen, body.get("cmd_id")))
        self._log.event(Stage.SCREEN_CMD, session=self._session, cmd_id=body.get("cmd_id"), kind=kind, target=target(event))
        if len(self._pending) > PENDING_MAX:
            lost = self._pending.pop(0)
            if self._lost_gate.fail():
                _log.warning("답을 기다리는 명령이 %d개를 넘어 오래된 것을 버린다: %r", PENDING_MAX, lost[0])
        to_control(event)

    def _suggest(self, screen, kind, payload):
        """suggest.* 명령 하나. A 로 안 보내고 B 에 넘긴다 (머리 "오인식 의심 단어 밑줄").

        여기서는 모양만 본다 - localId 가 글자인가. 그 문장이 아직 보류 중인가 · 고른 후보가
        그 자리의 후보인가는 B 가 본다. 보류 목록이 B 에 있다.
        """
        if not isinstance(payload, dict) or not isinstance(payload.get("localId"), str):
            _log.warning("명령의 모양이 틀렸다 (%s): %s %.200r", screen.name, kind, payload)
            return
        on_suggest = self._on_suggest
        if on_suggest is None:
            _log.warning("밑줄 명령을 받을 곳이 없다. 버린다 (%s): %s", screen.name, kind)
            return
        try:
            on_suggest(kind, payload)
        except Exception:
            # ⚠️ 올려 보내면 이 화면의 WebSocket 처리기가 끝나 화면이 끊긴다. 밑줄 하나 때문에
            #    발언권 화면까지 잃지 않게 여기서 막는다 (device_b.py handle · close 의 경계와 같은 까닭)
            _log.exception("밑줄 명령을 처리하다 예외가 발생했다 (%s): %s", screen.name, kind)

    def _client_log(self, payload):
        """화면 앱이 본 것을 같은 JSON 줄로 적는다. 모양이 틀린 것은 말없이 건너뛴다 - 로그 때문에 화면을 끊지 않는다."""
        if not self._log.enabled or not isinstance(payload, dict) or not isinstance(payload.get("entries"), list):
            return
        entries = payload["entries"]
        dropped = _whole(payload.get("dropped")) or 0
        dropped += max(0, len(entries) - CLIENT_LOG_MAX)
        mono_ns, wall_ms = time.monotonic_ns(), time.time_ns() // 1_000_000
        for entry in entries[:CLIENT_LOG_MAX]:
            ev = entry.get("ev") if isinstance(entry, dict) else None
            stage = CLIENT_STAGES.get(ev) if isinstance(ev, str) else None  # ⚠️ 목록·dict 는 키로 못 쓴다. 터지면 화면이 끊긴다
            if stage is None:
                continue
            t_ms = _whole(entry.get("t_ms"))
            at_ns = None if t_ms is None else mono_ns - (wall_ms - t_ms) * 1_000_000
            fields = {} if t_ms is None else {"client_ms": t_ms}
            cut = []
            for field in CLIENT_FIELDS:
                value = entry.get(field)
                if value is None:
                    continue  # 안 실었다. 발언자가 없을 때의 speaker 도 null 로 온다
                if _client_value(field, value):
                    fields[field] = value
                else:
                    cut.append(field)
            if cut:
                fields["cut"] = ",".join(cut)  # 칸 이름만 남긴다. 값은 안 남긴다
            self._log.event(stage, session=self._session, turn=_whole(entry.get("turn")), at_ns=at_ns, **fields)
        if dropped:
            self._log.event(Stage.CLIENT_WS, session=self._session, what="dropped", n=dropped)

    # ---- 돌려주기 ----

    def _result(self, result):
        """화면 조작 하나의 결과. **보낸 화면에게만** 돌려준다.

        ⚠️ **맞추는 것은 `is` 다.** 화면에서 온 사건(조작 다섯 · 버튼 누름)은 전부 frozen dataclass 라 값이 같으면 해시도
           같아서, 사전 키로 쓰면 화면 둘이 같은 명령을 보냈을 때 두 사건이 한 칸으로 합쳐진다.
           주소(id)도 못 쓴다 - 앞 명령이 풀리면 다음 명령 객체가 **같은 번호**를 받는다
           (2026-11-04 밤에 실제로 봤다). 살아 있는 참조를 목록으로 들고 하나씩 보는 수밖에 없다.
        """
        found = None
        for i, (event, _screen, _cmd_id) in enumerate(self._pending):
            if event is result.command:
                found = self._pending.pop(i)
                break
        self._log.event(Stage.SCREEN_RESULT, session=self._session, cmd_id=found[2] if found is not None else None,
                        accepted=result.accepted, reason=result.reason.value if result.reason is not None else None)
        if result.accepted:
            # 받아들였으면 돌려줄 것이 없다. 바뀐 값은 FloorView 로 따로 온다 (계약 §7).
            # ⚠️ 그래도 **위에서 목록을 비운 뒤에** 돌아간다 - 안 비우면 받아들여진 명령이
            #    목록에 영영 남아 PENDING_MAX 를 밀어낸다
            return
        if found is None:
            # 보낸 화면이 결과 전에 끊겼다. 버린다 - 다른 화면에 보내면 **누른 적 없는 사람에게**
            # 거부가 뜬다. 계약도 "그 화면 앱에만" 으로 정해 두었다
            if self._late_gate.fail():
                _log.info("결과를 돌려줄 화면이 없다 (끊겼다): %r", result.command)
            return
        self._late_gate.clear()
        _event, screen, cmd_id = found
        payload = {"reason": result.reason.value if result.reason is not None else None}
        if cmd_id is not None:
            payload["cmd_id"] = cmd_id  # 안 붙여 보냈으면 **칸째로 뺀다** (머리 "빈 칸")
        device = target(result.command)
        if device is not None:
            payload["deviceNo"] = device
        self._send(screen, message("command.rejected", payload))

    # ---- 보내는 값 만들기 ----

    def _snapshot(self):
        """새로 붙은 화면에 즉시 한 번씩 보내는 것 (계약 §3 "접속 직후").

        ⚠️ A 는 **값이 바뀔 때만** B 를 부른다 (control/device_link.py 가 같은 값을 거른다).
           그래서 화면이 끊겼다 붙는 동안 A 가 아무것도 안 보내는 회차가 보통이다 -
           B 가 마지막으로 받은 것을 들고 있다가 여기서 다시 민다. A 에 "다시 보내 달라"는
           입구를 만들지 않아도 된다 (2026-11-04 에 끊고 다시 붙여 확인했다).

        ⚠️ **지나간 발화(utterance)는 다시 안 민다.** 들고 있지 않다 - 발화는 상태가 아니라
           흐름이고, 지난 것을 보관하는 자리는 세션 로그(다른 스토리)다.
           계약의 "§5 전부 한 번씩"에서 그 "전부"가 이 넷으로 끝인지는 화면 쪽과 맞출 일이다.
        """
        bodies = [self._device_info_message()]
        floor = self._floor_message()
        if floor is not None:
            bodies.append(floor)
        connection = self._connection_message()
        if connection is not None:
            bodies.append(connection)
        if self._session is not None:
            bodies.append(self._session_message("started"))
        return bodies

    def _device_info_message(self):
        payload = {
            "deviceNo": self.device_no,
            "role": self.role,
            "lang": self.lang,
            # 계약상 false 면 설정 화면이다 (frontend/src/types/protocol.ts:17). 지금 화면 앱은 받아 두기만 한다.
            # 판정은 device/configured.py, 저장 뒤 true 로 바꾸는 것은 mark_configured
            "configured": self.configured,
        }
        if self._audio is not None:
            payload["audio"] = self._audio  # 머리 "오디오 장치" (-218). 카드를 안 보면 칸째로 뺀다
        return message("device.info", payload)

    def _session_message(self, state):
        return message("session", {"state": state, "sessionId": self._session})

    def _connection_message(self):
        """진행자 단말과의 연결 (계약 §5-5). ⚠️ ok · lost 둘만 간다 - weak·reconnecting 을
        가르는 숫자(재시도 횟수 · 마지막 수신 후 경과)가 B 에 안 넘어온다.

        moderatorDeviceNo 는 그 진행자 단말 번호다 (S15P31E111-198). 모르면 null 이다 - 칸째로 빼지
        않는다. 「아직 모른다」가 값이라서다. 진행자 단말에서는 제 번호가 간다.
        ⚠️ lost 여도 마지막으로 안 번호를 싣는다 (contract DeviceState.moderator). 「ssafy-01 과 끊김」으로 읽는다.
        진행자가 바뀌면 봉투가 달라지므로 handle 의 「바뀔 때만」 비교가 그대로 다시 보낸다.
        """
        if self._state is None:
            return None
        lost = self._state.status is DeviceStatus.DISCONNECTED
        return message("connection.status", {"status": "lost" if lost else "ok",
                                             "moderatorDeviceNo": self._state.moderator})

    def _floor_message(self):
        """이 단말의 역할에 맞는 발언권 상태 하나. 아직 받은 것이 없으면 None."""
        if self._state is None or self._floor is None:
            return None
        return self._moderator_message() if self.role == MODERATOR else self._participant_message()

    def _participant_message(self):
        """참여자 화면용 (계약 §5-2). 무음 경과와 받아 적힌 글이 **맨 위에** 붙는다."""
        floor = self._floor
        payload = {
            "status": _STATUS[self._state.status],
            # ⚠️ role · lang 은 **칸째로 뺀다.** 참여자 단말은 남의 역할·언어를 아예 안 받는다
            "currentSpeaker": {"deviceNo": floor.speaker} if floor.speaker is not None else None,
        }
        self._add_mine(payload, self._speaking())
        if self._last_end is not None:
            payload["lastEndReason"] = self._last_end
        return message("floor.state.participant", payload)

    def _moderator_message(self):
        """진행자 화면용 (계약 §5-3).

        ⚠️ **무음 경과와 받아 적힌 글이 붙는 자리가 서로 다르다.** 무음은 지금 발언자 칸 안,
           받아 적힌 글은 맨 위다. 둘 다 안쪽에 넣었다가 받아 적힌 글이 **두 군데로 나갔다**
           (2026-11-05 에 두 단말을 띄워 보고 찾았다).
        """
        floor = self._floor
        now = self._now()
        mine = floor.speaker == self.device_no  # 진행자 본인 발언인가
        running = floor.session_id is not None
        speaker = None
        if floor.speaker is not None:
            # ⚠️ lang 은 칸째로 뺀다. silenceSec 은 **본인 발언일 때만** 넣는다 -
            #    무음은 말하는 단말이 제 시계로 재므로 남의 경과는 이 단말이 모른다
            speaker = {"deviceNo": floor.speaker, "role": MODERATOR if mine else PARTICIPANT}
            if mine and self._speaking():
                self._add_silence(speaker)
        payload = {
            "session": "running" if running else "none",
            "currentSpeaker": speaker,
            "turn": floor.turn,
            "queue": self._queue(floor.queue, now),
            # 접속 현황은 **다른 단말**만이다. 이 단말은 늘 붙어 있다 (계약 §5-3 "승인 가능 여부 판단용")
            "devices": [{"deviceNo": d, "connection": "ok"} for d in floor.online]
                       + [{"deviceNo": d, "connection": "lost"} for d in floor.offline],
        }
        if mine and self._speaking():
            self._add_recognized(payload)
        # ⚠️ **세션이 돌고 있을 때만** 붙인다 (계약 §5-3). 세션 시작 사건이 발언권 상태보다
        #    먼저 오므로, 들고 있는 시각만 보면 "session: none 인데 경과는 0초" 가 한 번 나간다
        if running and self._session_at is not None:
            payload["sessionElapsedSec"] = int(now - self._session_at)
        if self._last_end is not None:
            payload["lastEndReason"] = self._last_end
        return message("floor.state.moderator", payload)

    def _speaking(self):
        """이 단말이 지금 말하는 중인가."""
        return self._state is not None and self._state.status is DeviceStatus.SPEAKING

    def _add_mine(self, payload, speaking):
        """참여자 화면에서 발언 중일 때만 붙는 칸 둘."""
        if speaking:
            self._add_silence(payload)
            self._add_recognized(payload)

    def _add_silence(self, payload):
        elapsed = self._silence_elapsed()
        if elapsed is not None:
            payload["silenceSec"] = round(elapsed, 1)

    def _add_recognized(self, payload):
        if self._said:
            # ⚠️ 글자가 흐르지 않는다. 받아 적는 쪽이 부분 결과를 안 줘서 **문장이 통째로** 늘어난다
            payload["recognizedText"] = " ".join(self._said)

    def _queue(self, queue, now):
        """대기열. 기다린 시간은 **B 가 제 시계로** 잰다 - A 가 넘기는 묶음에 시각이 없다."""
        # ⚠️ 처음 본 때를 그대로 물려받는다. 다시 만들면 대기열이 바뀔 때마다 0 으로 돌아간다
        self._queued = {device: self._queued.get(device, now) for device in queue}
        return [{"deviceNo": device, "waitingSec": int(now - at)} for device, at in self._queued.items()]

    def _utterance(self, sender, role, lang, text, *, translate, extra=None):
        """원문 한 줄을 화면에 올린다. 매긴 seq 를 돌려준다.

        translate 는 **번역문이 뒤따라 오는가**다 (Play.translate 그대로). 번역문 자체는 여기
        안 싣는다 - 기다리면 원문이 0.77초 늦는다 (머리 "발화 한 줄은 메시지 둘 이상으로 간다").
        extra 는 더 실을 칸이다. 지금은 밑줄 칸(suspects · localId · holdSec)뿐이다 (_spoken).
        """
        self._seq += 1
        payload = {"seq": self._seq, "fromDeviceNo": sender, "srcLang": lang, "original": text,
                   "willTranslate": translate}
        if role is not None:
            payload["fromRole"] = role
        if extra:
            payload.update(extra)
        self._send_all(message("utterance", payload))
        return self._seq

    def _peer_role(self):
        """남이 보낸 발화의 역할. 가릴 수 없으면 None - 칸째로 뺀다.

        진행자 단말에서는 가려진다. 진행자는 한 세션에 한 명이고 자기 발화는 재생 쪽으로
        오지 않으므로, 남이 보낸 것은 참여자 것이다.
        ⚠️ 진행자 역할로 두 대가 붙은 회차에서는 이 말이 깨진다. 그 회차는 FloorView.warnings
           의 two_moderators 가 가리키는 **설정 오류**다 (그 경고를 내릴 칸은 계약에 아직 없다).
        참여자 단말에서는 못 가린다 - 보낸 쪽이 진행자인지 다른 참여자인지 알 길이 없다.
        """
        return PARTICIPANT if self.role == MODERATOR else None

    # ---- 1초 주기 전송 ----

    def _tick_if_speaking(self):
        """계약 §5 "보내는 시점": 발언 중일 때만 1초마다 다시 보낸다. 그 밖에는 주기 전송이 없다.

        ⚠️ 여기서 "발언 중"은 **이 단말이** 말하는 중이라는 뜻이다. 1초마다 달라지는 값이
           무음 경과와 받아 적힌 글 둘인데, 둘 다 말하는 단말에만 있다.
        """
        if self._state is not None and self._state.status is DeviceStatus.SPEAKING:
            self._start_tick()
        else:
            self._stop_tick()

    def _start_tick(self):
        if self._tick is not None or self._loop is None:
            return
        self._tick = self._loop.create_task(self._tick_run(), name="screen-ws-tick")

    def _stop_tick(self):
        tick, self._tick = self._tick, None
        if tick is not None:
            tick.cancel()

    async def _tick_run(self):
        """발언 중에 1초마다 지금 상태를 다시 민다.

        ⚠️ **취소 말고 다른 예외로는 안 끝난다.** 한 번 터지고 끝나면 이 작업이 죽은 채로
           _tick 에 남아, _start_tick 이 「이미 돌고 있다」고 보고 다시 안 띄운다 - 그 발언
           내내 무음 경과와 받아 적힌 글이 **조용히 멈춘다.** 터진 것은 적고 다음 바퀴를 돈다.
        """
        while True:
            try:
                await asyncio.sleep(TICK_S)
                self._push_floor()
            except asyncio.CancelledError:
                return  # close() 나 발언이 끝난 자리다. 올려 보낼 것이 없다
            except Exception:
                if self._tick_gate.fail():
                    _log.exception("주기 전송에서 예외가 발생했다. 다음 바퀴를 돈다")

    # ---- 내보내기 ----

    def _push_floor(self):
        body = self._floor_message()
        if body is not None:
            self._send_all(body)

    def _send_all(self, body):
        """붙은 화면 **모두에게**. 미는 값은 전부가 받는다 (계약 §5-4 · 5-6)."""
        if body is None:
            return
        for screen in list(self._screens):
            self._send(screen, body)

    def _send(self, screen, body):
        if screen.put(body):
            self._too_slow(screen)

    def _too_slow(self, screen):
        """이 화면이 통을 채웠다. **끊는다** (위 OUT_MAX 주석)."""
        if screen.closing:
            return  # 이미 걸어 뒀다
        if self._slow_gate.fail():
            _log.warning("화면이 못 따라와 끊는다 (%s, 밀린 %d개, 버린 %d개)",
                         screen.name, screen.out.qsize(), screen.dropped)
        loop = self._loop
        if loop is None or loop.is_closed():
            # 이미 close() 를 지났다 - 닫을 루프가 없다. **깃발은 세워 둔다**: 안 세우면
            # 미는 값이 올 때마다 여기로 다시 들어와 같은 줄을 또 적는다
            screen.closing = True
            return
        self._close_later(loop, screen)

    async def _write(self, screen):
        """화면 하나에 **순서대로** 쓴다. 이 화면 전용 작업이다 (_Screen 독스트링)."""
        try:
            while True:
                body = await screen.out.get()
                await screen.ws.send_json(body)
        except asyncio.CancelledError:
            pass  # 끊겼거나 close() 다
        except Exception:
            # 한 화면이 터져도 나머지는 그대로 둔다. 처리기가 곧 _forget 으로 치운다
            _log.info("화면에 쓰다 끊겼다 (%s)", screen.name, exc_info=True)
