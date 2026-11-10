# node.py: 단말 하나 = 프로세스 하나. 보내기·받기·거르기를 asyncio 루프 하나에서 한다 (S15P31E111-45)
# 발언권(-104): 진행자는 floor/cmd 를 판정해 floor/state 를 보내고, 참여자는 floor/state 를 따른다
#
# 돌려 보기 (backend/ 에서 모듈로 실행한다. sub.py 와 같은 방식)
#   창 1: cd backend && ~/e111/venv-backend/bin/python -m control.node --name ssafy-01 --role moderator
#   창 2: cd backend && ~/e111/venv-backend/bin/python -m control.node --name ssafy-02
#   창 1 /start → 창 2 /btn → 창 1 /grant ssafy-02 → 창 2 에 친 줄이 창 1 에 [ssafy-02] … 로 한 번 찍힌다
#   끝내기: Ctrl+C 또는 SIGTERM. Ctrl+D(입력 끝)는 보내기만 끝내고 받기는 계속한다
#   받기 전용: `... < /dev/null` 이나 서비스로 띄워도 입력이 바로 끝날 뿐 받기는 계속한다
#   --name·--role·--lang 이 없으면 단말 설정 파일(settings.py)에서 읽는다
#   --host·--port 가 없으면 공통 설정(/etc/e111/common.json, --common)에서 읽는다. Keep Alive 등 끊김 값도 거기서 (-139)
#
# 입력은 가짜 B(fake_b.py)가 받는다: / 로 시작하면 명령, 아니면 발화(마이크가 열렸을 때만 Spoken, F-04-R4)
#   참여자 /btn · 진행자 /btn /start /end /grant <단말> /revoke <단말>. 진행자 조작은 MQTT 를 거치지 않는다(D-06)
#   화면 앱 흉내는 /screen start · end · grant <단말> · revoke <단말> · toggle. 가짜 B 가 화면 조작 사건으로
#   넘긴다(진짜 화면 앱과 같은 길, on_screen). 조작마다 결과(CommandResult)를 B 에 하나 돌려준다 (-137)
#   진행자 단말이 브로커와 끊긴 동안에는 버튼·화면 조작을 받지 않는다 (D-91)
#   진짜 B 는 버튼을 ButtonPress 사건으로 넘긴다(on_button). 판정 표는 contract ButtonPress 주석에 있다 (-167)
#
# 표준 출력에는 재생할 발화([보낸 단말] 원문)만 찍는다(가짜 B 의 Play). 접속·발언권·보냄·버림은 표준 오류로 간다.
# 그래서 `... 2>/dev/null` 로 돌리면 "찍힌 발화"만 남아 횟수를 셀 수 있다.
# --log 를 주면 계측 로그 JSON 줄({ 로 시작)도 표준 출력에 섞인다 (-55, control/mqtt_log.py)
# --log-text 를 주면 원문을 줄에 남긴다. 없으면 계측 줄과 진짜 B 판의 사람용 줄에는 글자 수만 남는다 (-183, contract/eventlog.py)
#
# 상태를 만지는 것은 루프 스레드 하나뿐이다 (mqtt-protocol §8, python-backend.md §3)
#
#   paho 네트워크 스레드   on_connect·on_message …  ─┐
#   B 의 스레드            Spoken·SilenceReached     ─┼─ loop.call_soon_threadsafe(inbox.put_nowait, 사건)
#   gpiozero 스레드        버튼 누름 (main.py --gpio)─┤
#                                                    │
#   루프 스레드 (메인)     await inbox.get() ← ──────┘   발언권 판정·거르기(judge)·Deduper·발화 번호·B 에 알리기·보내기
#
#   다른 스레드는 사건을 큐에 넣기만 한다. 그래서 락이 없다. A·B 경계는 device_link.py.
#
# 발언 중에 끊겼다 돌아온 참여자는 발언권을 내놓는다 (D-89 ②, LocalFloor.link_up). 다시 켜면 발화 번호가 1부터라서다

import argparse
import asyncio
import json
import signal
import sys
from pathlib import Path

import paho.mqtt.client as mqtt
from paho.mqtt.subscribeoptions import SubscribeOptions

