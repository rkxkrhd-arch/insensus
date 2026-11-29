# test_floor.py: 발언권 상태 머신 시험 (S15P31E111-97 완료 조건)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_floor.py -q
#
# 시험 이름 앞의 숫자는 floor-control.md §5 처리표 행 번호다 (test_01_ … test_15_).
# 그 뒤에 §4 진행자 단말 표, 10/26 결정(끼어들기·진행자 시간 초과), 진행자 조작의 거부 사유(-137),
# 멱등(같은 이벤트 두 번), 불변식이 있다.

import random

import pytest

from contract.events import RejectReason, ScreenToggle
from control.floor import (
    Cancel,
    Change,
    Disconnect,
    Floor,
    FloorState,
    Grant,
    Kind,
    ModeratorButton,
    Reason,
    Reconnect,
    Release,
    Request,
    Revoke,
    SessionEnd,
    SessionStart,
    refusal,
    step,
)

MOD = "ssafy-01"  # 진행자 단말
A = "ssafy-02"
B = "ssafy-03"
SESSION = "s-7f3a9c21-1"


def run(floor, *events):
    """이벤트를 차례로 넣고 (마지막 Floor, 마지막 알림) 을 돌려준다."""
    notice = None
    for event in events:
        floor, notice = step(floor, event)
    return floor, notice


@pytest.fixture
def idle():
    """세션 중, 발언자 없음, 대기열 빔."""
    floor, _ = step(Floor(MOD), SessionStart(SESSION))
    return floor


@pytest.fixture
def a_speaking(idle):
    """A 가 승인받아 발언 중 (turn 1). B 는 대기열에 있다."""
    floor, _ = run(idle, Request(A), Request(B), Grant(A))
    assert (floor.speaker, floor.turn, floor.queue) == (A, 1, (B,))
    return floor


# ---- §5 처리표 15행 ----


@pytest.mark.parametrize(
    "event",
    [
        pytest.param(Request(A), id="request"),
        pytest.param(Cancel(A), id="cancel"),
        pytest.param(Release(A, 1, Reason.SELF), id="release"),
        pytest.param(Grant(A), id="grant"),
        pytest.param(Revoke(A), id="revoke"),
        pytest.param(ModeratorButton(), id="moderator-button"),
        pytest.param(ScreenToggle(0), id="screen-toggle"),
    ],
)
def test_01_세션_전에는_무시한다(event):
    floor = Floor(MOD)
    assert step(floor, event) == (floor, None)


def test_02_요청은_대기열_끝에_도착_순서로_넣는다(idle):
    floor, notice = run(idle, Request(A), Request(B))
    assert floor.queue == (A, B)
    assert notice.change == Change(Kind.REQUEST, B)
    assert notice.queue == (A, B)


def test_02_진행자_이름으로_온_요청은_넣지_않고_다시_알린다(idle):
    # !54 리뷰 중 재현. 넣으면 진행자가 버튼으로 발언할 때 발언자이면서 대기열에 남는다
    floor, notice = step(idle, Request(MOD))
    assert floor == idle
    assert notice.change == Change(Kind.RESYNC)


def test_02_같은_단말_중복_요청은_한_번만_넣는다(idle):
    floor, notice = run(idle, Request(A), Request(A))
    assert floor.queue == (A,)
    assert notice.change == Change(Kind.RESYNC)


def test_03_대기열의_취소는_대기열에서_뺀다(idle):
    floor, notice = run(idle, Request(A), Request(B), Cancel(A))
    assert floor.queue == (B,)
    assert notice.change == Change(Kind.CANCEL, A)


def test_04_늦게_온_취소는_상태_그대로_다시_알린다(idle):
    before, _ = run(idle, Request(A), Cancel(A))
    floor, notice = step(before, Cancel(A))
    assert floor == before
    assert notice.change == Change(Kind.RESYNC)


def test_05_승인_뒤_도착한_취소는_본인_반납이다(a_speaking):
    floor, notice = step(a_speaking, Cancel(A))
    assert floor.speaker is None
    assert notice.change == Change(Kind.RELEASE, A, Reason.SELF)


def test_06_승인하면_발언자가_되고_대기열에서_빠진다(idle):
    floor, notice = run(idle, Request(A), Request(B), Grant(A))
    assert (floor.speaker, floor.turn, floor.queue) == (A, 1, (B,))
    assert notice == FloorState(SESSION, A, 1, (B,), Change(Kind.GRANT, A))


