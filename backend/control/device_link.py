# device_link.py: 백엔드 A 쪽의 A·B 경계 (S15P31E111-99)
# 사건 모양은 contract/events.py. 여기는 언제 무엇을 B 에 보내고, B 가 넘긴 것을 보낼지 가린다.
# MQTT 로 보내는 일은 node.py 가 한다(floor_link.py 와 같다). 그래서 브로커 없이 시험한다(tests/test_device_link.py).
#
# B 객체가 갖출 것(start · handle · close)과 부르는 규칙은 contract/events.py "B 객체" 절에 있다 (!47 합의).
# 버튼(device/gpio_in.py)의 state_changed() 는 B 가 부른다. A 는 DeviceState 를 보내기만 하고,
#   B 가 받아 status 가 바뀔 때만 부른다 (F-08-R8)

from contract.events import (
    DeviceState,
    DeviceStatus,
    EndReason,
    FloorView,
    MicClose,
    MicOpen,
    Play,
    SessionEnded,
    SessionStarted,
    StopPlay,
    ToControl,
)
from control.floor import Kind
from control.presence import ONLINE, parse_presence

SILENCE_LIMIT_S = 10.0  # 진행자 발언에도 같다 (D-03). 11/09 Pi 실기기 시험 뒤 -168 의 20초를 되돌렸다 (S15P31E111-196)
# 무음 시계는 받아 적힌 문장과 말소리(VAD + 크기 문턱)로 다시 센다 (S15P31E111-197, device/silence.py deadline).
# ⚠️ 말소리만으로는 마지막 문장 + 한도 + 20초(VOICE_GRACE_S)까지만 늘린다. VAD 정보가 없는 엔진은 문장만 본다

KEPT = (EndReason.SELF, EndReason.TIMEOUT, EndReason.DEVICE_FAULT)  # 마이크를 닫은 뒤 온 문장도 보내는 사유. 회수 넷은 버린다 (D-32, F-04-R4)
ENDED = (Kind.RELEASE.value, Kind.REVOKE.value, Kind.SESSION_END.value)  # 발언이 끝난 변화
# 다른 단말에 그 발언자의 재생을 멈추라고 하는 회수 사유 (StopPlay). 끼어들기(D-31)와 진행자 회수(S15P31E111-242).
# 끊김 회수는 안 멈춘다 - 진행자가 끊은 것이 아니라 연결이 끊긴 것이라, 이미 받은 말은 끝까지 들려준다.
# 세션이 끝나면 그 세션에서 소리를 넘긴 사람 모두를 멈춘다 (heard, -242). 반납 · 무음 · 장치 실패는 안 멈춘다
STOPS = (EndReason.BARGE_IN.value, EndReason.MODERATOR.value)


def entry(put):
    """B → A 입구. B 의 어느 스레드에서 불러도 된다. put 은 call_soon_threadsafe 로 루프 큐에 넣는 함수."""

    def to_control(event):
        if not isinstance(event, ToControl):
            raise TypeError(f"B → A 사건이 아님: {event!r}")  # 잘못 넘긴 B 의 스레드에서 바로 터지게
        put(event)

    return to_control


def _reason(value):
    """floor_state change.reason 글자를 EndReason 으로. 모르는 값이면 None (parse_state 는 이 칸을 보지 않는다)."""
    try:
        return EndReason(value)
    except ValueError:
        return None


