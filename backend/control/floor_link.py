# floor_link.py: 발언권 상태 머신(floor.py)과 MQTT 메시지 사이 (S15P31E111-104)
# 설계: mqtt-protocol §3·§4.4·§4.5, floor-control §3. MQTT 연결은 node.py 가 한다.
# 명령 중복은 진행자가 msg_id 로 거른다. QoS 1 재전송은 msg_id 가 같다 (§4.5 를 바꿈)
# 링크가 끊겼다 돌아오면 seq 가 같은 floor_state 도 받는다. 재접속 때 retained 가 같은 seq 로 온다

import json
import time
import uuid
from collections import deque

from contract.events import DeviceStatus
from control.floor import Cancel, Change, Floor, FloorState, Kind, Reason, Release, Request, SessionStart, step

# 단말 역할 (node.py --role)
MODERATOR = "moderator"
PARTICIPANT = "participant"

FLOOR_STATE = "e111/v1/floor/state"
CMD_FMT = "e111/v1/floor/cmd/{}"
CMD_ALL = CMD_FMT.format("+")

REQUEST = "floor_request"
CANCEL = "floor_cancel"
RELEASE = "floor_release"
CMD_TYPES = (REQUEST, CANCEL, RELEASE)
RELEASE_REASONS = (
    Reason.SELF.value,
    Reason.TIMEOUT.value,
    Reason.DEVICE_FAULT.value,
    Reason.DISCONNECT.value,  # 돌아온 발언자 (D-89 ②)
)

DEDUP_SIZE = 256  # ⚠️ 우리가 정한 값

# §4.1 공통 필드. 모르는 필드는 무시한다
COMMON = {"v": int, "type": str, "msg_id": str, "sender": str, "sent_at_ms": int}


def _base(type_, sender):
    return {
        "v": 1,
        "type": type_,
        "msg_id": uuid.uuid4().hex,
        "sender": sender,
        "sent_at_ms": int(time.time() * 1000),
    }


def _check_fields(data, fields):
    """없거나 타입이 틀린 필드의 이유, 문제없으면 None. bool 은 int 로 치지 않는다."""
    for key, typ in fields.items():
        if key not in data:
            return f"{key} 없음"
        if isinstance(data[key], bool) or not isinstance(data[key], typ):
            return f"{key} 타입 틀림"
    return None


def _load(payload):
    try:
        data = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "JSON 아님"
    if not isinstance(data, dict):
        return None, "dict 아님"
    return data, None


def new_epoch():
    """진행자 앱을 켤 때마다 새로 만드는 8자 16진 값."""
    return uuid.uuid4().hex[:8]


def cmd_message(sender, type_, turn=None, reason=None):
    """§4.5 명령 하나. floor_release 에만 turn·reason 을 싣는다."""
    msg = _base(type_, sender)
    if type_ == RELEASE:
        msg["turn"] = turn
        msg["reason"] = reason
    return msg


def parse_cmd(topic, payload):
    """명령 하나를 floor 사건으로 바꾼다. ((사건, msg_id), None) 이나 (None, 이유). 토픽과 sender 가 다르면 버린다."""
    head, tail = CMD_FMT.split("{}")
    device = topic.removeprefix(head).removesuffix(tail)
    if not device or "/" in device or topic != CMD_FMT.format(device):
        return None, "명령 토픽 아님"

    data, problem = _load(payload)
    if problem:
        return None, problem
    if data.get("type") not in CMD_TYPES:
        return None, "발언권 명령 아님"
    problem = _check_fields(data, COMMON)
    if problem:
        return None, problem
    if data["v"] != 1:
        return None, "v가 1이 아님"
    if data["sender"] != device:
        return None, "토픽과 sender 다름"

    if data["type"] == REQUEST:
        event = Request(device)
    elif data["type"] == CANCEL:
        event = Cancel(device)
    else:
        problem = _check_fields(data, {"turn": int, "reason": str})
        if problem:
            return None, problem
        if data["reason"] not in RELEASE_REASONS:
            return None, f"모르는 반납 사유: {data['reason'][:20]}"
        event = Release(device, data["turn"], Reason(data["reason"]))
    return (event, data["msg_id"]), None


class CmdDeduper:
    """최근 명령 msg_id 를 DEDUP_SIZE 개까지 기억한다."""

    def __init__(self, size=DEDUP_SIZE):
        self._order = deque()
        self._ids = set()
        self._size = size

    def seen(self, msg_id):
        """처음이면 기억하고 False, 본 적 있으면 True."""
        if msg_id in self._ids:
            return True
        self._ids.add(msg_id)
        self._order.append(msg_id)
        if len(self._order) > self._size:
            self._ids.discard(self._order.popleft())
        return False