def test_07_끊긴_단말은_승인하지_않는다(idle):
    before, _ = run(idle, Request(A), Disconnect(A))
    assert step(before, Grant(A)) == (before, None)


def test_07_끊김_표시된_단말의_요청은_넣지_않고_다시_알린다(idle):
    # 정한 것: 대기열에 끊긴 단말이 없게 한다 (#7 비고)
    before, _ = step(idle, Disconnect(A))
    floor, notice = step(before, Request(A))
    assert floor == before
    assert notice.change == Change(Kind.RESYNC)


@pytest.mark.parametrize("reason", [Reason.SELF, Reason.TIMEOUT, Reason.DEVICE_FAULT], ids=["self", "timeout", "device-fault"])
def test_08_반납하면_발언자_없음이고_다음_사람에게_넘기지_않는다(a_speaking, reason):
    floor, notice = step(a_speaking, Release(A, 1, reason))
    assert floor.speaker is None
    assert floor.queue == (B,)  # B 는 그대로 기다린다
    assert notice.change == Change(Kind.RELEASE, A, reason)


def test_09_발언자가_끊기면_회수한다(a_speaking):
    floor, notice = step(a_speaking, Disconnect(A))
    assert floor.speaker is None
    assert A in floor.disconnected
    assert notice.change == Change(Kind.REVOKE, A, Reason.DISCONNECT)


def test_10_대기열의_단말이_끊기면_뺀다(idle):
    floor, notice = run(idle, Request(A), Request(B), Disconnect(A))
    assert floor.queue == (B,)
    assert notice.change == Change(Kind.DEQUEUE, A, Reason.DISCONNECT)


def test_10_재연결해도_대기열에_돌아오지_않는다(idle):
    # ADR-0004: 재연결하면 처음부터 요청
    floor, _ = run(idle, Request(A), Disconnect(A), Reconnect(A))
    assert floor.queue == ()


def test_11_화면_앱_회수는_사유_진행자_회수(a_speaking):
    floor, notice = step(a_speaking, Revoke(A))
    assert floor.speaker is None
    assert notice.change == Change(Kind.REVOKE, A, Reason.MODERATOR)


def test_12_끼어들기는_즉시_회수하고_진행자가_발언한다(a_speaking):
    # 10/26 확정 (ADR-0002). 재생 중인 소리를 끊을지는 수신 단말 몫. 여기서는 사유만 본다
    floor, notice = step(a_speaking, ModeratorButton())
    assert (floor.speaker, floor.turn) == (MOD, 2)
    assert floor.queue == (B,)
    assert notice == FloorState(SESSION, MOD, 2, (B,), Change(Kind.REVOKE, A, Reason.BARGE_IN))


def test_13_회수된_뒤_온_반납은_상태_그대로_다시_알린다(a_speaking):
    before, _ = step(a_speaking, Revoke(A))
    floor, notice = step(before, Release(A, 1, Reason.SELF))
    assert floor == before
    assert notice.change == Change(Kind.RESYNC)


def test_13_발언_번호가_다른_반납은_늦게_온_반납이다(a_speaking):
    # A 가 turn 1 을 반납 → 다시 승인받아 turn 2. turn 1 반납의 중복이 늦게 오면 turn 2 를 끝내면 안 된다
    before, _ = run(a_speaking, Release(A, 1, Reason.SELF), Request(A), Grant(A))
    assert (before.speaker, before.turn) == (A, 2)
    floor, notice = step(before, Release(A, 1, Reason.SELF))
    assert floor == before
    assert notice.change == Change(Kind.RESYNC)


def test_돌아온_발언자가_내놓으면_끊김_회수로_알린다(a_speaking):
    # D-89 ②. 다른 단말은 #9 와 같은 값을 본다. 이미 돌아왔으니 끊김 표시는 하지 않는다
    after, notice = step(a_speaking, Release(A, 1, Reason.DISCONNECT))
    assert (after.speaker, after.turn, after.queue, after.disconnected) == (None, 1, (B,), frozenset())
    assert notice.change == Change(Kind.REVOKE, A, Reason.DISCONNECT)