from contract.eventlog import EventLog
from contract.events import (
    ButtonIntent,
    ButtonPress,
    CommandResult,
    DeviceFault,
    DeviceStatus,
    LangChanged,
    Play,
    RejectReason,
    ScreenGrant,
    ScreenRevoke,
    ScreenSessionEnd,
    ScreenSessionStart,
    ScreenToggle,
    SilenceReached,
    Spoken,
)
from control import mqtt_log
from control.device_info import INFO_ALL, Roster, announce_info, new_run_id
from control.device_link import DeviceLink
from control.fake_b import FakeB
from control.floor import (
    Disconnect,
    Grant,
    ModeratorButton,
    Reason,
    Reconnect,
    Release,
    Revoke,
    SessionEnd,
    refusal,
)
from control.floor_link import (
    CMD_ALL,
    CMD_FMT,
    FLOOR_STATE,
    MODERATOR,
    PARTICIPANT,
    RELEASE,
    LocalFloor,
    Moderator,
    cmd_message,
    parse_cmd,
    parse_state,
)
from control.presence import OFFLINE, PRESENCE_ALL, announce_online, hang_up, parse_presence, prepare, say_offline
from control.pub import TOPIC_FMT, make_utterance
from control.receive_filter import LANGS, MAX_TEXT, Deduper, Turns, Verdict, judge
from control.settings import COMMON_PATH, RECONNECT_MAX, RECONNECT_MIN, VOICES, apply_config, config_path
from control.sub import TOPIC

# 표준 오류에 찍는 사람용 이름. 화면·LED 는 DeviceStatus 를 그대로 받는다
STATUS_KO = {
    DeviceStatus.SESSION_WAIT: "세션 대기",
    DeviceStatus.IDLE: "대기",
    DeviceStatus.REQUESTING: "요청 중",
    DeviceStatus.SPEAKING: "발언 중",
    DeviceStatus.DISCONNECTED: "연결 끊김",
}

# 루프 큐에 들어가는 사건 (종류, 값)
RECEIVED = "received"  # paho: 발화가 왔다. 값 = payload(bytes)
STATE = "state"  # paho: floor_state. 값 = payload(bytes)
CMD = "cmd"  # paho: 발언권 명령 (진행자만). 값 = (토픽, payload)
PRESENCE = "presence"  # paho: presence. 값 = (토픽, payload)
INFO = "info"  # paho: device_info (진행자만). 값 = (토픽, payload)
RECHECK = "recheck"  # 루프 타이머: 단말 번호 겹침 경고를 다시 본다 (진행자만). 값 = None
TYPED = "typed"  # 가짜 B: / 로 시작하는 명령 한 줄. 값 = 원문(str)
INPUT_END = "input_end"  # 가짜 B: 입력이 끝났다(Ctrl+D). 값 = None. 받기는 계속한다
FROM_B = "from_b"  # B: contract.events 의 B → A 사건. 값 = 사건
LINK = "link"  # paho: 구독 결과·접속 실패. 값 = 표준 오류에 찍을 한 줄
LINK_UP = "link_up"  # paho: 접속했다. 값 = reason code 글자
LINK_DOWN = "link_down"  # paho: 끊겼다. 값 = reason code 글자
STOP = "stop"  # 신호: Ctrl+C·SIGTERM. 값 = None. consume 이 돌아온다

SCREEN = (ScreenGrant, ScreenRevoke, ScreenSessionStart, ScreenSessionEnd, ScreenToggle)  # contract 화면 조작 절

# 화면 버튼의 뜻을 받는 상태. 받은 뒤 무엇을 보낼지는 LocalFloor.button 이 상태로 정한다
INTENT_STATUS = {
    ButtonIntent.REQUEST: (DeviceStatus.IDLE,),
    ButtonIntent.CANCEL: (DeviceStatus.REQUESTING, DeviceStatus.SPEAKING),  # 발언 중이면 반납이다 (ADR-0004)
    ButtonIntent.RELEASE: (DeviceStatus.SPEAKING,),
}


