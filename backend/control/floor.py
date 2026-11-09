# floor.py: 발언권 상태 머신, 진행자 단말 판정 (S15P31E111-97)
#
# 설계: floor-control.md §1 원칙 · §2 전역 상태 · §4 진행자 단말 · §5 이벤트 처리표.
# 필드 이름은 mqtt-protocol.md §4.4 floor_state 와 맞춘다.
#   두 문서는 저장소에서 뺐다(S15P31E111-89). 원본은 git ee2224e 의 docs/04-architecture/ 에 있다.
# 10/26 결정이 문서보다 먼저다.
#   - 끼어들기 확정: 진행자 버튼 → 지금 참여자 즉시 회수(barge_in) → 진행자 발언 (ADR-0002)
#   - 진행자 발언에도 무음 한도 시간 초과를 적용한다 (D-03). 그래서 진행자의 Release(timeout)도 받는다
#   - 회수 때 재생 중인 소리를 끊을지는 수신 단말 몫이다. 여기서는 회수 사유만 정확히 알린다
#
# 쓰는 법: 이벤트 하나마다 step() 을 부른다.
#   floor, notice = step(floor, Request("ssafy-02"))
#   notice 가 None 이 아니면 모든 단말에 알린다 (floor_link.py · node.py)
# 단말은 change 가 아니라 speaker·turn 을 따른다. change 는 화면 표시용이다
#
# 순수 로직이다. MQTT·시계·파일을 쓰지 않는다. 그래서 브로커 없이 pytest 로 시험한다.
# epoch · seq · msg_id · sent_at_ms 는 보내는 쪽이 붙인다. 이 모듈은 모른다.
# 시험은 tests/test_floor.py.

from dataclasses import dataclass, field, replace
from enum import Enum

from contract.events import RejectReason, ScreenToggle


class Kind(str, Enum):
    """이번에 무엇이 바뀌었나 (mqtt-protocol §4.4 change.kind)."""

    SESSION_START = "session_start"
    SESSION_END = "session_end"
    REQUEST = "request"  # 대기열에 넣음
    CANCEL = "cancel"  # 대기열에서 뺌
    GRANT = "grant"  # 승인, 또는 진행자 발언 시작
    RELEASE = "release"  # 반납
    REVOKE = "revoke"  # 회수
    DEQUEUE = "dequeue"  # 대기열에 있던 단말이 끊겨서 뺌
    RESYNC = "resync"  # 상태는 그대로. 다시 알리기만 한다


class Reason(str, Enum):
    """반납 사유 3개 + 회수 사유 4개 (mqtt-protocol §4.4, SRS F-07-R17). device_fault 는 -167 에서 더했다."""

    SELF = "self"  # 본인 반납
    TIMEOUT = "timeout"  # 시간 초과 (무음 한도)
    DEVICE_FAULT = "device_fault"  # 장치 실패 (contract DeviceFault)
    MODERATOR = "moderator"  # 진행자 회수
    BARGE_IN = "barge_in"  # 진행자 끼어들기
    DISCONNECT = "disconnect"  # 연결 끊김
    SESSION_END = "session_end"  # 세션 종료


# ---- 진행자 단말의 전역 상태 (floor-control §2) ----


@dataclass(frozen=True)
class Floor:
    """진행자 단말이 들고 있는 값. 바꾸지 않는다. step() 이 새 값을 돌려준다."""

    moderator: str  # 진행자 단말 번호. 진행자가 말하면 speaker 가 이 값이 된다
    session_id: str | None = None  # 세션 없으면 None
    speaker: str | None = None  # 지금 발언자 단말 번호. 없으면 None
    turn: int = 0  # 발언 번호. 승인·진행자 발언 시작마다 1씩 는다. 세션 시작 때 0
    queue: tuple[str, ...] = ()  # 대기열. 도착 순서
    disconnected: frozenset[str] = field(default_factory=frozenset)  # 연결 끊김으로 표시된 단말


# ---- 알릴 발언권 상태 (mqtt-protocol §4.4 floor_state 의 본문) ----


@dataclass(frozen=True)
class Change:
    kind: Kind
    device: str | None = None  # 바뀐 단말. session_start · resync 는 None
    reason: Reason | None = None  # release · revoke · dequeue 일 때만


@dataclass(frozen=True)
class FloorState:
    """모든 단말에 알리는 발언권 상태. Floor 에서 끊김 표시만 뺀 것 + change."""

    session_id: str | None
    speaker: str | None
    turn: int
    queue: tuple[str, ...]
    change: Change


