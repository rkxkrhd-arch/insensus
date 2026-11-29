# test_device_b_trace.py: 진짜 B 경로의 계측 줄 (S15P31E111-183)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/device/tests/test_device_b_trace.py -q
#
# 장치 스레드 대신 시험이 sink.pull() 을 부른다. 그래서 첫 소리·재생 끝의 순서가 타이밍에 안 흔들린다.
# 시험 이름은 영어로 쓴다 (2026-11-03 결정).

import io
import json
import logging
import threading
import time
from types import SimpleNamespace

import pytest

from contract.eventlog import EventLog
from contract.events import MicClose, MicOpen, EndReason, Play, SessionEnded, SessionStarted, Spoken, StopPlay
from device import device_b
from device.audio_in import BLOCK_BYTES
from device.device_b import DeviceB

WAIT_S = 3.0
SESSION = "s-1"
ME = "ssafy-02"
PEER = "ssafy-03"
UTT = f"{SESSION}/4/{PEER}/2"
SECRET = "안전모를 쓰세요"


def wait_until(predicate, timeout=WAIT_S):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.002)
    return predicate()


class Source:
    """마이크 자리. 시험이 push() 로 블록을 민다."""

    fell_back_to_default = False
    device_name = "mock"

    def start(self, on_block):
        self.on_block = on_block

    def stop(self):
        self.on_block = None

    def push(self, n):
        for _ in range(n):
            self.on_block(b"\0" * BLOCK_BYTES)


class Asr:
    name = "mock"

    def load(self):
        pass

    def start(self, lang, on_utterance):
        self.on = on_utterance

    def feed(self, pcm):
        pass

    def stop(self):
        pass

    def say(self, text, end_s):
        self.on(SimpleNamespace(text=text, lang="ko", speech_end_s=end_s))


class Mt:
    name = "mock-mt"
    is_ready = False

    def __init__(self, fail=False, pieces=("Wear ", "it.")):
        self.fail = fail
        self.pieces = pieces

    def load(self):
        self.is_ready = True

    def cancel(self):
        pass

    def translate(self, text, src, tgt, glossary):
        if self.fail:
            raise RuntimeError(f"못 옮겼다: {text}")
        yield from self.pieces


class Tts:
    name = "mock-tts"
    samplerate = 24_000
    is_ready = False

    def __init__(self):
        self.gate = threading.Event()
        self.gate.set()

    def load(self):
        self.is_ready = True

    def cancel(self):
        pass

    def synthesize(self, clause, lang):
        self.gate.wait(WAIT_S)
        yield b"\x01\x00" * 100


class Sink:
    device_name = "mock"
    fell_back_to_default = False
    stalled_s = 0.0  # 콜백이 멎은 지 몇 초 (-204). 시험이 올리면 죽은 출력이다

    def __init__(self, samplerate, fail=False):
        self.samplerate = samplerate
        self.fail = fail

    def open(self, pull):
        if self.fail:
            raise OSError("안 열린다")
        self.pull = pull
        self.stalled_s = 0.0  # 새 스트림이다

    def close(self):
        pass


def split(text):
    return [text] if text.strip() else []  # interp.tts.split_clauses 처럼 빈 글은 구가 없다


class Rig:
    def __init__(self, *, keep_text=False, log=True, mt=None, sink_fails=False, play=True, fill_first=True):
        self.out = io.StringIO()
        self.spoken = []
        self.source, self.asr = Source(), Asr()
        self.tts, self.mt = Tts(), mt or Mt()
        self.sinks = []

        def make_sink(rate):
            self.sinks.append(Sink(rate, sink_fails))
            return self.sinks[-1]

        models = dict(mt=self.mt, tts=self.tts, split=split, sink=make_sink) if play else {}
        event_log = EventLog(ME, self.out, keep_text=keep_text) if log else None
        self.b = DeviceB(self.source, transcriber=self.asr, lang="ko", device_no=ME, role="participant",
                         log=event_log, fill_first=fill_first, **models)
        self.b.start(self.spoken.append)
        self.b.handle(SessionStarted(SESSION))
        if play and not sink_fails:
            assert wait_until(lambda: self.b._ear is not None)

    def lines(self):
        return [json.loads(x) for x in self.out.getvalue().splitlines()]

    def stages(self, utt=None):
        return [x["stage"] for x in self.lines() if utt is None or x["utt"] == utt]

    def line(self, stage):
        [found] = [x for x in self.lines() if x["stage"] == stage]
        return found

    def wait_stage(self, stage):
        assert wait_until(lambda: stage in self.stages()), f"{stage} 줄이 없다: {self.stages()}"

    def open_mic(self, turn=3):
        self.b.handle(MicOpen(turn, 60.0))
        assert wait_until(lambda: self.b._mic.is_open and self.source.on_block is not None)

    def play(self, *, index=2, translate=True, turn=4):
        self.b.handle(Play(PEER, turn, index, "en", SECRET, translate, None))

    def drain(self):
        self.sinks[0].pull(1 << 20)


