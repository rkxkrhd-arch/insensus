# 오인식 의심 단어 밑줄과 확인 후 전송 (S15P31E111-191, device_b.py 머리 "-191")
#
# mock suggester 로 보는 것  보류 · 고르기 · 터치 · 그대로 · 시간 초과 · 겹침 · 순서 · 끝내기
#                          정해졌다는 알림(suggest.done) · 보류 시간(holdSec) · touch 상한 (S15P31E111-201)
# 진짜 WebSocket 으로 보는 것  utterance 에 밑줄 칸이 실리고, suggest.* 가 A 로 안 간다 · suggest.done 모양
# A 까지 보는 것              보류해 둔 사이 본인 반납이면 나가고, 진행자 회수면 안 나간다
# 진짜 suggest() 로 보는 것   저장소 용어집으로 「트레인 → 크레인」 (ai 의존성이 있을 때만)
#
# ⚠️ CI 의 backend 시험 잡에는 numpy 가 없어 interp 를 못 들인다 (.gitlab-ci.yml test-backend).
#    그래서 동작은 mock suggester 로 보고, 진짜 suggest() 시험은 numpy 가 있을 때만 돈다.

import asyncio
import importlib.util
import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from contract.events import DeviceStatus, EndReason, MicOpen, Spoken
from control.device_link import DeviceLink
from control.floor import Kind
from control.node import FROM_B, STOP, Node, consume
from device.device_b import HOLD_S, DeviceB
from device.tests.test_device_b import Control, FakeAsr, MockSource, wait_until
from device.tests.test_screen_ws import ME as SCREEN_ME
from device.tests.test_screen_ws import serve, server, take
from device.tests.test_screen_ws import state as screen_state
from device.tests.test_screen_ws import view as screen_view
from tests.test_device_b_end_to_end import ME, FakeClient, state

BAD = "오늘 트레인 인양 작업 있습니다"
FIXED = "오늘 크레인 인양 작업 있습니다"
GOOD = "안전모 쓰고 들어오세요"
CANDS = ("크레인", "타워크레인", "포크레인")


@dataclass(frozen=True)
class Candidate:  # interp.asr.suggest.Candidate 와 같은 칸
    term: str
    distance: float


@dataclass(frozen=True)
class Suspect:  # interp.asr.suggest.Suspect 와 같은 칸
    start: int
    end: int
    heard: str
    candidates: tuple


TRAIN = Suspect(3, 6, "트레인", tuple(Candidate(t, 0.1) for t in CANDS))


class FakeSuggester:
    """「트레인」이 든 문장에만 밑줄을 준다. 불린 횟수를 센다."""

    def __init__(self, boom=False):
        self.calls = 0
        self._boom = boom

    def suggest(self, text):
        self.calls += 1
        if self._boom:
            raise RuntimeError("suggest 에서 예외")
        return [TRAIN] if "트레인" in text else []


class Screen:
    """화면 서버 자리. 받은 문장 · 밑줄 칸 · 정해졌다는 알림을 적는다.

    order 에는 둘을 받은 순서대로 적는다 - suggest.done 이 utterance 보다 먼저 오면 안 된다.
    """

    def __init__(self):
        self.lines = []
        self.holds = []
        self.done = []
        self.order = []
        self.locked = []  # spoken 을 부를 때 B 가 _out_lock 을 잡고 있었나
        self.lock = None  # make() 가 B 의 _out_lock 을 넣는다
        self.on = True  # 붙은 화면이 있나 (ScreenServer.attached)
        self.on_suggest = None

    def attached(self):
        return self.on

    def start(self, _to_control, on_suggest=None):
        self.on_suggest = on_suggest

    def handle(self, _event):
        pass

    def spoken(self, turn, lang, text, suspects=None, local_id=None, hold_s=None):
        self.lines.append((text, suspects, local_id))
        self.holds.append(hold_s)
        self.order.append(("utterance", local_id))
        self.locked.append(self.lock.locked() if self.lock is not None else None)

    def suggest_done(self, local_id, text, by):
        self.done.append((local_id, text, by))
        self.order.append(("done", local_id))

    def close(self):
        pass