def parse_args(argv=None, parents=()):
    parser = argparse.ArgumentParser(parents=parents)  # parents: main.py 의 --gpio
    parser.add_argument("--name")  # 내 단말 번호 = Client ID = sender
    parser.add_argument("--role", choices=(MODERATOR, PARTICIPANT))
    parser.add_argument("--host")  # 없으면 공통 설정 mqtt.host, 거기도 없으면 localhost
    parser.add_argument("--port", type=int)  # 노트북에서 브로커를 하나 더 띄워 시험할 때만
    parser.add_argument("--lang", choices=LANGS)
    parser.add_argument("--config", type=Path, default=config_path())
    parser.add_argument("--common", type=Path, default=COMMON_PATH)  # 공통 설정. 브로커 주소·끊김 값 (-139)
    parser.add_argument("--log", action="store_true")  # 계측 로그를 표준 출력에 쓴다 (N-02, F-04-AC2)
    parser.add_argument("--log-text", action="store_true")  # 원문도 남긴다. 기본은 글자 수만 (-183)
    return apply_config(parser.parse_args(argv), err)


class Node:
    """루프 스레드에서만 만지는 단말 상태. 다른 스레드는 이것을 모른다."""

    def __init__(self, name, role=PARTICIPANT, lang="ko", epoch=None, log=None, show_text=True):
        self.name = name
        self.log = log or EventLog(name)
        self.show_text = show_text  # 사람용 "보냄" 줄에 원문을 쓰나. 진짜 B 판은 --log-text 가 있을 때만 (make_node)
        self.role = role
        self.lang = lang
        self.view = LocalFloor(name)  # 진행자 단말도 자기가 보낸 상태를 여기에 넣는다
        self.moderator = Moderator(name, epoch) if role == MODERATOR else None  # ADR-0004
        self.index = 0  # 마지막으로 보낸 발화 번호
        self.index_turn = None
        self.deduper = Deduper()
        self.turns = Turns(self.view)  # 수신 판정 #4·#5
        self.roster = Roster(name, err) if role == MODERATOR else None
        self.peers = {}  # 다른 단말 → 마지막 presence. 바뀔 때만 link_down·link_up 을 쓴다
        self.link_down = True  # 브로커와 끊긴 동안 True. 켜진 뒤 첫 LINK_UP 전과 LINK_DOWN 부터 LINK_UP 까지 (-168)

    @property
    def session_id(self):
        return self.view.session_id

    def take_state(self, data):
        """floor_state 하나를 받는다. 받아들였으면 True."""
        if not self.view.apply(data):
            return False
        self.deduper.start_session(self.view.session_id)
        self.turns.update()
        return True

    def receive(self, payload):
        """받은 바이트 하나를 거른다. (B 에 보낼 Play, 표준 오류 줄)을 돌려준다. 없는 쪽은 None."""
        try:
            data = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            mqtt_log.received(self.log, None, mqtt_log.NOT_JSON)
            return None, "버림: JSON 아님"

        got = judge(
            data,
            my_device=self.name,
            session_id=self.session_id,
            deduper=self.deduper,
            my_lang=self.lang,
            turns=self.turns,
        )
        mqtt_log.received(self.log, data, got)
        if got.verdict == Verdict.PLAY:
            play = Play(data["sender"], data["turn"], data["index"], data["lang"], data["text"], got.translate,
                        _voice_of(data))
            return play, got.detail or None
        if got.verdict == Verdict.SELF:
            return None, None  # 자기 발화는 재생하지 않는다 (T-NET-02)
        return None, f"버림: {got.reason.value} {got.detail}".rstrip()

    def next_utterance(self, text, turn=None, lang=None, voice=None):
        """내가 보낼 발화 하나. 세션 번호는 floor_state 값(D-07), 발언 번호는 B 가 실어 온 값, 발화 번호는 발언마다 1부터.

        voice 는 B 가 Spoken 에 실어 온 이 단말의 목소리 설정이다. 그대로 싣는다 (pub.make_utterance)."""
        turn = self.view.turn if turn is None else turn
        if (self.session_id, turn) != self.index_turn:  # 새 세션의 발언 1 도 1부터 센다
            self.index_turn = (self.session_id, turn)
            self.index = 0
        self.index += 1
        return make_utterance(self.name, self.session_id, turn, self.index, lang or self.lang, text, voice)


def _voice_of(data):
    """utterance 의 voice 칸. 아는 값(control/settings.py VOICES)만 받는다. 없거나 모르는 값이면 None - 듣는 단말 설정으로 낸다."""
    voice = data.get("voice")
    return voice if voice in VOICES else None