@pytest.fixture
def rig():
    made = []

    def make(**kw):
        made.append(Rig(**kw))
        return made[-1]

    yield make
    for r in made:
        r.b.close()


# ---- 꺼져 있을 때 ----------------------------------------------------------


def test_without_a_log_no_line_and_no_extra_thread(rig):
    r = rig(log=False)
    r.open_mic()
    r.source.push(10)
    r.asr.say(SECRET, 0.1)
    r.play(translate=False)
    assert wait_until(lambda: not r.b._plays)
    r.drain()
    assert r.out.getvalue() == ""
    assert r.b._heard_thread is None
    assert r.b._ear._marks == type(r.b._ear._marks)(), "꺼져 있으면 표시도 안 쌓인다"


def test_without_a_log_the_spoken_event_is_the_same(rig):
    r = rig(log=False)
    r.open_mic()
    r.asr.say(SECRET, 0.1)
    assert wait_until(lambda: r.spoken)
    [spoken] = r.spoken
    assert isinstance(spoken, Spoken) and (spoken.turn, spoken.text) == (3, SECRET)


# ---- 말하는 단말 ------------------------------------------------------------


def test_speech_end_is_the_vad_end_moved_onto_this_clock(rig):
    r = rig()
    r.open_mic()
    r.source.push(100)  # 2.0초를 넣었다
    _, last_block_ns = r.b._last_block
    r.asr.say(SECRET, 1.5)  # 말소리는 1.5초 자리에서 끝났다 = 마지막 블록보다 0.5초 앞
    assert wait_until(lambda: "asr_done" in r.stages())

    end, done = r.line("speech_end"), r.line("asr_done")
    assert end["mono_ns"] == last_block_ns - 500_000_000
    assert (end["session"], end["turn"]) == (SESSION, 3)
    assert done["mono_ns"] > end["mono_ns"]
    assert done["extra"]["stt_ms"] == pytest.approx((done["mono_ns"] - end["mono_ns"]) / 1e6, abs=5)


def test_speech_end_asr_done_and_spoken_share_the_local_id(rig):
    r = rig()
    r.open_mic()
    r.source.push(100)
    r.asr.say(SECRET, 1.5)
    assert wait_until(lambda: r.spoken)
    [spoken] = r.spoken
    assert r.line("speech_end")["local_id"] == r.line("asr_done")["local_id"] == spoken.local_id


def test_no_speech_end_line_when_the_engine_does_not_know(rig):
    r = rig()
    r.open_mic()
    r.asr.say(SECRET, None)
    r.wait_stage("asr_done")
    assert "speech_end" not in r.stages()
    assert r.line("asr_done")["extra"].get("stt_ms") is None


def test_the_text_is_only_a_length_by_default(rig):
    r = rig()
    r.open_mic()
    r.asr.say(SECRET, 0.0)
    r.wait_stage("asr_done")
    assert SECRET not in r.out.getvalue()
    assert r.line("asr_done")["extra"]["chars"] == len(SECRET)


def test_keep_text_writes_the_text(rig):
    r = rig(keep_text=True)
    r.open_mic()
    r.asr.say(SECRET, 0.0)
    r.wait_stage("asr_done")
    assert r.line("asr_done")["extra"]["text"] == SECRET