def make(hold_s=3.0, *, suggester=None, picked=None):
    asr, source, ctl = FakeAsr(), MockSource(), Control()
    b = DeviceB(source, transcriber=asr, lang="ko", hold_s=hold_s, picked=picked,
                suggesters={"ko": suggester if suggester is not None else FakeSuggester()})
    b.screen = Screen()
    b.screen.lock = b._out_lock
    b.start(ctl)
    b.handle(MicOpen(1, 20.0))
    assert wait_until(lambda: source.running), "마이크가 안 열렸으면 아래가 아무것도 안 잰다"
    return b, asr, ctl


def texts(ctl):
    return [e.text for e in ctl.of(Spoken)]


def held_id(b):
    (text, suspects, local_id), = [line for line in b.screen.lines if line[1]]
    return local_id


def pick(term="크레인", start=3, end=6):
    return {"start": start, "end": end, "term": term}


# ---- 바로 보내기 · 보류 ----


def test_the_device_default_holds_five_seconds():
    """화면 덮개(S15P31E111-199)가 들어와 켰다. 3초는 단말에서 짧았다 (2026-11-09)."""
    assert HOLD_S == 5.0


def test_a_sentence_without_a_suspect_goes_at_once():
    b, asr, ctl = make()
    try:
        asr.say(GOOD)
        assert texts(ctl) == [GOOD]
        assert b.screen.lines[0][:2] == (GOOD, None), "밑줄 없는 문장에 밑줄 칸을 실었다"
    finally:
        b.close()


def test_a_sentence_with_a_suspect_is_held_and_shown_with_its_underline():
    b, asr, ctl = make()
    try:
        asr.say(BAD)
        assert texts(ctl) == [], "밑줄 문장을 바로 보냈다"
        text, suspects, local_id = b.screen.lines[0]
        assert (text, suspects) == (BAD, [TRAIN])
        assert isinstance(local_id, str) and local_id
    finally:
        b.close()


def test_the_held_sentence_carries_the_local_id_the_screen_saw():
    """화면이 고른 결과는 localId 로 문장을 가리킨다. 나간 Spoken 의 번호와 같아야 한다."""
    b, asr, ctl = make()
    try:
        asr.say(BAD)
        local_id = held_id(b)
        b.screen.on_suggest("suggest.keep", {"localId": local_id})
        assert [e.local_id for e in ctl.of(Spoken)] == [local_id]
    finally:
        b.close()


def test_a_held_sentence_goes_as_is_when_time_runs_out():
    b, asr, ctl = make(hold_s=0.2)
    try:
        asr.say(BAD)
        assert texts(ctl) == []
        assert wait_until(lambda: ctl.of(Spoken), 2.0)
        assert texts(ctl) == [BAD]
    finally:
        b.close()


def test_hold_zero_turns_the_whole_thing_off():
    """suggest() 도 안 부르고 화면에 밑줄도 안 싣는다. 지금 단말이 이 판이다."""
    suggester = FakeSuggester()
    b, asr, ctl = make(hold_s=0, suggester=suggester)
    try:
        asr.say(BAD)
        assert texts(ctl) == [BAD]
        assert suggester.calls == 0
        assert b.screen.lines[0][1] is None
    finally:
        b.close()


def test_no_suggester_means_no_hold():
    asr, source, ctl = FakeAsr(), MockSource(), Control()
    b = DeviceB(source, transcriber=asr, lang="ko", hold_s=3.0)
    b.screen = Screen()
    b.start(ctl)
    b.handle(MicOpen(1, 20.0))
    assert wait_until(lambda: source.running)
    try:
        asr.say(BAD)
        assert texts(ctl) == [BAD]
    finally:
        b.close()


def test_a_suggester_that_raises_does_not_lose_the_sentence(caplog):
    b, asr, ctl = make(suggester=FakeSuggester(boom=True))
    try:
        asr.say(BAD)
        asr.say(GOOD)
        assert texts(ctl) == [BAD, GOOD]
        assert sum("의심 단어를 찾다 예외가 발생했다" in r.getMessage() for r in caplog.records) == 1, \
            "문장마다 쌓이면 안 된다 (LogGate)"
    finally:
        b.close()