def subscriptions(role):
    """역할별 구독 목록 (mqtt-protocol §3)."""
    subs = [
        # noLocal: 내가 보낸 것을 브로커가 나에게 돌려보내지 않는다(MQTT 5). 그래도 sender 검사는 judge 가 한다(F-05-R1)
        (TOPIC, SubscribeOptions(qos=1, noLocal=True)),
        (PRESENCE_ALL, SubscribeOptions(qos=1)),
    ]
    # 진행자는 floor/state 를 구독하지 않는다. 보낼 때 자기 LocalFloor 에 넣는다
    subs.append((CMD_ALL, SubscribeOptions(qos=1)) if role == MODERATOR else (FLOOR_STATE, SubscribeOptions(qos=1)))
    if role == MODERATOR:
        subs.append((INFO_ALL, SubscribeOptions(qos=1)))
    return subs


def make_client(name, put, role=PARTICIPANT, lang="ko", reconnect=(RECONNECT_MIN, RECONNECT_MAX)):
    """paho 클라이언트를 만든다. 콜백은 paho 네트워크 스레드에서 돌고, put 으로 사건을 넘기기만 한다.

    put: 다른 스레드에서 불러도 되는 함수. 사건 (종류, 값) 하나를 받는다.
    reconnect: 재접속 간격 (처음 초, 최대 초). 1초부터 두 배씩 (F-12-R9)
    """
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=name, protocol=mqtt.MQTTv5)
    client.reconnect_delay_set(*reconnect)
    subs = subscriptions(role)
    run_id = new_run_id()  # 재접속해도 같아야 단말 번호 겹침을 가른다

    def on_connect_fail(client, userdata):
        put((LINK, f"TCP 연결 실패: {client.host}:{client.port} (다시 시도함)"))

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            put((LINK, f"접속 실패: {reason_code} (다시 시도함)"))
            return
        # 구독은 여기서 한다. 재접속할 때마다 다시 구독되게 (mqtt-protocol §8)
        client.subscribe(subs)
        announce_info(client, name, role, lang, run_id)
        announce_online(client, name)
        put((LINK_UP, str(reason_code)))

    def on_subscribe(client, userdata, mid, reason_code_list, properties):
        failed = [f"{t} {rc}" for (t, _), rc in zip(subs, reason_code_list) if rc.is_failure]
        if failed:
            put((LINK, f"구독 거절: {', '.join(failed)}"))
        else:
            put((LINK, f"구독: {', '.join(t for t, _ in subs)} (QoS 1, {TOPIC} 은 No Local)"))

    def on_disconnect(client, userdata, flags, reason_code, properties):
        put((LINK_DOWN, str(reason_code)))

    def on_message(client, userdata, msg):
        # 여기서 거르거나 찍지 않는다. 토픽으로 종류만 나눠 루프로 넘긴다
        if msg.topic == FLOOR_STATE:
            put((STATE, msg.payload))
        elif mqtt.topic_matches_sub(CMD_ALL, msg.topic):
            put((CMD, (msg.topic, msg.payload)))
        elif mqtt.topic_matches_sub(PRESENCE_ALL, msg.topic):
            put((PRESENCE, (msg.topic, msg.payload)))
        elif mqtt.topic_matches_sub(INFO_ALL, msg.topic):
            put((INFO, (msg.topic, msg.payload)))
        else:
            put((RECEIVED, msg.payload))

    client.on_connect_fail = on_connect_fail
    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    return client


def err(line):
    print(line, file=sys.stderr, flush=True)


def state_line(view):
    """발언권 상태 한 줄. 예: 발언권: grant ssafy-02 · 발언자 ssafy-02 · 발언 1 · 대기열 - · 세션 s-…-1 (#3)"""
    change = view.change or {}
    what = " ".join(str(v) for v in (change.get("kind"), change.get("device"), change.get("reason")) if v)
    return (
        f"발언권: {what} · 발언자 {view.speaker or '-'} · 발언 {view.turn} · "
        f"대기열 {','.join(view.queue) or '-'} · 세션 {view.session_id or '-'} (#{view.seq})"
    )