def test_mic_open_and_close_lines_carry_session_turn_and_reason(rig):
    r = rig()
    r.open_mic(turn=7)
    r.wait_stage("mic_open")
    r.source.push(5)
    r.b.handle(MicClose(EndReason.SELF))
    r.wait_stage("mic_close")
    opened, closed = r.line("mic_open"), r.line("mic_close")
    assert (opened["session"], opened["turn"]) == (SESSION, 7)
    assert isinstance(opened["extra"]["open_ms"], float)
    assert (closed["session"], closed["turn"]) == (SESSION, 7)
    assert closed["extra"]["reason"] == "self" and closed["extra"]["blocks"] == 5


def test_a_late_sentence_keeps_the_session_of_its_opening(rig):
    """D-32: 마이크를 닫은 뒤 온 문장. 세션이 끝난 뒤에 와도 그 개방의 세션으로 적는다."""
    r = rig()
    r.open_mic()
    r.b.handle(SessionEnded(SESSION))
    r.asr.say(SECRET, 0.0)
    r.wait_stage("asr_done")
    assert r.line("asr_done")["session"] == SESSION


# ---- 듣는 단말 --------------------------------------------------------------


def test_a_translated_play_writes_every_stage_with_one_key(rig):
    r = rig()
    r.play()
    r.wait_stage("tts_first_audio")
    r.wait_stage("mt_done")
    assert "play_start" not in r.stages(), "통에 넣었을 뿐이다. 장치로 아직 안 갔다"
    r.drain()
    r.wait_stage("play_done")
    assert r.stages(UTT) == ["play_cmd", "screen_push", "mt_start", "mt_first_fragment", "mt_done", "tts_first_in",
                             "tts_first_audio", "play_start", "play_done"]
    assert all((x["session"], x["turn"]) == (SESSION, 4) for x in r.lines() if x["utt"] == UTT)


def test_an_untranslated_play_has_no_mt_lines(rig):
    r = rig()
    r.play(translate=False)
    r.wait_stage("tts_first_audio")
    r.drain()
    r.wait_stage("play_done")
    assert r.stages(UTT) == ["play_cmd", "screen_push", "mt_start", "tts_first_in", "tts_first_audio", "play_start", "play_done"]
    assert r.line("play_cmd")["extra"] == {"translate": False}


def test_play_start_and_done_are_stamped_when_the_device_took_the_sound(rig):
    r = rig()
    r.play(translate=False)
    r.wait_stage("tts_first_audio")
    time.sleep(0.05)  # 합성 뒤 장치가 꺼내 갈 때까지 뜸을 둔다
    before = time.monotonic_ns()
    r.drain()
    r.wait_stage("play_done")
    assert r.line("play_start")["mono_ns"] >= before, "합성 시각이 아니라 장치가 꺼내 간 시각이어야 한다"
    assert r.line("play_start")["extra"]["from_cmd_ms"] >= 50
    done = r.line("play_done")["extra"]
    assert done["clauses"] == 1 and done["audio_s"] == pytest.approx(100 / 24_000, abs=1e-3) and done["starved"] == 0


def test_the_second_utterance_starts_after_the_first_left_the_tub(rig):
    """이어 말할 때. 앞 발화의 소리가 통에 남아 있으면 뒤 발화의 첫 소리가 아니다."""
    r = rig()
    r.play(index=1, translate=False)
    r.play(index=2, translate=False)
    assert wait_until(lambda: r.stages().count("tts_first_audio") == 2)
    assert wait_until(lambda: not r.b._plays and r.b._ear.queued_bytes == 400)
    r.sinks[0].pull(200)  # 앞 발화 200바이트만 나갔다
    assert wait_until(lambda: "play_done" in r.stages(f"{SESSION}/4/{PEER}/1"))
    assert "play_start" not in r.stages(UTT)
    r.sinks[0].pull(2)
    assert wait_until(lambda: "play_start" in r.stages(UTT))


def test_a_play_keeps_the_session_it_arrived_in(rig):
    """B 는 SessionEnded 만으로는 큐에 남은 발화를 안 멈춘다 - 멈추는 것은 A 가 앞서 보내는 StopPlay 다 (contract
    "세션 시작 · 종료", -242). 그 사이에 들린 발화의 키는 받은 때의 세션이다."""
    r = rig()
    r.tts.gate.clear()
    r.play(index=1, translate=False)
    r.play(index=2, translate=False)
    r.b.handle(SessionEnded(SESSION))
    r.tts.gate.set()
    assert wait_until(lambda: r.stages().count("tts_first_audio") == 2)
    assert {x["session"] for x in r.lines() if x["stage"] == "tts_first_audio"} == {SESSION}