# ---- 화면 명령 셋 ----


def test_a_pick_sends_the_fixed_sentence_and_hands_the_pick_over():
    got = []
    b, asr, ctl = make(picked=lambda *pick_args: got.append(pick_args))
    try:
        asr.say(BAD)
        b.screen.on_suggest("suggest.pick", {"localId": held_id(b), **pick()})
        assert texts(ctl) == [FIXED]
        assert got == [("트레인", "크레인", "ko")]  # (들은 말, 고른 용어, 언어)
    finally:
        b.close()


def test_keep_sends_the_original_at_once():
    got = []
    b, asr, ctl = make(picked=lambda *pick_args: got.append(pick_args))
    try:
        asr.say(BAD)
        b.screen.on_suggest("suggest.keep", {"localId": held_id(b)})
        assert texts(ctl) == [BAD]
        assert got == [], "고르지 않았는데 넘겼다"
    finally:
        b.close()


def test_a_touch_starts_the_clock_again():
    b, asr, ctl = make(hold_s=0.4)
    try:
        asr.say(BAD)
        local_id = held_id(b)
        time.sleep(0.25)
        b.screen.on_suggest("suggest.touch", {"localId": local_id})
        time.sleep(0.25)  # 처음부터 0.5초. 타이머를 다시 안 걸었으면 이미 나갔다
        assert texts(ctl) == [], "터치가 타이머를 다시 걸지 않았다"
        assert wait_until(lambda: ctl.of(Spoken), 2.0)
        assert texts(ctl) == [BAD]
    finally:
        b.close()


@pytest.mark.parametrize("bad", [
    pick(term="트레일러"),           # 그 자리의 후보가 아니다
    pick(start=0, end=2),           # 밑줄 자리가 아니다
    pick(start=True, end=6),        # true 가 1 로 통과하면 안 된다
    pick(start="3", end="6"),
    {"term": "크레인"},              # 자리가 없다
])
def test_a_pick_that_does_not_match_the_underline_is_dropped(bad, caplog):
    got = []
    b, asr, ctl = make(hold_s=0.3, picked=lambda *pick_args: got.append(pick_args))
    try:
        asr.say(BAD)
        b.screen.on_suggest("suggest.pick", {"localId": held_id(b), **bad})
        assert texts(ctl) == [], "틀린 고르기로 보냈다"
        assert any("밑줄과 맞지 않아" in r.getMessage() for r in caplog.records)
        assert wait_until(lambda: ctl.of(Spoken), 2.0)
        assert texts(ctl) == [BAD], "틀린 고르기 뒤에는 타이머가 원래 문장을 보내야 한다"
        assert got == []
    finally:
        b.close()


def test_a_command_for_a_sentence_already_sent_is_dropped():
    b, asr, ctl = make()
    try:
        asr.say(BAD)
        local_id = held_id(b)
        b.screen.on_suggest("suggest.keep", {"localId": local_id})
        b.screen.on_suggest("suggest.pick", {"localId": local_id, **pick()})
        b.screen.on_suggest("suggest.touch", {"localId": local_id})
        b.screen.on_suggest("suggest.keep", {"localId": "모르는 번호"})
        assert texts(ctl) == [BAD]
    finally:
        b.close()


def test_a_command_that_raises_does_not_drop_the_screen(caplog):
    """B 쪽에서 예외가 나도 화면 연결은 산다. 뒤의 명령이 그대로 A 로 간다."""
    srv = server(role="participant")

    def boom(_kind, _payload):
        raise RuntimeError("밑줄 명령에서 예외")

    async def scenario(run, session):
        run.server.start(run.sent.append, boom)
        async with await run.open(session) as ws:
            await take(ws)
            await ws.send_json({"type": "suggest.keep", "v": 3, "payload": {"localId": "lid-1"}})
            await ws.send_json({"type": "floor.request", "v": 3, "payload": {}})
            assert await asyncio.to_thread(wait_until, lambda: run.sent, 2.0), "화면이 끊겨 뒤 명령이 안 갔다"
            return list(run.sent)

    assert len(serve(srv, scenario)) == 1
    assert any("밑줄 명령을 처리하다 예외가 발생했다" in r.getMessage() for r in caplog.records)