def publish_state(node, client, msg):
    """진행자: floor_state 를 retained·QoS 1 로 보내고 내 LocalFloor 에도 넣는다."""
    client.publish(FLOOR_STATE, json.dumps(msg, ensure_ascii=False), qos=1, retain=True)
    mqtt_log.floor_published(node.log, msg)
    node.take_state(msg)
    err(state_line(node.view))


def send_utterance(node, client, msg, local_id=None):
    if len(msg["text"]) > MAX_TEXT:
        # 받는 쪽이 schema 로 버릴 것을 보내지 않는다 (mqtt-protocol §4.6). 발화 번호는 이미 썼다. 그 번호는 빈다
        mqtt_log.unsent(node.log, msg, mqtt_log.TOO_LONG, local_id)
        err(f"못 보냄 #{msg['index']}: text {len(msg['text'])}자, 한도 {MAX_TEXT}자")
        return
    payload = json.dumps(msg, ensure_ascii=False)
    # QoS 1, retained 아님 (mqtt-protocol §2). paho 는 다른 스레드에서 publish 를 불러도 된다
    info = client.publish(TOPIC_FMT.format(node.name), payload, qos=1)
    mqtt_log.published(node.log, msg, info.rc, local_id)  # local_id: B 의 asr_done 줄과 잇는 값
    if info.rc == mqtt.MQTT_ERR_SUCCESS:
        err(f"보냄 #{msg['index']}: {msg['text'] if node.show_text else str(len(msg['text'])) + '자'}")
    elif info.rc == mqtt.MQTT_ERR_NO_CONN:
        # paho 가 메시지를 들고 있다가 다시 접속하면 보낸다 (client.py publish, QoS 1 이상)
        err(f"연결 없음 #{msg['index']}: 다시 접속하면 보낸다")
    else:
        err(f"못 보냄 #{msg['index']}: {mqtt.error_string(info.rc)}")


def send_button(node, client):
    """참여자 버튼 한 번을 발언권 명령으로 보낸다. 뜻은 LocalFloor.button 이 상태로 정한다."""
    cmd = node.view.button()
    if cmd is None:
        err(f"버튼 무시 (나: {STATUS_KO[node.view.status]})")
        return
    type_, turn, reason = cmd
    msg = cmd_message(node.name, type_, turn, reason)
    # QoS 1, retained 아님 (§2)
    client.publish(CMD_FMT.format(node.name), json.dumps(msg, ensure_ascii=False), qos=1)
    err(f"보냄: {type_}")


def run_command(node, client, line):
    """/ 로 시작하는 입력 한 줄. 진행자는 판정 사건으로, 참여자는 발언권 명령으로 바꾼다."""
    word, _, arg = line[1:].partition(" ")
    arg = arg.strip()
    mod = node.moderator

    if mod is None:
        if word != "btn":
            err(f"모르는 명령: {line} (참여자는 /btn)")
            return
        send_button(node, client)
        return

    if word == "btn":
        event = ModeratorButton()
    elif word == "start":
        event = mod.session_start()
    elif word == "end":
        event = SessionEnd()
    elif word == "grant" and arg:
        event = Grant(arg)
    elif word == "revoke" and arg:
        event = Revoke(arg)
    else:
        err(f"모르는 명령: {line} (진행자는 /btn /start /end /grant <단말> /revoke <단말>)")
        return
    moderate(node, client, event, line)


def moderate(node, client, event, what):
    """진행자 조작(D-06) 하나를 판정해 알린다. 거부 사유, 받아들였으면 None. 표준 입력과 화면 조작이 같이 쓴다."""
    mod = node.moderator
    if node.link_down:
        reason = RejectReason.DISCONNECTED  # D-91. 보내도 참여자에게 닿지 않는다. 다시 붙으면 snapshot 으로 알린다
    else:
        reason = refusal(mod.floor, event)
    msg = None if reason else mod.handle(event)
    if msg is None:
        err(f"그대로: {what} ({reason.value})" if reason else f"그대로: {what}")
    else:
        publish_state(node, client, msg)
    return reason


