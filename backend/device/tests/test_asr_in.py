# test_asr_in.py: 마이크 블록을 받아 적는 쪽에 먹이는 자리 (S15P31E111-161)
#
# 시험 이름은 영어로 쓴다 (2026-11-03 결정). 주석은 한국어다.
#
# ⚠️ 진짜 모델 래퍼(interp)는 여기서 안 쓴다. 시험용 가상환경에 numpy 가 없어 **들이지도
#    못한다**(backend/requirements-dev.txt). 그래서 계약 v2 2절이 정한 네 메서드만 가진
#    mock 을 넣는다. 들이는 일 자체는 make_transcriber 쪽 시험이 본다.

import logging
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from device import asr_in
from device.asr_in import AsrInput

BLOCK = b"\x00" * 640  # 16kHz·모노·int16 20ms


def utterance(text, lang="ko"):
    """interp 의 Utterance 를 대신한다. 계약이 주는 것은 text · lang 둘뿐이다."""
    return SimpleNamespace(text=text, lang=lang)


class MockTranscriber:
    """모델 래퍼를 대신한다. load · start · feed · stop 넷만 갖춘다 (계약 v2 2절).

    say_on_feed 에 적어 둔 문장은 feed 한 번에 하나씩, say_on_stop 은 stop() 안에서 나온다.
    stop() 안에서 나오는 것이 **마이크를 닫은 뒤에 오는 그 문장**이다 (D-32).
    """

    name = "mock"

    def __init__(self, say_on_feed=(), say_on_stop=(), load_fails=False):
        self.loads = 0
        self.starts = []
        self.blocks = 0
        self.stops = 0
        self._say_on_feed = list(say_on_feed)
        self._say_on_stop = list(say_on_stop)
        self._load_fails = load_fails
        self._on = None

    def load(self):
        if self._load_fails:
            raise RuntimeError("모델 파일이 없다")
        self.loads += 1

    def start(self, lang, on_utterance):
        if self._on is not None:
            raise RuntimeError("이미 시작된 상태다 (stop 먼저)")
        self.starts.append(lang)
        self._on = on_utterance

    def feed(self, pcm):
        if self._on is None:
            raise RuntimeError("start 전에 feed 를 불렀다")
        self.blocks += 1
        if self._say_on_feed:
            self._on(utterance(self._say_on_feed.pop(0)))

    def stop(self):
        self.stops += 1
        for text in self._say_on_stop:
            self._on(utterance(text))
        self._say_on_stop = []
        self._on = None


class Texts:
    """on_text 로 온 (글, 언어) 를 모은다."""

    def __init__(self):
        self.rows = []

    def __call__(self, text, lang):
        self.rows.append((text, lang))


# ---- 모델 올리기 ----


def test_loading_logs_how_long_it_took(caplog):
    """⚠️ 파이에서 8.91초 걸린다. 적어 두지 않으면 「켜는 데 왜 오래 걸리나」를 못 가른다."""
    asr = AsrInput(MockTranscriber())

    with caplog.at_level(logging.INFO, logger="device.asr_in"):
        took = asr.load()

    assert took >= 0
    assert "받아 적는 쪽을 올렸다" in caplog.text
    assert "mock" in caplog.text


def test_a_failing_load_is_not_swallowed():
    """모델이 안 올라간 것을 여기서 삼키면, 발언 내내 조용한 이유를 못 찾는다."""
    asr = AsrInput(MockTranscriber(load_fails=True))

    with pytest.raises(RuntimeError):
        asr.load()


# ---- 먹이기 ----


def test_a_finished_sentence_comes_out_with_its_language():
    asr = AsrInput(MockTranscriber(say_on_feed=["안녕하세요."]))
    texts = Texts()
    asr.load()

    asr.start("ko", texts)
    asr.feed(BLOCK)

    assert texts.rows == [("안녕하세요.", "ko")]


def test_blocks_go_through_to_the_wrapper():
    mock = MockTranscriber()
    asr = AsrInput(mock)
    asr.load()

    asr.start("ko", Texts())
    for _ in range(3):
        asr.feed(BLOCK)

    assert mock.blocks == 3
    assert mock.starts == ["ko"]