def test_a_picked_callback_that_raises_does_not_undo_the_send(caplog):
    def boom(*_args):
        raise RuntimeError("넘기다 예외")

    b, asr, ctl = make(picked=boom)
    try:
        asr.say(BAD)
        b.screen.on_suggest("suggest.pick", {"localId": held_id(b), **pick()})
        assert texts(ctl) == [FIXED]
        assert any("고른 후보를 넘기다 예외가 발생했다" in r.getMessage() for r in caplog.records)
    finally:
        b.close()


def test_a_pick_racing_the_clock_sends_once():
    """선택과 시간 초과가 겹쳐도 한 번만 간다. 겹치는 창이 좁아 여러 번 돌린다.

    고르는 시각을 0 ~ 12 ms 로 밀어 타이머(5 ms) 앞뒤에 고루 놓는다.
    ⚠️ 처음에는 바로 골랐는데 60회 × 3번 모두 고르기가 이겨, **겹침을 한 번도 안 만든** 시험이었다.
       그래서 양쪽이 다 이겼는지까지 본다 - 한쪽이 0 이면 이 시험은 아무것도 안 잰 것이다.
    """
    winners = {BAD: 0, FIXED: 0}
    for i in range(60):
        b, asr, ctl = make(hold_s=0.005)
        try:
            asr.say(BAD)
            local_id = held_id(b)
            time.sleep((i % 13) * 0.001)
            b.screen.on_suggest("suggest.pick", {"localId": local_id, **pick()})
            assert wait_until(lambda: ctl.of(Spoken), 2.0)
            time.sleep(0.02)  # 진 쪽이 뒤늦게 보내는지 본다
            sent = texts(ctl)
            assert len(sent) == 1, f"두 번 보냈다: {sent}"
            by = {BAD: "timeout", FIXED: "pick"}[sent[0]]
            assert b.screen.done == [(local_id, sent[0], by)], f"알림이 한 번이 아니거나 글이 다르다: {b.screen.done}"
            winners[sent[0]] += 1
        finally:
            b.close()
    assert winners[BAD] and winners[FIXED], f"한쪽만 이겼다 - 겹침을 못 만들었다: {winners}"


# ---- 정해졌다는 알림 · 보류 시간 · touch 상한 (S15P31E111-201, device_b.py 머리 "-201") ----


def release_by(kind, b):
    """kind 로 보류를 푼다. 끝내기는 b 를 닫는다."""
    if kind == "pick":
        b.screen.on_suggest("suggest.pick", {"localId": held_id(b), **pick()})
    elif kind == "keep":
        b.screen.on_suggest("suggest.keep", {"localId": held_id(b)})
    elif kind == "end":
        b.close()
    # timeout 은 기다린다


@pytest.mark.parametrize("kind, text", [("pick", FIXED), ("keep", BAD), ("timeout", BAD), ("end", BAD)])
def test_each_way_out_tells_the_screen_once_with_the_text_that_goes(kind, text):
    """B 가 넷 다 낸다. ⚠️ end 는 진짜 화면 서버에서는 버려진다 - close 가 화면부터 닫는다
    (아래 test_done_after_the_screen_server_closed_is_dropped_quietly). 여기는 B 가 내는 것까지만 본다."""
    b, asr, ctl = make(hold_s=0.2)
    try:
        asr.say(BAD)
        local_id = held_id(b)
        release_by(kind, b)
        assert wait_until(lambda: ctl.of(Spoken), 2.0)
        time.sleep(0.3)  # 타이머가 뒤늦게 한 번 더 알리는지 본다
        assert b.screen.done == [(local_id, text, kind)]
        assert texts(ctl) == [text], "알린 글과 상대에게 나간 글이 다르다"
        assert b.screen.order == [("utterance", local_id), ("done", local_id)]
    finally:
        b.close()