def state_message(sender, epoch, seq, notice):
    """floor.FloorState 를 §4.4 floor_state dict 로 바꾼다."""
    change = notice.change
    return {
        **_base("floor_state", sender),
        "epoch": epoch,
        "seq": seq,
        "session_id": notice.session_id,
        "speaker": notice.speaker,
        "turn": notice.turn,
        "queue": list(notice.queue),
        "change": {
            "kind": change.kind.value,
            "device": change.device,
            "reason": change.reason.value if change.reason else None,
        },
    }


STATE_FIELDS = {"epoch": str, "seq": int, "turn": int, "queue": list, "change": dict}


def parse_state(payload):
    """floor_state 하나를 검사한다. (dict, None) 이나 (None, 이유)."""
    data, problem = _load(payload)
    if problem:
        return None, problem
    if data.get("type") != "floor_state":
        return None, "floor_state 아님"
    problem = _check_fields(data, COMMON) or _check_fields(data, STATE_FIELDS)
    if problem:
        return None, problem
    if data["v"] != 1:
        return None, "v가 1이 아님"
    for key in ("session_id", "speaker"):
        if key not in data:
            return None, f"{key} 없음"
        if data[key] is not None and not isinstance(data[key], str):
            return None, f"{key} 타입 틀림"
    if not all(isinstance(d, str) for d in data["queue"]):
        return None, "queue 타입 틀림"
    if not isinstance(data["change"].get("kind"), str):
        return None, "change.kind 없음"
    return data, None


class Moderator:
    """진행자 판정. floor.step 에 epoch·seq·세션 번호·명령 중복 거르기를 더한다. 보내지는 않는다."""

    def __init__(self, me, epoch=None):
        self.me = me
        self.floor = Floor(me)
        self.epoch = epoch or new_epoch()
        self.seq = 0
        self.sessions = 0  # 시작한 세션 수. 세션 id 끝 번호
        self.cmds = CmdDeduper()

    def session_start(self):
        """새 세션 시작 사건. 세션 id 는 s-{epoch}-{n} (§4.4). 번호는 handle 이 받아들일 때 센다(거부되면 비지 않게)."""
        return SessionStart(f"s-{self.epoch}-{self.sessions + 1}")

    def is_duplicate(self, msg_id):
        """명령 msg_id 를 본 적 있으면 True. 처음이면 기억하고 False."""
        return self.cmds.seen(msg_id)

    def handle(self, event):
        """사건 하나를 판정한다. 알릴 것이 있으면 floor_state dict, 없으면 None."""
        self.floor, notice = step(self.floor, event)
        if notice and notice.change.kind == Kind.SESSION_START:
            self.sessions += 1
        return self._message(notice) if notice else None

    def snapshot(self):
        """지금 상태를 다시 알릴 floor_state. 접속할 때마다 보낸다 (§4.4)."""
        f = self.floor
        return self._message(FloorState(f.session_id, f.speaker, f.turn, f.queue, Change(Kind.RESYNC)))

    def _message(self, notice):
        self.seq += 1
        return state_message(self.me, self.epoch, self.seq, notice)