def test_the_end_of_another_session_keeps_one_key_on_the_screen_and_the_player(rig):
    """다른 번호의 SessionEnded 가 와도 (!116 리뷰 3) 화면 서버의 screen_push 와 B 의 play_cmd 가 같은 키다."""
    r = rig()
    r.b.handle(SessionEnded("s-0"))  # 늦게 온 앞 세션의 끝
    r.play(translate=False)
    r.wait_stage("screen_push")
    assert r.line("play_cmd")["utt"] == r.line("screen_push")["utt"] == UTT


def test_a_play_with_no_ear_is_a_dropped_line(rig):
    r = rig(sink_fails=True)
    assert wait_until(lambda: r.b._mt.is_ready and r.b._tts.is_ready and r.sinks)
    r.play()
    r.wait_stage("dropped")
    assert r.line("dropped")["extra"] == {"reason": "not_ready"}
    assert r.line("dropped")["utt"] == UTT


def test_a_failed_translation_is_a_dropped_line_without_the_text(rig):
    r = rig(mt=Mt(fail=True))
    r.play()
    r.wait_stage("dropped")
    dropped = r.line("dropped")
    assert dropped["extra"] == {"reason": "play_error", "error": "RuntimeError"}
    assert SECRET not in r.out.getvalue()


def test_a_play_without_a_translator_is_a_dropped_line(rig):
    """번역기가 없으면 B 가 받자마자 버린다 (-178). 재생 스레드가 없어 줄을 거기서 끝낸다."""
    r = rig(play=False)
    r.play()
    assert r.line("dropped")["extra"] == {"reason": "no_mt"}
    assert r.line("dropped")["utt"] == UTT


def test_an_empty_translation_is_one_dropped_line(rig):
    """구가 하나도 안 나온 발화는 재생 스레드가 한 번 적는다. 이어폰 스레드는 받은 구가 없어 안 적는다."""
    r = rig(mt=Mt(pieces=()))
    r.play()
    r.wait_stage("dropped")
    r.play(index=3, translate=False)
    r.wait_stage("tts_first_audio")  # 이어폰 스레드가 앞 발화를 지나갔다
    assert r.stages(UTT).count("dropped") == 1
    assert r.line("dropped")["extra"] == {"reason": "no_audio"}


def test_a_barge_in_is_one_stopped_line_per_utterance_and_no_play_done(rig):
    """끼어들기 (-178). 소리 내던 발화와 기다리던 발화가 하나씩 stopped 로 끝난다."""
    r = rig()
    r.tts.gate.clear()  # 첫 발화를 합성에서 붙잡아 둔다
    r.play(index=1, translate=False)
    assert wait_until(lambda: r.b._now_speaking is not None)
    r.play(index=2)
    assert wait_until(lambda: "mt_done" in r.stages(UTT))
    r.b.handle(StopPlay(PEER))
    r.tts.gate.set()
    assert wait_until(lambda: r.b._now_speaking is None)
    r.drain()
    first = f"{SESSION}/4/{PEER}/1"
    assert [x["extra"] for x in r.lines() if x["stage"] == "dropped" and x["utt"] == first] == [{"reason": "stopped"}]
    assert [x["extra"] for x in r.lines() if x["stage"] == "dropped" and x["utt"] == UTT] == [{"reason": "stopped"}]
    assert "play_done" not in r.stages()


def test_a_barge_in_ends_the_earlier_sound_left_in_the_tub_as_stopped(rig):
    """끼어들기가 통을 비우면 그 앞 발화의 소리도 같이 버려진다 (!116 리뷰 2). 그 발화는 stopped 로 끝난다.

    ⚠️ 통은 사람별로 안 나뉜다 - 앞 발화는 남(ssafy-04)의 것이다. 줄이 없으면 utt_trace 는 그 발화를 「잃은 줄」로 센다.
    """
    r = rig()
    earlier = f"{SESSION}/5/ssafy-04/1"
    r.b.handle(Play("ssafy-04", 5, 1, "en", SECRET, False, None))
    assert wait_until(lambda: "tts_first_audio" in r.stages(earlier) and r.b._now_speaking is None)
    assert r.b._ear.queued_bytes > 0, "장치가 안 가져갔다. 앞 발화의 첫 소리·재생 끝 표시가 걸려 있다"
    r.tts.gate.clear()  # 끼어들 사람의 발화를 합성에서 붙잡는다
    r.play(index=2, translate=False)
    assert wait_until(lambda: r.b._now_speaking is not None)
    r.b.handle(StopPlay(PEER))
    r.tts.gate.set()
    assert wait_until(lambda: r.b._now_speaking is None)
    r.drain()

    dropped = [(x["utt"], x["extra"]) for x in r.lines() if x["stage"] == "dropped"]
    assert sorted(dropped) == sorted([(UTT, {"reason": "stopped"}), (earlier, {"reason": "stopped"})])
    assert "play_start" not in r.stages(earlier) and "play_done" not in r.stages(earlier)