def test_the_screen_hears_of_a_sentence_while_b_still_holds_the_lock():
    """락 밖에서 부르면 그 사이에 끝내기 · 타이머가 _release 를 돌아 suggest.done 이 utterance 를 앞지를 수
    있다 (device_b.py 머리 "-201"). 그 틈은 좁아 시험으로 못 만들어서, 락을 잡고 불렀는지를 본다."""
    b, asr, ctl = make()
    try:
        asr.say(GOOD)
        asr.say(BAD)
        assert b.screen.locked == [True, True]
    finally:
        b.close()


def test_the_held_line_carries_the_hold_time_and_a_clean_one_does_not():
    b, asr, ctl = make(hold_s=3.0)
    try:
        asr.say(GOOD)
        asr.say(BAD)
        assert b.screen.holds == [None, 3.0]
        b.screen.on_suggest("suggest.keep", {"localId": held_id(b)})
        assert [d[0] for d in b.screen.done] == [held_id(b)], "밑줄 없는 문장에도 알렸다"
    finally:
        b.close()


def test_no_attached_screen_means_no_hold():
    """고를 사람이 없는데 붙잡으면 그 문장과 뒤 문장이 늦을 뿐이다."""
    b, asr, ctl = make()
    b.screen.on = False
    try:
        asr.say(BAD)
        assert texts(ctl) == [BAD], "붙은 화면이 없는데 보류했다"
        assert b.screen.lines == [(BAD, None, b.screen.lines[0][2])] and b.screen.holds == [None]
        b.screen.on = True  # 대조군: 붙으면 보류한다
        asr.say(BAD)
        assert texts(ctl) == [BAD]
    finally:
        b.close()


def test_the_screen_server_reports_attached_only_while_a_screen_is_on():
    srv = server(role="participant")
    assert not srv.attached(), "start() 전인데 붙었다고 했다"

    async def scenario(run, session):
        run.server.start(run.sent.append, lambda _kind, _payload: None)
        before = run.server.attached()
        async with await run.open(session) as ws:
            await take(ws)
            during = run.server.attached()
        assert await asyncio.to_thread(wait_until, lambda: not run.server.attached(), 2.0)
        return before, during

    assert serve(srv, scenario) == (False, True)


def test_with_the_feature_off_the_screen_gets_neither():
    b, asr, ctl = make(hold_s=0)
    try:
        asr.say(BAD)
        assert texts(ctl) == [BAD]
        assert b.screen.holds == [None]
        assert b.screen.done == []
    finally:
        b.close()
    assert b.screen.done == [], "꺼져 있는데 끝내면서 알렸다"


def test_a_pick_behind_a_held_sentence_is_told_at_once_and_sent_later():
    """알림은 정해진 때, Spoken 은 앞 문장이 풀린 뒤."""
    b, asr, ctl = make()
    try:
        asr.say(BAD)
        asr.say("다음 트레인도 옵니다")
        first, second = [line[2] for line in b.screen.lines]
        b.screen.on_suggest("suggest.pick", {"localId": second, **pick(start=3, end=6)})
        assert b.screen.done == [(second, "다음 크레인도 옵니다", "pick")]
        assert texts(ctl) == [], "뒤의 문장이 앞의 보류 문장을 앞질렀다"
        b.screen.on_suggest("suggest.keep", {"localId": first})
        assert texts(ctl) == [BAD, "다음 크레인도 옵니다"]
        assert b.screen.done[1] == (first, BAD, "keep")
    finally:
        b.close()


def test_a_second_touch_does_not_stretch_the_clock_again(caplog):
    """첫 touch(1.0초)는 3.0초로 늘리고, 두 번째(2.4초)가 먹었으면 4.4초까지 늘었다. 가르는 선은 3.7초다.

    여유를 0.6초 넘게 둔다 - 붐비는 CI · 단말에서 sleep 이 늦게 깨도 안 흔들리게 (2회차 리뷰)."""
    b, asr, ctl = make(hold_s=2.0)
    try:
        with caplog.at_level(logging.INFO, logger="device.device_b"):
            asr.say(BAD)
            started = time.monotonic()
            local_id = held_id(b)
            time.sleep(1.0)
            b.screen.on_suggest("suggest.touch", {"localId": local_id})
            time.sleep(1.4)
            assert texts(ctl) == [], "첫 touch 가 타이머를 다시 걸지 않았다 - 아래가 아무것도 안 잰다"
            b.screen.on_suggest("suggest.touch", {"localId": local_id})
            assert wait_until(lambda: ctl.of(Spoken), 4.0)
            took = time.monotonic() - started
        assert took < 3.7, f"두 번째 touch 가 타이머를 또 늘렸다 ({took:.2f}초)"
        assert b.screen.done == [(local_id, BAD, "timeout")]
        logs = [r.getMessage() for r in caplog.records]
        assert len([m for m in logs if "touch 를 받았다" in m]) == 1
        assert len([m for m in logs if "두 번째 touch" in m]) == 1
    finally:
        b.close()