def on_screen(node, client, link, event):
    """B 가 넘긴 화면 조작 하나 (IF-C02). 진행자 단말만 판정한다. 조작마다 결과를 하나 B 에 돌려준다 (IF-C12)."""
    mod = node.moderator
    if mod is None:
        err(f"버림: 참여자 단말의 화면 조작 {event!r}")  # B 는 거르지 않고 넘긴다 (contract 화면 조작 절)
        reason = RejectReason.NOT_MODERATOR
    else:
        match event:
            case ScreenGrant(device):
                floor_event = Grant(device)
            case ScreenRevoke(device):
                floor_event = Revoke(device)  # 대상이 지금 발언자가 아니면 거부한다 (두 번 누름)
            case ScreenSessionStart():
                floor_event = mod.session_start()  # 세션 ID 는 A 가 만든다 (분담안 A-10)
            case ScreenSessionEnd():
                floor_event = SessionEnd()
            case ScreenToggle():
                floor_event = event  # floor.step 이 그대로 받는다. 화면이 본 turn 이 지금과 다르면 거부한다
        reason = moderate(node, client, floor_event, repr(event))
    link.send(CommandResult(event, reason is None, reason))


def press_refusal(node, press):
    """참여자 단말이 이 누름을 받지 않는 사유. 받으면 None. 진행자 조작의 floor.refusal 과 같은 자리다."""
    view = node.view
    status = view.status
    if node.link_down or status == DeviceStatus.DISCONNECTED:
        return RejectReason.DISCONNECTED
    if status == DeviceStatus.SESSION_WAIT:
        return RejectReason.NO_SESSION
    if press.intent is None:
        return None  # 물리 버튼. 뜻은 상태로 정한다
    if status not in INTENT_STATUS[press.intent]:
        return RejectReason.WRONG_STATE  # 화면이 본 상태와 다르다. 다른 뜻으로 뒤집지 않는다
    if press.intent == ButtonIntent.RELEASE and press.turn not in (None, view.turn):
        return RejectReason.STALE_TURN
    return None


def on_button(node, client, link, press):
    """B 가 넘긴 버튼 누름 하나 (contract ButtonPress). 화면 버튼에만 결과를 하나 돌려준다 (IF-C12)."""
    if node.moderator and press.intent is None:
        reason = moderate(node, client, ModeratorButton(), repr(press))
    else:
        # 진행자 화면은 이 사건을 쓰지 않는다. 진행자 발언은 ScreenToggle 이다
        reason = RejectReason.WRONG_STATE if node.moderator else press_refusal(node, press)
        if reason:
            err(f"그대로: {press!r} ({reason.value})")
        else:
            send_button(node, client)
    if press.intent is not None:
        link.send(CommandResult(press, reason is None, reason))


def release_floor(node, client, turn, reason):
    """이 단말이 스스로 반납한다 (무음 · 장치 실패). 진행자 단말은 바로 판정하고 참여자 단말은 명령을 보낸다."""
    if node.moderator:
        msg = node.moderator.handle(Release(node.name, turn, reason))  # D-03
        if msg is not None:
            publish_state(node, client, msg)
    else:
        msg = cmd_message(node.name, RELEASE, turn, reason.value)
        client.publish(CMD_FMT.format(node.name), json.dumps(msg, ensure_ascii=False), qos=1)
        err(f"보냄: floor_release {reason.value}")


def on_cmd(node, client, topic, payload):
    """진행자: 참여자가 보낸 발언권 명령 하나를 판정한다."""
    mod = node.moderator
    if mod is None:
        return
    got, problem = parse_cmd(topic, payload)
    if problem:
        err(f"버림: 명령 {problem}")
        return
    event, msg_id = got
    if mod.is_duplicate(msg_id):
        err(f"버림: 같은 명령 다시 옴 {type(event).__name__} {event.device}")  # QoS 1 재전송
        return
    msg = mod.handle(event)
    if msg is not None:
        publish_state(node, client, msg)


def on_presence(node, client, topic, payload):
    got, problem = parse_presence(topic, payload)
    if problem:
        err(f"버림: presence {problem}")
        return
    device, status = got
    if device == node.name:
        return  # 다시 켜면 브로커에 남은 자기 offline 을 받는다
    err(f"presence: {device} {status}")
    before = node.peers.get(device)
    node.peers[device] = status
    if before not in (None, status):  # 처음 본 것과 재접속 때 다시 온 retained 는 바뀐 것이 아니다
        mqtt_log.presence(node.log, device, status, node.view.moderator)
    node.view.presence(device, status)
    if node.moderator:
        wait = node.roster.presence(device, status)
        event = Disconnect(device) if status == OFFLINE else Reconnect(device)  # #9·#10 / #14
        msg = node.moderator.handle(event)
        if msg is not None:
            publish_state(node, client, msg)
        return wait