def test_a_barge_in_while_resting_after_a_skip_ends_the_sound_left_in_the_tub_as_stopped(rig, monkeypatch):
    """건너뛰고 쉬는 중의 끼어들기도 통을 비운다 (-193 「건너뛰고 쉬는 중」, !116 리뷰 2). 남은 앞 발화는 stopped 로 끝난다."""
    monkeypatch.setattr(device_b, "STALE_S", 0.05)
    r = rig()
    earlier = f"{SESSION}/5/ssafy-04/1"
    r.tts.gate.clear()
    r.b.handle(Play("ssafy-04", 5, 1, "en", SECRET, False, None))
    assert wait_until(lambda: r.b._now_speaking is not None)  # 앞 발화는 늦기 전에 쥐었다
    r.play(index=2, translate=False)
    time.sleep(0.1)  # 끼어들 사람의 발화가 소리 차례를 0.05초 넘게 기다린다
    r.tts.gate.set()
    assert wait_until(lambda: [x["utt"] for x in r.lines() if x["stage"] == "dropped"] == [UTT])  # 건너뜀 (stale)
    assert r.b._skipped_sender == PEER and r.b._ear.queued_bytes > 0
    r.b.handle(StopPlay(PEER))
    r.drain()

    dropped = [(x["utt"], x["extra"]["reason"]) for x in r.lines() if x["stage"] == "dropped"]
    assert dropped == [(UTT, "stale"), (earlier, "stopped")]
    assert "play_done" not in r.stages(earlier)


def test_a_sound_cut_before_it_was_written_leaves_no_play_start_on_the_next_one(rig):
    """끼어들기가 합성 중에 오면 그 조각은 이어폰이 버린다. 그 첫 소리 표시가 다음 발화 소리에 붙으면 안 된다."""
    r = rig(fill_first=False)  # 첫 조각을 쌓지 않고 바로 넣는다 (play.py ③). 긴 첫 구와 같은 자리다
    r.tts.gate.clear()
    r.play(index=1, translate=False)
    assert wait_until(lambda: r.b._now_speaking is not None)
    r.b.handle(StopPlay(PEER))
    r.tts.gate.set()
    assert wait_until(lambda: r.b._now_speaking is None)

    r.b.handle(Play("ssafy-04", 5, 1, "en", SECRET, False, None))
    later = f"{SESSION}/5/ssafy-04/1"
    r.wait_stage("tts_first_audio")
    assert wait_until(lambda: r.b._ear.queued_bytes > 0)
    r.drain()
    assert wait_until(lambda: "play_done" in r.stages(later))
    assert "play_start" in r.stages(later)
    assert "play_start" not in r.stages(f"{SESSION}/4/{PEER}/1"), "멈춘 발화에 다음 발화의 첫 소리 시각이 찍혔다"


def test_a_late_play_is_a_stale_line(rig, monkeypatch):
    """늦은 발화의 소리만 건너뛴다 (-193). 번역 줄은 그대로 남고 stale 로 끝난다."""
    monkeypatch.setattr(device_b, "STALE_S", 0.05)
    r = rig()
    r.tts.gate.clear()
    r.play(index=1, translate=False)
    assert wait_until(lambda: r.b._now_speaking is not None)  # 1 은 늦기 전에 쥐었다
    r.play(index=2)
    time.sleep(0.1)  # 2 가 소리 차례를 0.05초 넘게 기다린다
    r.tts.gate.set()
    r.wait_stage("dropped")
    dropped = r.line("dropped")
    assert dropped["utt"] == UTT and dropped["extra"]["reason"] == "stale" and dropped["extra"]["age_s"] >= 0.05
    assert "mt_done" in r.stages(UTT) and "tts_first_in" not in r.stages(UTT)