def test_a_block_before_start_is_dropped():
    """⚠️ 그냥 넘기면 래퍼가 「start 전에 feed」로 예외를 일으킨다."""
    mock = MockTranscriber()
    asr = AsrInput(mock)
    asr.load()

    asr.feed(BLOCK)

    assert mock.blocks == 0
    assert asr.is_running is False


def test_a_block_after_stop_is_dropped():
    """마이크를 닫는 것과 멈추는 것 사이에 소스 스레드가 블록 하나를 더 들고 올 수 있다."""
    mock = MockTranscriber()
    asr = AsrInput(mock)
    asr.load()
    asr.start("ko", Texts())
    asr.feed(BLOCK)

    asr.stop()
    asr.feed(BLOCK)

    assert mock.blocks == 1


# ---- 멈추기 ----


def test_the_last_sentence_arrives_inside_stop():
    """⚠️ 마이크를 닫은 뒤에도 하던 문장 하나가 온다 (D-32). 그것이 여기서 나온다."""
    asr = AsrInput(MockTranscriber(say_on_stop=["마지막 문장입니다."]))
    texts = Texts()
    asr.load()
    asr.start("ko", texts)

    asr.stop()

    assert texts.rows == [("마지막 문장입니다.", "ko")]
    assert asr.is_running is False


def test_stopping_twice_does_nothing():
    mock = MockTranscriber()
    asr = AsrInput(mock)
    asr.load()
    asr.start("ko", Texts())

    asr.stop()
    asr.stop()

    assert mock.stops == 1


def test_stopping_before_start_does_nothing():
    mock = MockTranscriber()
    asr = AsrInput(mock)

    asr.stop()

    assert mock.stops == 0


def test_starting_twice_closes_the_first_one():
    """⚠️ 멈추지 않고 또 시작하면 래퍼가 예외를 일으킨다. 앞의 것을 닫고 연다."""
    mock = MockTranscriber()
    asr = AsrInput(mock)
    asr.load()

    asr.start("ko", Texts())
    asr.start("en", Texts())

    assert mock.starts == ["ko", "en"]
    assert mock.stops == 1


def test_a_sentence_after_stop_returns_is_dropped_and_logged(caplog):
    """계약에 없는 일이다. 조용히 버리면 「왜 한 문장이 비나」를 못 찾는다."""
    mock = MockTranscriber()
    asr = AsrInput(mock)
    texts = Texts()
    asr.load()
    asr.start("ko", texts)
    late_callback = mock._on
    asr.stop()

    with caplog.at_level(logging.WARNING, logger="device.asr_in"):
        late_callback(utterance("늦게 왔다."))

    assert texts.rows == []
    assert "멈춘 뒤에 문장이 왔다" in caplog.text


def test_a_failing_stop_still_lets_go_of_the_listener():
    """stop 이 터져도 다음 개방이 옛 on_text 로 문장을 보내면 안 된다."""
    class FailingStop(MockTranscriber):
        def stop(self):
            raise RuntimeError("멈추다 터졌다")

    asr = AsrInput(FailingStop())
    asr.load()
    asr.start("ko", Texts())

    with pytest.raises(RuntimeError):
        asr.stop()

    assert asr.is_running is False
    assert asr._on_text is None


# ---- 래퍼를 어디서 들이나 ----


def test_the_wrapper_folder_comes_from_the_environment(monkeypatch, tmp_path):
    """⚠️ 모델 라이브러리가 단말 설치 목록에 없어 경로로 끼워 쓴다. T11 에서 없어질 자리다."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setenv(asr_in.AI_SRC_ENV, str(tmp_path))

    asr_in.use_interp()

    assert sys.path[0] == str(tmp_path)


def test_the_wrapper_folder_defaults_to_the_repository(monkeypatch):
    """환경변수가 없으면 저장소의 ai/src 다. 노트북에서 그대로 돈다."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.delenv(asr_in.AI_SRC_ENV, raising=False)

    asr_in.use_interp()

    assert sys.path[0].endswith("/ai/src")