class LocalFloor:
    """이 단말이 아는 발언권 상태. 화면용 contract.FloorView 와 다르다.

    진행자가 알린 floor_state 로 덮어쓴다. 발언 중은 진행자가 알린 뒤에만 된다 (ADR-0004).
    """

    def __init__(self, me):
        self.me = me
        self.epoch = None
        self.seq = 0
        self.moderator = None  # 마지막 floor_state 를 보낸 단말
        self.session_id = None
        self.speaker = None
        self.turn = 0
        self.queue = ()
        self.change = None
        self.synced = False  # 지금 링크로 floor_state 를 받았나
        self._link_new = False  # 접속한 뒤 아직 floor_state 를 못 받았다 (link_up)
        self._given_back = None  # 돌아와서 내놓은 (세션, 발언 번호). 진행자가 넘어갈 때까지 마이크를 열지 않는다
        self._give_back_unsent = False  # 내놓는 명령을 아직 안 보냈다 (give_back)
        self.offline = set()
        self._local = None  # 버튼으로 바꾼 표시. 다음 floor_state 가 지운다. 반납했으면 그 발언이 끝날 때까지 남는다
        self._released = None  # 버튼으로 반납한 (세션, 발언 번호). 진행자가 아직 모르는 동안 마이크를 다시 열지 않는다

    def apply(self, data):
        """parse_state 를 통과한 floor_state 를 받는다. 받아들였으면 True."""
        if data["epoch"] == self.epoch:
            if data["seq"] < self.seq or (data["seq"] == self.seq and self.synced):
                return False  # §4.4 받을 때 2
        # 끊기기 전 발언이면 번호가 같다. 번호가 다르면 끊긴 사이 새로 승인된 것이라 그대로 말한다.
        # 다시 켰으면(epoch 없음) 이 프로세스가 승인받은 적이 없으니 전 프로세스의 발언이다
        held = self.epoch is None or (self.session_id, self.turn) == (data["session_id"], data["turn"])
        if self._link_new and held and data["speaker"] == self.me:
            self._given_back = (data["session_id"], data["turn"])
            self._give_back_unsent = True
        self._link_new = False
        self.epoch = data["epoch"]
        self.seq = data["seq"]
        self.moderator = data["sender"]
        self.session_id = data["session_id"]
        self.speaker = data["speaker"]
        self.turn = data["turn"]
        self.queue = tuple(data["queue"])
        self.change = data["change"]
        self.synced = True
        # 반납이 닿기 전에 낸 floor_state 는 아직 나를 발언자로 둔다. 이것으로 표시를 지우면 마이크가 다시 열린다 (-168)
        if self.speaker != self.me or (self.session_id, self.turn) != self._released:
            self._local = None
            self._released = None
        return True

    def link_lost(self):
        """브로커 링크가 끊겼다. 다음 floor_state 까지 연결 끊김이다."""
        self.synced = False

    def link_up(self):
        """참여자가 브로커에 붙었다. 이 접속의 첫 floor_state 로 돌아온 발언자인지 가른다 (D-89 ②).

        Will Delay 안에 돌아오면 진행자는 끊긴 줄 모르고 마이크가 다시 열린다. 다시 켠 단말은 발화 번호가 1부터라
        받는 쪽이 중복으로 버린다. 살아 있던 단말도 끊긴 사이 말이 사라진다. 그래서 내놓고 다시 신청한다.
        진행자는 부르지 않는다. 판정하는 쪽이라 내놓을 상대가 없고, 다시 붙으면 자기 발언을 이어 간다.
        """
        self._link_new = True

    def give_back(self):
        """돌아와서 내놓을 명령 (type, turn, reason). 한 번만 준다. 없으면 None."""
        if not self._give_back_unsent:
            return None
        self._give_back_unsent = False
        return RELEASE, self.turn, Reason.DISCONNECT.value

    def presence(self, device, status):
        """presence 하나. 진행자가 offline 이면 online 이 아니라 새 floor_state 를 받아야 돌아온다 (토픽이 달라 순서 없음).

        ⚠️ 켜질 때 진행자 offline 과 옛 floor_state 를 같이 받았고 online 이 먼저 오면 잠깐 옛 상태가 보인다.
        """
        if status == "offline":
            self.offline.add(device)
            if device == self.moderator:
                self.synced = False
        else:
            self.offline.discard(device)

    @property
    def status(self):
        if not self.synced or self.moderator in self.offline:
            return DeviceStatus.DISCONNECTED
        if self.session_id is None:
            return DeviceStatus.SESSION_WAIT
        if self._local is not None:
            return self._local
        if self.speaker == self.me:
            given_back = (self.session_id, self.turn) == self._given_back
            return DeviceStatus.IDLE if given_back else DeviceStatus.SPEAKING
        if self.me in self.queue:
            return DeviceStatus.REQUESTING
        return DeviceStatus.IDLE

    def button(self):
        """참여자 버튼 한 번. 보낼 명령 (type, turn, reason), 무시하면 None."""
        status = self.status
        if status == DeviceStatus.IDLE:
            self._local = DeviceStatus.REQUESTING
            return REQUEST, None, None
        if status == DeviceStatus.REQUESTING:
            self._local = DeviceStatus.IDLE
            return CANCEL, None, None
        if status == DeviceStatus.SPEAKING:
            self._local = DeviceStatus.IDLE  # 마이크는 진행자 확인 전에 닫는다
            self._released = (self.session_id, self.turn)
            return RELEASE, self.turn, Reason.SELF.value
        return None

    def gave_up(self):
        """무음 · 장치 실패로 스스로 반납했다. 버튼 반납처럼 진행자 확인 전에 대기로 본다.

        B 에는 이미 대기로 알렸다. 그 사이 온 누름도 화면이 본 것과 같은 상태로 판정한다 (node.py on_button).
        """
        self._local = DeviceStatus.IDLE

    def can_speak(self):
        """발화를 보내도 되나 (F-04-R4)."""
        return self.status == DeviceStatus.SPEAKING