# ---- 이벤트 ----
# 참여자가 MQTT 로 보낸 것: Request · Cancel · Release
# 진행자 단말 안에서 바로 들어오는 것 (D-06): Grant · Revoke · ModeratorButton · ScreenToggle(contract) ·
#   SessionStart · SessionEnd, 그리고 진행자 자신의 시간 초과 Release
#   앞의 여섯(진행자 조작)을 받지 않는 사유는 refusal() 이 정한다. 화면 앱에 돌려준다 (-137)
# presence 에서 온 것: Disconnect · Reconnect


@dataclass(frozen=True)
class Request:
    device: str


@dataclass(frozen=True)
class Cancel:
    device: str  # ⚠️ QoS 1 로 다시 온 취소는 #5 로 새 발언을 끝낸다. 부르는 쪽이 msg_id 로 먼저 거른다


@dataclass(frozen=True)
class Release:
    device: str
    turn: int  # 반납하는 발언 번호. 지금 발언 번호와 다르면 늦게 온 반납이다 (mqtt-protocol §4.5)
    reason: Reason  # SELF · TIMEOUT · DEVICE_FAULT. 돌아온 발언자가 내놓을 때는 DISCONNECT (D-89 ②, LocalFloor.give_back)


@dataclass(frozen=True)
class Grant:
    device: str


@dataclass(frozen=True)
class Revoke:
    device: str  # 화면 앱이 회수하려는 발언자. 두 번 눌려도 한 번만 회수되게 받는다


@dataclass(frozen=True)
class ModeratorButton:
    pass


@dataclass(frozen=True)
class Disconnect:
    device: str


@dataclass(frozen=True)
class Reconnect:
    device: str


@dataclass(frozen=True)
class SessionStart:
    session_id: str  # 진행자가 만든다 (s-{epoch}-{n}). 만드는 일은 부르는 쪽 몫


@dataclass(frozen=True)
class SessionEnd:
    pass


def _notice(floor, kind, device=None, reason=None):
    return FloorState(
        session_id=floor.session_id,
        speaker=floor.speaker,
        turn=floor.turn,
        queue=floor.queue,
        change=Change(kind, device, reason),
    )


def _resync(floor):
    return floor, _notice(floor, Kind.RESYNC)


def step(floor, event):
    """이벤트 하나를 처리한다. (다음 Floor, 알릴 FloorState 또는 None) 을 돌려준다.

    주석의 #N 은 floor-control §5 처리표의 행 번호다.
    같은 이벤트가 두 번 와도 두 번째는 상태를 바꾸지 않는다 (§5 끝 문단).

    정한 것 (10/27, 상해님이 뒤집을 수 있다)
      - 진행자 조작의 거부(#7 끊긴 단말 승인, §4 발언 중 승인 …)는 (그대로, None). 사유는 refusal 이 정한다 (-137)
      - 끊김 표시된 단말의 요청은 넣지 않고 상태만 다시 알린다. 대기열에 끊긴 단말이 없게 한다(#7 비고)
      - 지금 발언자가 다시 요청하면 상태만 다시 알린다. 승인 뒤 늦게 온 중복 요청이 대기열에 다시 들어가지 않게 한다
      - 진행자 이름으로 온 요청도 넣지 않고 상태만 다시 알린다. 진행자는 요청 없이 버튼으로 발언한다 (-137)
      - 세션 종료 알림은 kind 가 늘 SESSION_END 다. 발언 중이던 사람이 있으면 device 에 그 단말, reason 에 SESSION_END
    """
    if refusal(floor, event):
        return floor, None

    match event:
        case SessionStart(session_id):
            floor = replace(floor, session_id=session_id, speaker=None, turn=0, queue=())
            return floor, _notice(floor, Kind.SESSION_START)

        case SessionEnd():
            cut = floor.speaker
            floor = replace(floor, session_id=None, speaker=None, queue=())  # 15
            return floor, _notice(floor, Kind.SESSION_END, cut, Reason.SESSION_END if cut else None)

        case Disconnect(x):
            floor = replace(floor, disconnected=floor.disconnected | {x})
            if floor.session_id is None:
                return floor, None
            if floor.speaker == x:  # 9
                floor = replace(floor, speaker=None)
                return floor, _notice(floor, Kind.REVOKE, x, Reason.DISCONNECT)
            if x in floor.queue:  # 10
                floor = replace(floor, queue=_without(floor.queue, x))
                return floor, _notice(floor, Kind.DEQUEUE, x, Reason.DISCONNECT)
            return floor, None

        case Reconnect(x):  # 14
            floor = replace(floor, disconnected=floor.disconnected - {x})
            return _resync(floor)

        # 여기부터는 세션 중에만 뜻이 있다. 세션 전 진행자 조작은 refusal 이 거른다
        case Request() | Cancel() | Release() if floor.session_id is None:
            return floor, None  # 1. 세션 전 요청·취소·반납은 무시

        case Request(x):
            if x in floor.disconnected or x == floor.speaker or x in floor.queue:  # 2 중복 요청
                return _resync(floor)
            if x == floor.moderator:  # 진행자 번호로 온 floor/cmd. 넣으면 버튼으로 발언할 때 발언자이면서 대기열에 남는다
                return _resync(floor)
            floor = replace(floor, queue=floor.queue + (x,))  # 2
            return floor, _notice(floor, Kind.REQUEST, x)

        case Cancel(x):
            if x in floor.queue:  # 3
                floor = replace(floor, queue=_without(floor.queue, x))
                return floor, _notice(floor, Kind.CANCEL, x)
            if floor.speaker == x:  # 5. 승인 뒤 도착한 취소 = 본인 반납
                floor = replace(floor, speaker=None)
                return floor, _notice(floor, Kind.RELEASE, x, Reason.SELF)
            return _resync(floor)  # 4. 늦게 온 취소

        case Release(x, turn, reason):
            if floor.speaker == x and floor.turn == turn:  # 8. 다음 사람에게 넘기지 않는다
                floor = replace(floor, speaker=None)
                # 돌아온 발언자는 #9 끊김 회수와 같게 알린다. 다른 단말의 수신 판정·화면은 값이 같으면 고칠 것이 없다
                kind = Kind.REVOKE if reason == Reason.DISCONNECT else Kind.RELEASE
                return floor, _notice(floor, kind, x, reason)
            return _resync(floor)  # 13. 늦게 온 반납

        case Grant(x):
            floor = replace(floor, speaker=x, turn=floor.turn + 1, queue=_without(floor.queue, x))  # 6
            return floor, _notice(floor, Kind.GRANT, x)

        case Revoke(x):
            floor = replace(floor, speaker=None)  # 11
            return floor, _notice(floor, Kind.REVOKE, x, Reason.MODERATOR)

        case ModeratorButton() | ScreenToggle():  # ScreenToggle 은 D-87 ②. 물리 진행자 버튼과 같다
            return _moderator_button(floor)

        case _:
            raise TypeError(f"모르는 이벤트: {event!r}")