def test_the_same_folder_is_not_added_twice(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setenv(asr_in.AI_SRC_ENV, str(tmp_path))

    asr_in.use_interp()
    asr_in.use_interp()

    assert sys.path.count(str(tmp_path)) == 1


def test_stop_waits_for_a_block_that_is_already_inside_feed():
    """⚠️ 깃발만으로는 못 막는다 — 소스 스레드가 깃발을 지나간 뒤 stop 이 끝나는 경합이다.

    그러면 멈춘 래퍼에 블록이 들어가 "stop() 뒤에 feed()" 가 된다. 들어가 있던 feed 하나가
    끝나기를 stop 이 기다려야 한다.
    """
    entered, release = threading.Event(), threading.Event()

    class SlowFeed(MockTranscriber):
        def feed(self, pcm):
            entered.set()
            release.wait(3.0)
            super().feed(pcm)

    mock = SlowFeed()
    asr = AsrInput(mock)
    asr.load()
    asr.start("ko", Texts())
    source_thread = threading.Thread(target=asr.feed, args=(BLOCK,), name="mock-source")
    source_thread.start()
    assert entered.wait(3.0), "feed 안으로 안 들어갔다 - 시험이 보려던 자리가 아니다"

    finished = threading.Event()
    threading.Thread(target=lambda: (asr.stop(), finished.set()), name="work").start()
    assert not finished.wait(0.3), "들어가 있는 feed 를 안 기다리고 stop 이 끝났다"

    release.set()
    assert finished.wait(3.0), "stop 이 안 끝났다"
    source_thread.join(3.0)
    assert mock.stops == 1 and mock.blocks == 1


def test_stop_does_not_hold_the_lock_while_the_wrapper_finishes():
    """⚠️ 래퍼 stop() 은 긴 발언에서 2.5초까지 막힌다. 그걸 락으로 들고 있으면 안 된다.

    들고 있으면 그동안 오는 블록이 전부 20ms 예산 밖으로 밀린다 - 로그가 입력을 망가뜨리는
    것과 같은 자리다.
    """
    in_wrapper_stop = threading.Event()

    class SlowStop(MockTranscriber):
        def stop(self):
            in_wrapper_stop.set()
            time.sleep(0.5)
            super().stop()

    asr = AsrInput(SlowStop())
    asr.load()
    asr.start("ko", Texts())
    threading.Thread(target=asr.stop, name="work").start()
    assert in_wrapper_stop.wait(3.0), "래퍼 stop 에 안 들어갔다"

    t = time.monotonic()
    asr.feed(BLOCK)  # 멈춘 뒤라 버려진다. **기다리지 않고** 돌아와야 한다
    assert time.monotonic() - t < 0.2, "래퍼가 멈추는 동안 feed 가 락에 걸렸다"


# ---- 말소리 시각 (S15P31E111-197) ----


@pytest.mark.parametrize(
    "value, expected",
    [
        (12.5, 12.5),  # VAD 가 말소리를 본 시각
        (None, None),  # VAD 엔진이지만 이번 발언에서 아직 못 들었다
        ("12.5", None),  # 숫자가 아니면 모른다고 본다
        (True, None),  # bool 은 int 이지만 시각이 아니다
    ],
)
def test_the_voice_time_comes_from_the_wrapper(value, expected):
    transcriber = MockTranscriber()
    transcriber.voice_at = value

    assert AsrInput(transcriber).voice_at == expected


def test_a_wrapper_without_the_field_knows_no_voice():
    """계약 v2 의 네 메서드만 가진 래퍼 (옛 판 · mock). 무음 시계는 고치기 전처럼 문장만 본다."""
    assert not hasattr(MockTranscriber(), "voice_at")
    assert AsrInput(MockTranscriber()).voice_at is None


# --- 말 끝 (S15P31E111-183) -------------------------------------------------


def test_the_speech_end_of_the_sentence_is_readable_inside_on_text():
    """on_text 모양(text, lang)은 그대로 두고 값을 칸으로 읽는다. 같은 스레드라 다음 문장에 덮이지 않는다."""
    seen = []
    said = SimpleNamespace(text="문장", lang="ko", speech_end_s=1.25)

    class Asr(MockTranscriber):
        def stop(self):
            self._on(said)

    input_ = AsrInput(Asr())
    input_.start("ko", lambda text, lang: seen.append((text, input_.speech_end_s)))
    input_.stop()
    assert seen == [("문장", 1.25)]


def test_a_transcriber_that_does_not_know_the_speech_end_gives_none():
    seen = []

    class Asr(MockTranscriber):
        def stop(self):
            self._on(utterance("문장"))

    input_ = AsrInput(Asr())
    input_.start("ko", lambda text, lang: seen.append(input_.speech_end_s))
    input_.stop()
    assert seen == [None]