def on_device(node, client, link, event):
    """B 가 넘긴 사건 하나. 보낼지는 link 가 가리고 여기서는 보내기만 한다."""
    if isinstance(event, Spoken):
        msg = link.utterance(event)
        if msg is None:
            err(f"못 보냄: 발언권 없음 (나: {STATUS_KO[link.status()]})")
        else:
            send_utterance(node, client, msg, event.local_id)
    elif isinstance(event, SilenceReached):
        turn = link.timeout(event)
        if turn is None:
            err(f"버림: 늦은 무음 신호 (발언 {event.turn})")
        else:
            release_floor(node, client, turn, Reason.TIMEOUT)
    elif isinstance(event, DeviceFault):
        turn = link.fault(event)
        if turn is None:
            err(f"장치 실패: {event.kind.value} (발언 {event.turn}). 지금 발언이 아니라 반납하지 않는다")
        else:
            err(f"장치 실패: {event.kind.value} (발언 {turn})")
            release_floor(node, client, turn, Reason.DEVICE_FAULT)
    elif isinstance(event, ButtonPress):
        on_button(node, client, link, event)
    elif isinstance(event, SCREEN):
        on_screen(node, client, link, event)
    elif isinstance(event, LangChanged):
        on_lang(node, event)
    else:
        err(f"아직 안 받는 사건: {type(event).__name__}")


def on_lang(node, event):
    """화면에서 고른 언어 (S15P31E111-203, contract LangChanged). 다음에 받는 발화부터 이 언어로 번역을 판정한다.

    보내는 발화의 언어는 여기서 안 바꾼다. B 가 받아 적은 언어를 Spoken.lang 에 실어 오고 그대로 보낸다 (next_utterance).
    ⚠️ 브로커에 알린 device/info(retained)의 lang 은 그대로다. 접속 때 한 번 보내고(make_client), 그 값을
       판정에 쓰는 곳이 없다 (device_info.py Roster 는 역할 · run_id 만 본다). 다시 띄우면 새 값으로 간다.
    """
    if event.lang not in LANGS:
        err(f"버림: 모르는 언어 {event.lang!r}")  # 만드는 쪽(B 의 PUT)이 거른다. 여기 오면 B 쪽 잘못이다
        return
    if event.lang != node.lang:
        err(f"언어: {node.lang} → {event.lang} (다음에 받는 발화부터)")
        node.lang = event.lang


def on_state(node, client, payload):
    data, problem = parse_state(payload)
    if problem:
        err(f"버림: floor_state {problem}")
        return
    if not node.take_state(data):
        return
    mqtt_log.floor_received(node.log, data)
    err(state_line(node.view))
    cmd = node.view.give_back()
    if cmd:
        type_, turn, reason = cmd
        msg = cmd_message(node.name, type_, turn, reason)
        client.publish(CMD_FMT.format(node.name), json.dumps(msg, ensure_ascii=False), qos=1)
        err(f"보냄: {type_} {reason}")


def recheck_later(inbox, wait):
    """Roster 가 돌려준 초 뒤에 RECHECK 를 넣는다. 버리면 겹침 경고가 안 풀린다."""
    if wait is not None:
        asyncio.get_running_loop().call_later(wait, inbox.put_nowait, (RECHECK, None))