def test_돌아온_발언자의_늦은_내놓기는_다음_발언을_끝내지_않는다(a_speaking):
    floor, _ = run(a_speaking, Release(A, 1, Reason.DISCONNECT), Grant(B))
    after, notice = step(floor, Release(A, 1, Reason.DISCONNECT))
    assert after == floor
    assert notice.change == Change(Kind.RESYNC)


@pytest.mark.parametrize("session", [True, False], ids=["in-session", "no-session"])
def test_14_재연결하면_끊김_표시를_지우고_전체_상태를_다시_알린다(session):
    floor = Floor(MOD)
    if session:
        floor, _ = run(floor, SessionStart(SESSION), Request(B))
    before, _ = step(floor, Disconnect(A))
    after, notice = step(before, Reconnect(A))
    assert A not in after.disconnected
    assert after == floor
    assert notice == FloorState(floor.session_id, floor.speaker, floor.turn, floor.queue, Change(Kind.RESYNC))


def test_15_발언_중_세션_종료는_회수_사유_세션_종료(a_speaking):
    floor, notice = step(a_speaking, SessionEnd())
    assert (floor.session_id, floor.speaker, floor.queue) == (None, None, ())
    assert notice.change == Change(Kind.SESSION_END, A, Reason.SESSION_END)


def test_15_발언자_없을_때_세션_종료(idle):
    floor, notice = run(idle, Request(A), SessionEnd())
    assert (floor.session_id, floor.queue) == (None, ())
    assert notice.change == Change(Kind.SESSION_END)


def test_15_세션_종료_뒤에는_다시_무시한다(a_speaking):
    floor, _ = step(a_speaking, SessionEnd())
    assert step(floor, Request(A)) == (floor, None)


# ---- §4 진행자 단말 표 ----


def test_세션_시작은_발언_번호와_대기열을_새로_시작한다():
    floor, notice = step(Floor(MOD), SessionStart(SESSION))
    assert notice == FloorState(SESSION, None, 0, (), Change(Kind.SESSION_START))
    assert floor.session_id == SESSION


def test_발언자_없을_때_진행자_버튼은_진행자_발언_시작(idle):
    floor, notice = step(idle, ModeratorButton())
    assert (floor.speaker, floor.turn) == (MOD, 1)
    assert notice.change == Change(Kind.GRANT, MOD)


def test_진행자_발언_중_버튼은_반납(idle):
    # §7 Q1
    floor, notice = run(idle, ModeratorButton(), ModeratorButton())
    assert floor.speaker is None
    assert notice.change == Change(Kind.RELEASE, MOD, Reason.SELF)


def test_진행자_발언에도_시간_초과_반납을_받는다(idle):
    # 10/26 결정 (D-03)
    before, _ = step(idle, ModeratorButton())
    floor, notice = step(before, Release(MOD, 1, Reason.TIMEOUT))
    assert floor.speaker is None
    assert notice.change == Change(Kind.RELEASE, MOD, Reason.TIMEOUT)


def test_끼어든_진행자도_시간_초과로_반납한다(a_speaking):
    before, _ = step(a_speaking, ModeratorButton())
    floor, notice = step(before, Release(MOD, 2, Reason.TIMEOUT))
    assert floor.speaker is None
    assert notice.change == Change(Kind.RELEASE, MOD, Reason.TIMEOUT)


def test_발언_중에는_다른_참여자를_승인하지_않는다(a_speaking):
    # §7 Q4: 먼저 회수한 뒤 승인한다
    assert step(a_speaking, Grant(B)) == (a_speaking, None)


def test_대기열에_없는_단말은_승인하지_않는다(idle):
    assert step(idle, Grant(A)) == (idle, None)


def test_진행자_발언은_화면_앱_회수로_끝내지_않는다(idle):
    # §4: 화면 앱 회수는 참여자 발언 중일 때만. 진행자는 버튼으로 반납한다
    before, _ = step(idle, ModeratorButton())
    assert step(before, Revoke(MOD)) == (before, None)


def test_다른_단말을_회수하라고_하면_무시한다(a_speaking):
    assert step(a_speaking, Revoke(B)) == (a_speaking, None)


def test_세션_중_세션_시작은_무시한다(a_speaking):
    assert step(a_speaking, SessionStart("s-7f3a9c21-2")) == (a_speaking, None)


# ---- 진행자 화면 토글 (D-87 ②) ----


def test_화면_토글은_발언자_없을_때_진행자_발언_시작(idle):
    assert step(idle, ScreenToggle(0)) == step(idle, ModeratorButton())