def test_a_dead_ear_ends_what_piled_up_as_one_ear_dead_line_per_utterance(rig):
    """죽은 출력을 닫으면 (-204) 쌓인 소리가 버려져 그 표시가 안 울린다. 그 발화는 ear_dead 로 끝난다.

    ⚠️ 줄이 없으면 utt_trace 는 그 발화를 「잃은 줄」로 센다. 다시 연 뒤의 발화는 줄이 다 있어야 한다.
    """
    r = rig()
    first = f"{SESSION}/4/{PEER}/1"
    r.play(index=1, translate=False)
    assert wait_until(lambda: "tts_first_audio" in r.stages(first) and r.b._now_speaking is None)
    assert r.b._ear.queued_bytes > 0, "장치가 안 가져갔다. 첫 소리·재생 끝 표시가 걸려 있다"
    r.sinks[0].stalled_s = 5.0  # 카드가 빠졌다
    r.play(index=2, translate=False)
    assert wait_until(lambda: "tts_first_audio" in r.stages(UTT))
    r.drain()
    assert wait_until(lambda: "play_done" in r.stages(UTT))

    assert [(x["utt"], x["extra"]) for x in r.lines() if x["stage"] == "dropped"] == [(first, {"reason": "ear_dead"})]
    assert "play_start" not in r.stages(first) and "play_done" not in r.stages(first)
    assert "play_start" in r.stages(UTT), "다시 연 출력의 첫 소리"


def test_close_with_a_mark_still_waiting_ends_and_writes_no_play_done(rig):
    r = rig()
    r.play(translate=False)
    r.wait_stage("tts_first_audio")
    started = time.monotonic()
    r.b.close()
    assert time.monotonic() - started < 1.0
    assert not r.b._heard_thread.is_alive()
    assert "play_done" not in r.stages()


# ---- 사람용 줄의 원문 --------------------------------------------------------


def test_the_human_play_line_has_no_text_by_default(rig, caplog):
    r = rig()
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        r.play(translate=False)
        r.wait_stage("tts_first_audio")
        assert wait_until(lambda: any("재생 [" in x.getMessage() for x in caplog.records))
    line = next(x.getMessage() for x in caplog.records if "재생 [" in x.getMessage())
    assert SECRET not in line and f"{len(SECRET)}자" in line


def test_keep_text_shows_the_text_in_the_human_play_line(rig, caplog):
    r = rig(keep_text=True)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        r.play(translate=False)
        assert wait_until(lambda: any("재생 [" in x.getMessage() for x in caplog.records))
    assert any(SECRET in x.getMessage() for x in caplog.records if "재생 [" in x.getMessage())


def test_the_dropped_play_warning_has_no_text_by_default(rig, caplog):
    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        r = rig(sink_fails=True)
        assert wait_until(lambda: r.b._mt.is_ready and r.b._tts.is_ready and r.sinks)
        r.play()
        r.wait_stage("dropped")
    assert all(SECRET not in x.getMessage() for x in caplog.records)
    assert any("소리를 못 낸다" in x.getMessage() for x in caplog.records)


def test_a_sentence_that_could_not_reach_a_shows_no_text(rig, caplog):
    r = rig()

    def closed(event):
        raise RuntimeError("루프가 닫혔다")

    r.b._to_control = closed
    r.open_mic()
    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        r.asr.say(SECRET, 0.0)
    assert any("A 에 못 넘겼다" in x.getMessage() for x in caplog.records)
    assert all(SECRET not in x.getMessage() for x in caplog.records)


def test_a_broken_log_does_not_lose_the_sentence(rig):
    """stdout 이 닫혀도 문장은 A 로 간다. 줄을 Spoken 앞에 쓴다."""
    r = rig()

    class Closed:
        def write(self, _text):
            raise BrokenPipeError("읽는 쪽이 없다")

        def flush(self):
            pass

    r.b._log._out = Closed()
    r.open_mic()
    r.source.push(10)
    r.asr.say(SECRET, 0.1)
    assert wait_until(lambda: r.spoken), "로그가 터졌다고 문장을 잃으면 안 된다"