def test_a_screen_that_raises_on_done_does_not_keep_the_sentence(caplog):
    b, asr, ctl = make()

    def boom(*_args):
        raise RuntimeError("알림에서 예외")

    b.screen.suggest_done = boom
    try:
        asr.say(BAD)
        b.screen.on_suggest("suggest.keep", {"localId": held_id(b)})
        assert texts(ctl) == [BAD]
        assert [r for r in caplog.records if "suggest.done 을 화면에 넘기다" in r.getMessage()]
    finally:
        b.close()


# ---- 순서 ----


def test_a_clean_sentence_waits_behind_a_held_one():
    """앞질러 나가면 상대는 순서가 뒤집힌 말을 듣는다."""
    b, asr, ctl = make()
    try:
        asr.say(BAD)
        asr.say(GOOD)
        assert texts(ctl) == [], "보류 문장 뒤의 문장이 앞질러 나갔다"
        assert [line[0] for line in b.screen.lines] == [BAD, GOOD], "화면에는 바로 떠야 한다"
        b.screen.on_suggest("suggest.pick", {"localId": held_id(b), **pick()})
        assert texts(ctl) == [FIXED, GOOD]
    finally:
        b.close()


def test_a_later_held_sentence_released_first_still_waits_its_turn():
    b, asr, ctl = make()
    try:
        asr.say(BAD)
        asr.say("다음 트레인도 옵니다")
        first, second = [line[2] for line in b.screen.lines]
        b.screen.on_suggest("suggest.keep", {"localId": second})
        assert texts(ctl) == [], "뒤의 문장이 앞의 보류 문장을 앞질렀다"
        b.screen.on_suggest("suggest.keep", {"localId": first})
        assert texts(ctl) == [BAD, "다음 트레인도 옵니다"]
    finally:
        b.close()


# ---- 끝내기 ----


def test_close_sends_held_sentences_as_is_and_in_order():
    """버리면 그 뒤에 오는 늦은 문장만 나가 앞 말이 빠진다. 보낼지는 A 가 가린다."""
    b, asr, ctl = make(hold_s=0.2)
    asr.say(BAD)
    asr.say(GOOD)
    b.close()
    assert texts(ctl) == [BAD, GOOD]
    time.sleep(0.4)  # 타이머가 살아 있었으면 지금쯤 한 번 더 보냈다
    assert texts(ctl) == [BAD, GOOD]


def test_a_late_sentence_after_close_comes_after_the_held_one():
    """끝내며 asr.stop() 이 내는 늦은 문장(D-32)이 보류 문장을 앞지르면 안 된다."""
    asr, source, ctl = FakeAsr(say_on_stop=[GOOD]), MockSource(), Control()
    b = DeviceB(source, transcriber=asr, lang="ko", hold_s=3.0, suggesters={"ko": FakeSuggester()})
    b.screen = Screen()
    b.start(ctl)
    b.handle(MicOpen(1, 20.0))
    assert wait_until(lambda: source.running)
    asr.say(BAD)
    b.close()
    assert texts(ctl) == [BAD, GOOD]


def test_no_timer_thread_is_left_after_close():
    b, asr, _ctl = make(hold_s=5.0)
    asr.say(BAD)
    b.close()
    assert wait_until(lambda: not [t for t in threading.enumerate() if t.name == "suggest-hold"], 2.0)