def test_화면_토글은_진행자_발언_중이면_반납(idle):
    before, _ = step(idle, ModeratorButton())
    floor, notice = step(before, ScreenToggle(1))
    assert floor.speaker is None
    assert notice.change == Change(Kind.RELEASE, MOD, Reason.SELF)


def test_화면_토글은_참여자_발언_중이면_끼어들기(a_speaking):
    floor, notice = step(a_speaking, ScreenToggle(1))
    assert (floor.speaker, floor.turn) == (MOD, 2)
    assert notice.change == Change(Kind.REVOKE, A, Reason.BARGE_IN)


def test_물리_버튼_뒤에_늦게_온_화면_토글은_버린다(idle):
    before, _ = step(idle, ModeratorButton())
    assert step(before, ScreenToggle(0)) == (before, None)


def test_승인_뒤에_늦게_온_화면_토글은_끼어들지_않는다(idle):
    before, _ = run(idle, Request(A), Grant(A))
    assert step(before, ScreenToggle(0)) == (before, None)


# ---- 진행자 조작의 거부 사유 (-137, SRS IF-W07). 화면 앱에 돌려준다 ----


@pytest.mark.parametrize(
    "setup, event, reason",
    [
        pytest.param([SessionEnd()], SessionEnd(), RejectReason.NO_SESSION, id="end-no-session"),
        pytest.param([SessionEnd()], Grant(A), RejectReason.NO_SESSION, id="grant-no-session"),
        pytest.param([SessionEnd()], Revoke(A), RejectReason.NO_SESSION, id="revoke-no-session"),
        pytest.param([SessionEnd()], ModeratorButton(), RejectReason.NO_SESSION, id="button-no-session"),
        pytest.param([SessionEnd()], ScreenToggle(0), RejectReason.NO_SESSION, id="toggle-no-session"),
        pytest.param([], SessionStart("s-7f3a9c21-2"), RejectReason.SESSION_ACTIVE, id="start-in-session"),
        pytest.param([Request(A), Request(B), Grant(A)], Grant(B), RejectReason.SPEAKER_BUSY, id="grant-busy"),
        pytest.param([ModeratorButton(), Request(A)], Grant(A), RejectReason.SPEAKER_BUSY, id="grant-mod-busy"),
        pytest.param([Request(A), Disconnect(A)], Grant(A), RejectReason.DEVICE_DISCONNECTED, id="grant-gone"),
        pytest.param([], Grant(A), RejectReason.NOT_IN_QUEUE, id="grant-not-queued"),
        pytest.param([], Revoke(A), RejectReason.NO_SPEAKER, id="revoke-no-speaker"),
        pytest.param([Request(A), Grant(A)], Revoke(B), RejectReason.NOT_SPEAKER, id="revoke-other"),
        pytest.param([ModeratorButton()], Revoke(MOD), RejectReason.MODERATOR_SPEAKING, id="revoke-mod"),
        pytest.param([ModeratorButton()], ScreenToggle(0), RejectReason.STALE_TURN, id="toggle-late"),
    ],
)
def test_진행자_조작을_거부하면_사유가_있고_상태는_그대로다(idle, setup, event, reason):
    before, _ = run(idle, *setup)
    assert refusal(before, event) == reason
    assert step(before, event) == (before, None)


@pytest.mark.parametrize(
    "setup, event",
    [
        pytest.param([SessionEnd()], SessionStart("s-7f3a9c21-2"), id="start"),
        pytest.param([], SessionEnd(), id="end"),
        pytest.param([Request(A)], Grant(A), id="grant"),
        pytest.param([Request(A), Grant(A)], Revoke(A), id="revoke"),
        pytest.param([], ModeratorButton(), id="button"),
        pytest.param([], ScreenToggle(0), id="toggle"),
    ],
)
def test_진행자_조작을_받으면_사유가_없고_알린다(idle, setup, event):
    before, _ = run(idle, *setup)
    assert refusal(before, event) is None
    assert step(before, event)[1] is not None


@pytest.mark.parametrize("event", [Request(A), Cancel(A), Release(A, 1, Reason.SELF), Disconnect(A), Reconnect(A)])
def test_진행자_조작이_아닌_사건에는_거부_사유가_없다(event):
    assert refusal(Floor(MOD), event) is None