class DeviceLink:
    """루프 스레드에서만 쓴다. 발언권이 바뀌면 B 에 알리고, B 가 넘긴 발화·무음 신호를 가린다."""

    def __init__(self, node, device, silence_limit_s=SILENCE_LIMIT_S):
        self.node = node
        self.device = device
        self.silence_limit_s = silence_limit_s
        self.mic = None  # 마이크를 연 (세션, 발언 번호)
        self.closed = None  # 마지막으로 닫은 (세션, 발언 번호, 사유)
        self.held = None  # 시간 초과 · 장치 실패로 반납한 때의 floor_state (epoch, seq). 다음 floor_state 까지 대기로 본다
        self.seen = None  # B 에 알린 마지막 floor_state (epoch, seq)
        self.session = None  # B 에 SessionStarted 로 알리고 아직 SessionEnded 를 안 보낸 세션
        self.peers = {}  # 다른 단말 → online·offline
        self.sent = {}  # 사건 종류 → 마지막으로 보낸 값. 같으면 다시 보내지 않는다
        self.heard = set()  # 이 세션에 B 에 Play 를 넘긴 발신 단말. 세션이 끝나면 이 사람들의 재생을 멈춘다 (-242)

    def start(self, put):
        self.device.start(entry(put))
        self.sync()

    def close(self):
        self.device.close()

    def send(self, event):
        if isinstance(event, Play):
            self.heard.add(event.sender)
        self.device.handle(event)

    def presence(self, topic, payload):
        """presence 하나. 화면용 접속 현황에만 쓴다. 판정은 node.on_presence 가 한다."""
        got, problem = parse_presence(topic, payload)
        if problem is None and got[0] != self.node.name:
            self.peers[got[0]] = got[1]

    def sync(self):
        """사건 하나를 처리한 뒤 부른다. 소리와 마이크가 급하다.

        재생 멈춤 → 마이크 닫기 → 세션 끝·시작 → 마이크 열기 → 단말 상태 → 화면 순서다.
        마이크 사건이 늘 제 세션 안에 들게 세션 사건을 닫기와 열기 사이에 둔다 (contract "세션 시작 · 종료").
        """
        view = self.node.view
        if (view.epoch, view.seq) != self.seen:
            self.seen = (view.epoch, view.seq)
            change = view.change or {}
            if change.get("kind") == Kind.REVOKE.value and change.get("reason") in STOPS \
                    and change.get("device") != self.node.name:
                self.send(StopPlay(change["device"]))  # 끼어들기 · 진행자 회수 (STOPS). 회수된 단말 자신은 MicClose 를 받는다
        if self.session is not None and view.session_id != self.session:
            # B 가 든 세션이 끝났다 (세션 종료 · 진행자가 다시 켜져 세션이 사라짐 · 다른 세션). 끝난 세션의 소리를 남기지 않는다.
            # 연결만 끊긴 것은 여기 안 온다 - 세션 ID 는 다음 floor_state 까지 그대로다 (contract "세션 시작 · 종료")
            for sender in sorted(self.heard):
                self.send(StopPlay(sender))
            self.heard.clear()

        status = self.status()
        want = (view.session_id, view.turn) if status == DeviceStatus.SPEAKING else None
        if self.mic is not None and want != self.mic:
            self._close(self._end_reason())
        self._session(view.session_id)
        if want is not None and want != self.mic:
            self.mic = want
            self.send(MicOpen(view.turn, self.silence_limit_s))

        self._send_changed(DeviceState(status, self.node.moderator is not None and bool(view.queue), view.moderator))
        self._send_changed(self._floor_view())

    def utterance(self, spoken):
        """B 가 넘긴 보낼 발화. 보낼 utterance dict, 보내면 안 되면 None."""
        key = (self.node.session_id, spoken.turn)
        kept = self.closed is not None and self.closed[:2] == key and self.closed[2] in KEPT  # D-32
        if key != self.mic and not kept:
            return None
        return self.node.next_utterance(spoken.text, spoken.turn, spoken.lang, spoken.voice)

    def timeout(self, silence):
        """B 가 넘긴 무음 신호. 반납할 발언 번호, 지금 열린 마이크의 것이 아니면 None."""
        return self._give_up(silence.turn, EndReason.TIMEOUT)

    def fault(self, fault):
        """B 가 넘긴 장치 실패. 반납할 발언 번호, 지금 열린 마이크의 것이 아니면 None."""
        return self._give_up(fault.turn, EndReason.DEVICE_FAULT)

    def _give_up(self, turn, reason):
        if (self.node.session_id, turn) != self.mic:
            return None
        view = self.node.view
        self.held = (view.epoch, view.seq)
        view.gave_up()
        self._close(reason)  # 버튼 반납처럼 진행자 확인 전에 닫는다
        return turn

    def status(self):
        """B 에 알리는 단말 상태. 시간 초과 · 장치 실패로 반납했으면 진행자 확인 전에도 대기다."""
        view = self.node.view
        if view.status == DeviceStatus.SPEAKING and self.held == (view.epoch, view.seq):
            return DeviceStatus.IDLE
        return view.status

    def _session(self, session_id):
        """세션 ID 가 바뀌었으면 끝을 먼저, 시작을 나중에 알린다. 같은 세션의 resync 는 다시 알리지 않는다."""
        if session_id == self.session:
            return
        if self.session is not None:
            self.send(SessionEnded(self.session))
        if session_id is not None:
            self.send(SessionStarted(session_id))
        self.session = session_id

    def _close(self, reason):
        self.closed = (*self.mic, reason)
        self.mic = None
        self.send(MicClose(reason))

    def _end_reason(self):
        view = self.node.view
        change = view.change or {}
        if change.get("device") == self.node.name and _reason(change.get("reason")):
            return _reason(change["reason"])  # 반납 확인 · 회수 · 세션 종료
        if view.status == DeviceStatus.DISCONNECTED:
            return EndReason.DISCONNECT
        if view.session_id is None:
            return EndReason.SESSION_END
        if view.speaker == self.node.name:
            return EndReason.SELF  # 버튼 반납. LocalFloor.button 이 진행자 확인 전에 대기로 바꾼다
        return EndReason.DISCONNECT  # 진행자가 다시 켜져 발언이 사라졌다. 회수로 보고 닫은 뒤 문장은 버린다

    def _floor_view(self):
        view = self.node.view
        change = view.change or {}
        device = change.get("device")
        ended = device if change.get("kind") in ENDED and isinstance(device, str) else None
        return FloorView(
            session_id=view.session_id,
            speaker=view.speaker,
            turn=view.turn,
            queue=view.queue,
            online=tuple(sorted(d for d, s in self.peers.items() if s == ONLINE)),
            offline=tuple(sorted(d for d, s in self.peers.items() if s != ONLINE)),
            leaving=(),  # 범위 이탈 판정(A-8)이 생기기 전까지 늘 (). 이 () 는 "이탈 없음" 이 아니다
            # 진행자 단말만 채운다. 참여자 단말은 늘 () 이고, 그때 () 는 "경고 없음" 이 아니다
            warnings=self.node.roster.shown if self.node.roster is not None else (),
            ended=ended,
            reason=_reason(change.get("reason")) if ended else None,
        )

    def _send_changed(self, event):
        if self.sent.get(type(event)) != event:
            self.sent[type(event)] = event
            self.send(event)