# ---- 진짜 WebSocket: 밑줄 칸이 실리고, 밑줄 명령은 A 로 안 간다 ----


def test_the_screen_gets_the_underline_and_the_commands_stay_in_b():
    srv = server(role="participant")
    seen = []

    async def scenario(run, session):
        run.server.start(run.sent.append, lambda kind, payload: seen.append((kind, payload)))
        async with await run.open(session) as ws:
            await take(ws)  # 붙자마자 오는 첫 장
            run.server.spoken(1, "ko", BAD, [TRAIN], "lid-1")
            run.server.spoken(1, "ko", GOOD)
            lines = []
            while len(lines) < 2:
                lines += [m["payload"] for m in await take(ws) if m["type"] == "utterance"]
            for kind, payload in [("suggest.pick", {"localId": "lid-1", **pick()}),
                                  ("suggest.touch", {"localId": "lid-1"}),
                                  ("suggest.keep", {"localId": "lid-1"}),
                                  ("suggest.keep", {"localId": 7}),  # 모양이 틀렸다 - 버린다
                                  ("suggest.touch", None)]:
                await ws.send_json({"type": kind, "v": 3, "payload": payload})
            await ws.send_json({"type": "floor.request", "v": 3, "payload": {}})  # 비교군: A 로 가는 명령
            assert await asyncio.to_thread(wait_until, lambda: run.sent, 2.0)
            return lines, list(run.sent)

    lines, to_a = serve(srv, scenario)
    held, clean = lines
    assert held["localId"] == "lid-1"
    assert held["suspects"] == [{"start": 3, "end": 6, "heard": "트레인", "cands": list(CANDS)}]
    assert "suspects" not in clean and "localId" not in clean, "밑줄 없는 문장에 칸을 실었다"
    assert [kind for kind, _ in seen] == ["suggest.pick", "suggest.touch", "suggest.keep"]
    assert len(to_a) == 1, f"밑줄 명령이 A 로 갔다: {to_a}"


def test_the_screen_gets_the_hold_time_and_the_done_message():
    srv = server(role="participant")

    async def scenario(run, session):
        run.server.start(run.sent.append, lambda _kind, _payload: None)
        async with await run.open(session) as ws:
            await take(ws)  # 붙자마자 오는 첫 장
            run.server.spoken(1, "ko", BAD, [TRAIN], "lid-1", 5.0)
            run.server.spoken(1, "ko", GOOD)
            for by, text in [("pick", FIXED), ("keep", BAD), ("timeout", BAD)]:
                run.server.suggest_done(f"lid-{by}", text, by)
            got = []
            while len([m for m in got if m["type"] == "suggest.done"]) < 3:
                got += [m for m in await take(ws) if m["type"] in ("utterance", "suggest.done")]
            return got

    got = serve(srv, scenario)
    held, clean = [m["payload"] for m in got if m["type"] == "utterance"]
    assert held["holdSec"] == 5.0
    assert "holdSec" not in clean, "밑줄 없는 문장에 보류 시간을 실었다"
    assert [m["payload"] for m in got if m["type"] == "suggest.done"] == [
        {"localId": "lid-pick", "text": FIXED, "by": "pick"},
        {"localId": "lid-keep", "text": BAD, "by": "keep"},
        {"localId": "lid-timeout", "text": BAD, "by": "timeout"},
    ]