def test_모르는_이벤트는_오류(idle):
    with pytest.raises(TypeError):
        step(idle, "request")


# ---- 같은 이벤트가 두 번 와도 결과가 같다 (§5 끝 문단) ----


@pytest.mark.parametrize(
    "setup, event",
    [
        pytest.param([], Request(A), id="request"),
        pytest.param([Request(A)], Cancel(A), id="cancel"),
        pytest.param([Request(A), Grant(A)], Cancel(A), id="cancel-after-grant"),
        pytest.param([Request(A), Grant(A)], Release(A, 1, Reason.SELF), id="release"),
        pytest.param([ModeratorButton()], Release(MOD, 1, Reason.TIMEOUT), id="moderator-timeout"),
        pytest.param([Request(A)], Grant(A), id="grant"),
        pytest.param([Request(A), Grant(A)], Revoke(A), id="revoke"),
        pytest.param([Request(A)], Disconnect(A), id="disconnect-queued"),
        pytest.param([Request(A), Grant(A)], Disconnect(A), id="disconnect-speaker"),
        pytest.param([Disconnect(A)], Reconnect(A), id="reconnect"),
        pytest.param([SessionEnd()], SessionStart(SESSION), id="session-start"),
        pytest.param([Request(A), Grant(A)], SessionEnd(), id="session-end"),
    ],
)
def test_같은_이벤트_두_번이면_두_번째는_상태를_바꾸지_않는다(idle, setup, event):
    once, _ = run(idle, *setup, event)
    twice, notice = step(once, event)
    assert twice == once
    assert notice is None or notice.change == Change(Kind.RESYNC)


def test_승인_뒤_늦게_온_중복_요청은_대기열에_다시_넣지_않는다(idle):
    # 정한 것: 지금 발언자의 요청은 상태만 다시 알린다
    before, _ = run(idle, Request(A), Grant(A))
    floor, notice = step(before, Request(A))
    assert floor == before
    assert notice.change == Change(Kind.RESYNC)


# ---- 불변식: 아무 순서로 이벤트를 넣어도 깨지지 않는다 ----


def _random_event(rng, floor):
    # 세션 종료가 잦으면 회수·끼어들기까지 가지 못한다. 그래서 세션 시작·종료는 드물게 뽑는다
    if rng.random() < 0.02:
        return SessionEnd()
    if floor.session_id is None and rng.random() < 0.3:
        return SessionStart(SESSION)
    x = rng.choice([A, B, "ssafy-04"])
    return rng.choice(
        [
            Request(x),
            Request(x),
            Cancel(x),
            Release(x, floor.turn, rng.choice([Reason.SELF, Reason.TIMEOUT])),
            Release(x, floor.turn - 1, Reason.SELF),  # 늦게 온 반납
            Release(MOD, floor.turn, Reason.TIMEOUT),
            Grant(x),
            Grant(x),
            Revoke(x),
            ModeratorButton(),
            ScreenToggle(floor.turn),
            ScreenToggle(floor.turn - 1),  # 늦게 온 화면 토글
            Disconnect(x),
            Reconnect(x),
        ]
    )


def test_무작위_이벤트_3000개에도_불변식이_지켜진다():
    rng = random.Random(97)
    floor = Floor(MOD)
    for _ in range(3000):
        event = _random_event(rng, floor)
        reason = refusal(floor, event)
        floor, notice = step(floor, event)

        if isinstance(event, (Grant, Revoke, ModeratorButton, ScreenToggle, SessionStart, SessionEnd)):
            assert (reason is None) == (notice is not None)  # 진행자 조작은 거부 사유가 있을 때만 알리지 않는다

        assert len(set(floor.queue)) == len(floor.queue)  # 대기열에 같은 단말 둘 없음
        assert floor.speaker not in floor.queue  # 발언자는 대기열에 없음
        assert not set(floor.queue) & floor.disconnected  # 끊긴 단말은 대기열에 없음
        assert floor.speaker not in floor.disconnected  # 끊긴 단말은 발언하지 않음
        if floor.session_id is None:
            assert (floor.speaker, floor.queue) == (None, ())
        if notice is not None:  # 알림은 늘 바뀐 뒤 상태와 같다
            assert (notice.session_id, notice.speaker, notice.turn, notice.queue) == (
                floor.session_id,
                floor.speaker,
                floor.turn,
                floor.queue,
            )