def refusal(floor, event):
    """진행자 조작(Grant · Revoke · ModeratorButton · ScreenToggle · SessionStart · SessionEnd)을 받지 않는 사유.

    받으면 None. 다른 사건에는 늘 None 이다. step 은 이것으로 거부한다.
    그래서 진행자 조작은 사유가 있을 때만, 그리고 그때는 늘 (그대로, None) 이다.
    사유는 화면 앱에 돌려준다 (node.py on_screen → contract.CommandResult, SRS IF-W07).
    """
    match event:
        case SessionStart():
            if floor.session_id is not None:
                return RejectReason.SESSION_ACTIVE
        case SessionEnd() | Grant() | Revoke() | ModeratorButton() | ScreenToggle() if floor.session_id is None:
            return RejectReason.NO_SESSION  # 1
        case Grant(x):
            if floor.speaker is not None:  # §4 Q4. 먼저 회수해야 한다
                return RejectReason.SPEAKER_BUSY
            if x in floor.disconnected:  # 7
                return RejectReason.DEVICE_DISCONNECTED
            if x not in floor.queue:  # §4. 대기열에 있는 사람만
                return RejectReason.NOT_IN_QUEUE
        case Revoke(x):  # 화면이 본 발언자를 싣는다. 두 번 눌려도 다음 발언자는 회수하지 않는다
            if floor.speaker is None:
                return RejectReason.NO_SPEAKER
            if floor.speaker != x:
                return RejectReason.NOT_SPEAKER
            if x == floor.moderator:  # §4. 진행자 발언은 버튼·토글로 반납한다
                return RejectReason.MODERATOR_SPEAKING
        case ScreenToggle(turn):
            if turn != floor.turn:  # 화면이 본 발언 번호가 지금과 다르면 늦게 온 것이다
                return RejectReason.STALE_TURN
    return None


def _moderator_button(floor):
    """진행자 버튼 한 번. ModeratorButton 과 ScreenToggle 이 같이 쓴다."""
    me = floor.moderator
    if floor.speaker is None:  # §4. 진행자 발언 시작. 요청·승인 없음
        floor = replace(floor, speaker=me, turn=floor.turn + 1)
        return floor, _notice(floor, Kind.GRANT, me)
    if floor.speaker == me:  # §7 Q1. 진행자 반납
        floor = replace(floor, speaker=None)
        return floor, _notice(floor, Kind.RELEASE, me, Reason.SELF)
    cut = floor.speaker  # 12. 끼어들기: 즉시 회수하고 진행자가 발언한다
    floor = replace(floor, speaker=me, turn=floor.turn + 1)
    return floor, _notice(floor, Kind.REVOKE, cut, Reason.BARGE_IN)


def _without(queue, x):
    return tuple(d for d in queue if d != x)