def test_a_pick_fixes_the_live_text_on_the_speaking_screen():
    """안 고치면 1초마다 미는 발언권 상태가 말하는 화면에 고르기 전 글을 다시 그린다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(4, 10.0), screen_state(DeviceStatus.SPEAKING),
                     screen_view(session_id="s-1", speaker=SCREEN_ME, turn=4))
            await take(ws, 2)  # 연결 상태 · 발언권 상태
            run.server.spoken(4, "ko", GOOD)
            run.server.spoken(4, "ko", BAD, [TRAIN], "lid-1", 5.0)
            await take(ws, 4)  # utterance · 발언권 상태 두 번씩
            run.server.suggest_done("lid-1", FIXED, "pick")
            run.server.suggest_done("lid-old", "지난 발언의 글", "timeout")  # 이번 발언의 문장이 아니다 - 지나간다
            return await take(ws, 3)

    got = serve(server(role="participant", silence=1.0), scenario)
    assert [body["type"] for body in got] == ["suggest.done", "floor.state.participant", "suggest.done"]
    assert got[1]["payload"]["recognizedText"] == f"{GOOD} {FIXED}"


def test_done_after_the_screen_server_closed_is_dropped_quietly():
    """끝내기(by=end)는 화면을 닫은 뒤에 온다 (device_b.py _close_threads). 예외 없이 버린다."""
    srv = server(role="participant")
    srv.suggest_done("lid-1", BAD, "end")  # start() 전
    srv.close()
    srv.suggest_done("lid-1", BAD, "end")  # close() 뒤


# ---- A 까지: 보류해 둔 사이 발언이 끝나면 ----


def run_with_a(end_kind, end_reason, hold_s=0.3):
    """보류해 둔 사이 발언이 끝난다. 타이머가 보낸 뒤 A 가 MQTT 로 낸 문장을 돌려준다."""
    asr, source, client = FakeAsr(), MockSource(), FakeClient()
    b = DeviceB(source, transcriber=asr, lang="ko", suggesters={"ko": FakeSuggester()}, hold_s=hold_s)
    b.screen = Screen()  # 붙은 화면이 있어야 보류한다 (ScreenServer.attached)
    node = Node(ME)

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(item):
            loop.call_soon_threadsafe(inbox.put_nowait, item)

        link = DeviceLink(node, b, 20.0)
        link.start(lambda event: put((FROM_B, event)))

        def outside():
            put(state(1, kind=Kind.SESSION_START))
            put(state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME))
            assert wait_until(lambda: source.running)
            asr.say(BAD)  # 밑줄 문장 - 보류한다
            put(state(3, turn=1, kind=end_kind, device=ME, reason=end_reason))  # 보류한 사이 발언이 끝난다
            time.sleep(hold_s + 0.5)  # 타이머가 보낼 때까지
            put((STOP, None))

        thread = threading.Thread(target=outside)
        thread.start()
        try:
            await asyncio.wait_for(consume(inbox, node, client, link), timeout=10)
        finally:
            thread.join()
            link.close()

    asyncio.run(scenario())
    return [m.get("text") for _topic, m in client.published if "text" in m]


def test_a_held_sentence_still_goes_out_after_the_speaker_releases():
    assert run_with_a(Kind.RELEASE, EndReason.SELF) == [BAD]


def test_a_held_sentence_is_dropped_after_the_moderator_revokes():
    """A 의 지금 규칙 그대로다 (control/device_link.py KEPT). B 는 안 가린다."""
    assert run_with_a(Kind.REVOKE, EndReason.MODERATOR) == []


# ---- 진짜 suggest() 와 저장소 용어집 ----

needs_interp = pytest.mark.skipif(importlib.util.find_spec("numpy") is None,
                                  reason="numpy 없음 - interp 를 못 들인다 (CI backend 잡)")


def real_suggester():
    from device.asr_in import use_interp

    use_interp()
    from interp.asr.suggest import load_suggester

    glossary = Path(__file__).resolve().parents[3] / "ai" / "glossary" / "glossary.yaml"
    return load_suggester("ko", [glossary])


@needs_interp
def test_the_real_suggester_underlines_the_agenda_example():
    suggester = real_suggester()
    (spot,) = suggester.suggest(BAD)
    assert (spot.start, spot.end, spot.heard) == (3, 6, "트레인")
    assert [c.term for c in spot.candidates] == list(CANDS)
    assert suggester.suggest(GOOD) == []


@needs_interp
def test_a_pick_from_the_real_suggester_fixes_the_sentence():
    got = []
    b, asr, ctl = make(suggester=real_suggester(), picked=lambda *pick_args: got.append(pick_args))
    try:
        asr.say(GOOD)
        asr.say(BAD)
        b.screen.on_suggest("suggest.pick", {"localId": held_id(b), **pick()})
        assert texts(ctl) == [GOOD, FIXED]
        assert got == [("트레인", "크레인", "ko")]
    finally:
        b.close()