async def consume(inbox, node, client, link):
    """루프 스레드의 일. 큐에서 사건을 하나씩 꺼내 처리한다. STOP 이 오면 돌아온다."""
    while True:
        kind, value = await inbox.get()
        before = node.view.status

        if kind == RECEIVED:
            out, warn = node.receive(value)
            if out:
                link.send(out)
            if warn:
                err(warn)

        elif kind == TYPED:
            run_command(node, client, value)

        elif kind == FROM_B:
            on_device(node, client, link, value)

        elif kind == STATE:
            on_state(node, client, value)

        elif kind == CMD:
            on_cmd(node, client, *value)

        elif kind == PRESENCE:
            recheck_later(inbox, on_presence(node, client, *value))
            link.presence(*value)

        elif kind in (INFO, RECHECK) and node.roster:
            recheck_later(inbox, node.roster.take(*value) if kind == INFO else node.roster.recheck())

        elif kind == LINK:
            err(value)

        elif kind == LINK_UP:
            err(f"접속: {value}")
            mqtt_log.broker(node.log, True, value)
            node.link_down = False
            if node.moderator:
                # 앱 시작이면 새 epoch 로 지난 retained 를 덮어쓴다 (§4.4)
                publish_state(node, client, node.moderator.snapshot())
            else:
                node.view.link_up()

        elif kind == LINK_DOWN:
            err(f"끊김: {value}")
            mqtt_log.broker(node.log, False, value)
            node.link_down = True
            node.view.link_lost()  # 마이크를 바로 닫는다 (§5)

        elif kind == INPUT_END:
            err("입력 끝, 받기는 계속 (Ctrl+C 로 끝)")

        elif kind == STOP:
            return

        link.sync()  # "나: 발언 중" 을 찍기 전에 마이크를 연다. 그 줄을 보고 친 발화가 닫힌 마이크에 가지 않게
        if node.view.status != before:
            err(f"나: {STATUS_KO[node.view.status]}")


def make_node(args, device, log=None):
    """이 회차의 Node. log: A 와 B 가 같은 EventLog 하나에 쓴다. 진짜 B 를 붙이는 main.py 가 만들어 양쪽에 준다."""
    log = log or EventLog(args.name, sys.stdout if args.log else None, keep_text=args.log_text)
    # 가짜 B 판의 원문은 사람이 키보드로 친 시험 문장이다. 진짜 B 판의 원문은 회의 내용이다
    return Node(args.name, args.role, args.lang, log=log, show_text=device is None or args.log_text)


async def run(args, stdin=sys.stdin, device=None, buttons=None, log=None):
    loop = asyncio.get_running_loop()
    inbox = asyncio.Queue()

    def put(event):
        # 어느 스레드에서 불러도 된다. 큐에 넣는 일 자체는 루프 스레드가 한다
        loop.call_soon_threadsafe(inbox.put_nowait, event)

    # Ctrl+C·SIGTERM 도 사건 하나로 받는다. 신호 처리기는 루프 스레드에서 돈다
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, inbox.put_nowait, (STOP, None))

    node = make_node(args, device, log)
    client = make_client(args.name, put, args.role, args.lang, (args.reconnect_min, args.reconnect_max))
    props = prepare(client, args.name, args.will_delay, args.session_expiry)  # Will 과 Session Expiry. connect() 전에

    # 실패해도 끝내지 않는다. 주소가 틀려도 loop_start 스레드가 계속 다시 시도한다 (F-12-R9)
    # ⚠️ connect_async 로 첫 시도까지 맡기면 paho 2.1.0 에서 첫 간격이 1초가 아니라 3초다
    try:
        client.connect(args.host, args.port, keepalive=args.keepalive, properties=props)
    except OSError:
        client.on_connect_fail(client, None)

    client.loop_start()  # paho 네트워크 스레드. 끊기면 이 스레드가 다시 접속한다
    if device is None:
        device = FakeB(args.lang, stdin, lambda line: put((TYPED, line) if line else (INPUT_END, None)), buttons)
    link = DeviceLink(node, device)
    link.start(lambda event: put((FROM_B, event)))
    err(f"{args.name}: {args.role} {args.lang}. 한 줄 = 발화 하나, / 로 시작하면 명령, Ctrl+C 로 끝")

    try:
        await consume(inbox, node, client, link)
    finally:
        link.close()
        # 정상 종료는 offline 을 보내고 끊는다(D-17). PUBACK 을 최대 1초 기다리지만 루프는 이미 끝났다
        say_offline(client, args.name)
        hang_up(client)  # 브로커가 DISCONNECT 를 읽은 뒤 닫는다. 바로 닫으면 Will 이 나갈 수 있다 (S15P31E111-145)


def main(args=None, buttons=None):
    args = args or parse_args()
    try:
        asyncio.run(run(args, buttons=buttons))
    except KeyboardInterrupt:
        pass  # 신호 처리기를 달기 전(시작 직후)의 Ctrl+C. asyncio.run 이 run() 을 취소해 끝낸다
    err("끝")


if __name__ == "__main__":
    main()
