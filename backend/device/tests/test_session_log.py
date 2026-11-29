# 대화 기록의 SQLite 세션 로그 (S15P31E111-192, device/session_log.py)
#
# SessionLog 혼자 보는 것   표 · 세션 밖 · 권한 · 닫으면서 큐 비우기 · 못 여는 파일
# DeviceB 에 붙여 보는 것    네 종류가 한 세션에 · 세션이 끝난 뒤 온 발화 · 고른 후보 행 ·
#                          보류한 내 발화가 세션 끝을 넘겨도 제 세션으로 · close 가 남은 행을 다 쓴다 ·
#                          기록이 막혀도 발화는 나간다
# main 에서 보는 것          기본 자리 · 빈 값이면 끔 · 못 만들면 기록 없이 뜬다

import logging
import sqlite3
import stat
import threading

import pytest

from contract.events import EndReason, MicClose, MicOpen, Play, SessionEnded, SessionStarted, Spoken
from device.device_b import DeviceB
from device.session_log import SessionLog, default_path
from device.tests.test_device_b import Control, FakeAsr, MockSource, MockTranslator, split, wait_until
from device.tests.test_suggest_hold import BAD, FIXED, GOOD, FakeSuggester, Screen, held_id, pick


def rows(path, sql="SELECT session, kind, sender, turn, idx, lang, text, heard FROM lines ORDER BY n"):
    """기록 스레드가 표를 만들기 전이면 빈 목록이다 - 기다리며 읽는 자리(wait_until)가 그 사이에 걸린다."""
    db = sqlite3.connect(path)
    try:
        return db.execute(sql).fetchall()
    except sqlite3.OperationalError as exc:
        if "no such table" not in str(exc):
            raise
        return []
    finally:
        db.close()


# ---- SessionLog 혼자 ----


def test_lines_land_under_their_session_and_the_session_gets_both_times(tmp_path):
    path = tmp_path / "s.db"
    log = SessionLog(path)
    log.started("s-1")
    log.add("heard", log.current, sender="ssafy-01", turn=1, idx=0, lang="en", text="Hello.")
    log.ended("s-1")
    assert log.close(timeout=2.0)

    assert rows(path) == [("s-1", "heard", "ssafy-01", 1, 0, "en", "Hello.", None)]
    (started, ended), = rows(path, "SELECT started, ended FROM sessions WHERE id = 's-1'")
    assert started is not None and ended is not None and started <= ended


def test_nothing_is_written_outside_a_session(tmp_path):
    path = tmp_path / "s.db"
    log = SessionLog(path)
    log.add("heard", log.current, text="세션 전")
    log.started("s-1")
    log.ended("s-1")
    log.add("heard", log.current, text="세션 뒤")
    log.close(timeout=2.0)

    assert log.current is None
    assert rows(path) == []


def test_the_end_of_another_session_does_not_close_the_open_one(tmp_path):
    log = SessionLog(tmp_path / "s.db")
    log.started("s-2")
    log.ended("s-1")
    assert log.current == "s-2"
    log.close(timeout=2.0)


def test_joining_the_same_session_again_clears_its_end(tmp_path):
    """끝낸 뒤(단말을 껐다 켜서) 같은 세션에 다시 붙으면 끝 시각을 지운다. 시작 시각은 처음 값이다."""
    path = tmp_path / "s.db"
    log = SessionLog(path)
    log.started("s-1")
    log.close(timeout=2.0)  # 열려 있던 세션 - 끝 시각이 적힌다
    (first, ended), = rows(path, "SELECT started, ended FROM sessions")
    assert ended is not None

    log = SessionLog(path)
    log.started("s-1")
    assert wait_until(lambda: rows(path, "SELECT ended FROM sessions") == [(None,)])
    log.add("heard", "s-1", text="다시 붙은 뒤")
    (started,), = rows(path, "SELECT started FROM sessions")
    assert started == first
    log.close(timeout=2.0)


def test_an_unknown_kind_is_refused(tmp_path):
    log = SessionLog(tmp_path / "s.db")
    with pytest.raises(ValueError):
        log.add("said", "s-1", text="x")
    log.close(timeout=2.0)


def test_the_file_and_folder_are_private(tmp_path):
    """대화 내용이 들어간다. 폴더 0700 · 파일 0600 (device.json 과 같다)."""
    path = tmp_path / "e111" / "session.db"
    log = SessionLog(path)
    log.started("s-1")
    log.close(timeout=2.0)

    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_an_existing_loose_file_is_tightened_but_a_given_folder_is_left_alone(tmp_path):
    """이전 버전이나 손으로 만든 0644 파일도 0600 으로. 폴더는 새로 만들 때만 0700 - 남의 폴더는 안 바꾼다."""
    tmp_path.chmod(0o755)
    path = tmp_path / "s.db"
    path.touch(mode=0o644)
    path.chmod(0o644)
    SessionLog(path).close(timeout=2.0)

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(tmp_path.stat().st_mode) == 0o755


def test_wal_mode_lets_a_reader_in_while_the_log_is_open(tmp_path):
    path = tmp_path / "s.db"
    log = SessionLog(path)
    log.started("s-1")
    log.add("heard", "s-1", text="하나")
    assert wait_until(lambda: len(rows(path)) == 1), "닫기 전에도 커밋된 행이 보여야 한다"
    assert rows(path, "PRAGMA journal_mode") == [("wal",)]
    log.close(timeout=2.0)


def test_close_writes_everything_still_queued(tmp_path):
    path = tmp_path / "s.db"
    log = SessionLog(path)
    log.started("s-1")
    for i in range(200):
        log.add("heard", "s-1", idx=i, text=f"{i}")
    assert log.close(timeout=5.0)
    assert len(rows(path)) == 200


def test_lines_after_close_are_dropped_counted_and_logged_and_close_twice_is_quiet(tmp_path, caplog):
    """시한을 넘긴 스레드가 늦게 넣은 행이다. 버리되 조용히 없어지지 않게 센다."""
    path = tmp_path / "s.db"
    log = SessionLog(path)
    log.started("s-1")
    log.close(timeout=2.0)
    with caplog.at_level(logging.WARNING, logger="device.session_log"):
        log.add("heard", "s-1", text="늦게 온 것")
        log.add("heard", "s-1", text="늦게 온 것 둘")
    assert log.close(timeout=2.0)
    assert rows(path) == []
    assert log.dropped == 2
    assert caplog.text.count("닫은 뒤에 온 행을 버렸다") == 1  # 행마다 쌓이지 않는다


def test_a_bad_line_in_a_batch_does_not_take_the_good_ones_with_it(tmp_path, caplog):
    """묶어 쓴 것이 깨지면 한 행씩 다시 쓴다. 못 쓴 행만 잃는다."""
    path = tmp_path / "s.db"
    gate = threading.Event()
    log = StuckLog(path, gate)  # 기록 스레드를 세워 두고 세 행을 넣는다 - 한 묶음으로 꺼내 가게
    each = []
    real_each = log._write_each
    log._write_each = lambda items, db: (each.append(len(items)), real_each(items, db))
    log._put("INSERT INTO sessions(id, started) VALUES (?, ?)", ("s-1", 1.0))
    log._put("INSERT INTO no_such_table VALUES (?)", ("x",))
    log._put("INSERT INTO sessions(id, started) VALUES (?, ?)", ("s-2", 2.0))
    gate.set()
    with caplog.at_level(logging.ERROR, logger="device.session_log"):
        assert log.close(timeout=2.0) is False  # 한 행을 못 썼다
    assert log.failed == 1
    assert each == [3], "묶음이 깨져 한 행씩 다시 쓰는 길을 탔어야 한다"
    assert rows(path, "SELECT id FROM sessions ORDER BY id") == [("s-1",), ("s-2",)]
    assert caplog.text.count("한 행을 못 썼다") == 1


def test_a_file_that_cannot_be_opened_turns_the_log_off_with_an_error(tmp_path, caplog):
    path = tmp_path / "s.db"
    path.write_bytes(b"not a database" * 100)
    with caplog.at_level(logging.ERROR, logger="device.session_log"):
        log = SessionLog(path)
        assert wait_until(lambda: "세션 로그를 못 열었다" in caplog.text)
    log.add("heard", "s-1", text="x")  # 꺼진 뒤에는 쌓이지 않는다
    assert log.close(timeout=2.0) is False, "한 행도 못 썼는데 「다 썼다」로 답하면 안 된다"


def test_a_folder_that_cannot_be_made_raises_at_once(tmp_path):
    (tmp_path / "file").write_text("x")
    with pytest.raises(OSError):
        SessionLog(tmp_path / "file" / "session.db")


def test_the_default_path_follows_xdg_data_home(tmp_path):
    assert default_path({"XDG_DATA_HOME": str(tmp_path)}) == tmp_path / "e111" / "session.db"
    assert default_path({}).parts[-4:] == (".local", "share", "e111", "session.db")


# ---- DeviceB 에 붙여서 ----


class SubtitleScreen(Screen):
    """밑줄 시험의 화면 자리에 번역 자막 칸만 더한다."""

    def translated(self, seq, text, done, stopped=False):
        pass


def make(tmp_path, *, session="s-1", asr=None, hold_s=3.0, mt_pieces=("Hello.",)):
    """세션을 열고 그 안에서 발언 1 의 마이크를 연다 - 단말에서 오는 순서다. session=None 이면 세션 없이 연다."""
    path = tmp_path / "s.db"
    log = SessionLog(path)
    asr, source, ctl = asr or FakeAsr(), MockSource(), Control()
    mt = MockTranslator(list(mt_pieces))
    b = DeviceB(source, transcriber=asr, lang="ko", mt=mt, split=split, hold_s=hold_s,
                suggesters={"ko": FakeSuggester()}, session_log=log, device_no="ssafy-03")
    b.screen = SubtitleScreen()
    b.start(ctl)
    if session is not None:
        b.handle(SessionStarted(session))
    b.handle(MicOpen(1, 20.0))
    assert wait_until(lambda: source.running and mt.is_ready), "마이크와 번역기가 안 섰으면 아래가 아무것도 안 잰다"
    return b, asr, ctl, path


def received(index=0, text="Good morning.", sender="ssafy-01"):
    return Play(sender, 1, index, "en", text, True, None)


def test_all_four_kinds_land_under_one_session(tmp_path):
    b, asr, _ctl, path = make(tmp_path)
    try:
        asr.say(GOOD)  # 내 발화 - 밑줄 없음
        b.handle(received())  # 받은 원문 → 번역문
        assert wait_until(lambda: any(r[1] == "translated" for r in rows(path)))
        asr.say(BAD)  # 밑줄 → 후보를 고른다
        b.screen.on_suggest("suggest.pick", {"localId": held_id(b), **pick()})
        b.handle(SessionEnded("s-1"))
    finally:
        b.close()

    got = rows(path)
    assert {r[0] for r in got} == {"s-1"}
    assert sorted({r[1] for r in got}) == ["heard", "picked", "spoken", "translated"]
    assert ("s-1", "spoken", "ssafy-03", 1, None, "ko", GOOD, None) in got
    assert ("s-1", "heard", "ssafy-01", 1, 0, "en", "Good morning.", None) in got
    assert ("s-1", "translated", "ssafy-01", 1, 0, "ko", "Hello.", None) in got
    (ended,), = rows(path, "SELECT ended FROM sessions WHERE id = 's-1'")
    assert ended is not None


def test_a_pick_is_kept_as_term_heard_and_language_and_the_sent_text_is_the_fixed_one(tmp_path):
    """picked 행은 (고른 용어, 들은 말, 언어). 내 발화 행은 **A 에 넘긴 글**(고친 글)이다."""
    b, asr, ctl, path = make(tmp_path)
    try:
        asr.say(BAD)
        local_id = held_id(b)
        b.screen.on_suggest("suggest.pick", {"localId": local_id, **pick()})
    finally:
        b.close()

    sql = "SELECT kind, text, heard, lang, local_id FROM lines ORDER BY n"
    assert rows(path, sql) == [("picked", "크레인", "트레인", "ko", local_id), ("spoken", FIXED, None, "ko", local_id)]
    assert [e.text for e in ctl.of(Spoken)] == [FIXED]


def test_utterances_after_the_session_ends_are_not_kept(tmp_path):
    """세션이 끝난 뒤 새로 열린 발언 · 받은 발화는 남지 않는다."""
    b, asr, ctl, path = make(tmp_path)
    try:
        asr.say(GOOD)
        b.handle(SessionEnded("s-1"))
        b.handle(MicClose(EndReason.SELF))
        b.handle(MicOpen(2, 20.0))
        assert wait_until(lambda: b._turn == 2)
        asr.say("세션 뒤에 한 말")
        b.handle(received(text="After."))
        assert wait_until(lambda: len(ctl.of(Spoken)) == 2)
    finally:
        b.close()  # 번역이 끝나기 전이어도 close 가 재생 스레드를 기다린 뒤 닫는다

    assert [(r[1], r[6]) for r in rows(path)] == [("spoken", GOOD)]


def test_the_last_sentence_finished_after_the_session_ends_stays_in_its_session(tmp_path):
    """세션이 끝난 뒤 마이크를 닫으며 받아 적기가 마무리한 문장도 제 세션으로 남는다 (MicOpen 을 받은 때의 번호)."""
    b, _asr, ctl, path = make(tmp_path, asr=FakeAsr(say_on_stop=("마지막 문장",)))
    try:
        b.handle(SessionEnded("s-1"))
        b.handle(MicClose(EndReason.MODERATOR))
        assert wait_until(lambda: len(ctl.of(Spoken)) == 1)
    finally:
        b.close()
    assert [(r[0], r[1], r[6]) for r in rows(path)] == [("s-1", "spoken", "마지막 문장")]


def test_utterances_before_any_session_are_not_kept(tmp_path):
    b, asr, ctl, path = make(tmp_path, session=None)
    try:
        asr.say(GOOD)
        b.handle(received())
        assert wait_until(lambda: len(ctl.of(Spoken)) == 1)
    finally:
        b.close()
    assert rows(path) == []


def test_a_held_sentence_sent_after_the_session_ends_stays_in_its_session(tmp_path):
    """보류한 사이 세션이 끝나도 버려지지 않는다. MicOpen 을 받은 때의 세션 번호로 남는다 (session_log.py 머리)."""
    b, asr, _ctl, path = make(tmp_path)
    try:
        asr.say(BAD)
        local_id = held_id(b)
        b.handle(SessionEnded("s-1"))
        b.screen.on_suggest("suggest.keep", {"localId": local_id})
    finally:
        b.close()
    assert [(r[0], r[1], r[6]) for r in rows(path)] == [("s-1", "spoken", BAD)]


def test_a_translation_finishing_after_the_session_ends_stays_in_its_session(tmp_path):
    gate = threading.Event()

    class SlowMt(MockTranslator):
        def translate(self, text, src, tgt, glossary=None):
            gate.wait(5.0)
            yield from super().translate(text, src, tgt, glossary)

    path = tmp_path / "s.db"
    log = SessionLog(path)
    mt = SlowMt(["Hello."])
    b = DeviceB(MockSource(), lang="ko", mt=mt, split=split, session_log=log, device_no="ssafy-03")
    b.screen = SubtitleScreen()
    b.start(Control())
    assert wait_until(lambda: mt.is_ready)
    try:
        b.handle(SessionStarted("s-1"))
        b.handle(received())
        b.handle(SessionEnded("s-1"))
        gate.set()
        assert wait_until(lambda: len(rows(path)) == 2)
    finally:
        b.close()
    assert [(r[0], r[1]) for r in rows(path)] == [("s-1", "heard"), ("s-1", "translated")]


def test_close_sends_held_sentences_and_writes_them_before_the_log_closes(tmp_path):
    b, asr, _ctl, path = make(tmp_path)
    asr.say(BAD)
    b.close()  # 보류 문장을 내보내고(_send_held) 그다음 기록을 닫는다

    assert [(r[1], r[6]) for r in rows(path)] == [("spoken", BAD)]
    assert not b._session_log._thread.is_alive()
    (ended,), = rows(path, "SELECT ended FROM sessions WHERE id = 's-1'")
    assert ended is not None, "끝낼 때 열려 있던 세션은 그때를 끝 시각으로 적는다"


def test_close_closes_the_log_even_without_start(tmp_path):
    log = SessionLog(tmp_path / "s.db")
    DeviceB(MockSource(), session_log=log).close()
    assert not log._thread.is_alive()


def test_a_log_that_raises_does_not_stop_the_sentence(tmp_path, caplog):
    b, asr, ctl, _path = make(tmp_path)

    def boom(*_args, **_kw):
        raise RuntimeError("기록에서 예외")

    b._session_log.add = boom
    try:
        with caplog.at_level(logging.ERROR, logger="device.device_b"):
            asr.say(GOOD)
            asr.say(GOOD)
    finally:
        b.close()
    assert [e.text for e in ctl.of(Spoken)] == [GOOD, GOOD]
    assert caplog.text.count("세션 로그에 spoken 행을 못 넣었다") == 1  # 문장마다 쌓이지 않는다


def test_a_failure_after_a_recovery_is_logged_again(tmp_path, caplog):
    """한 번 성공하면 구간을 닫는다. 몇 시간 뒤 다른 장애가 첫 줄을 잃지 않게 (다른 LogGate 들과 같다)."""
    b, asr, _ctl, _path = make(tmp_path)
    real_add, fail = b._session_log.add, [True]

    def flaky(*args, **kw):
        if fail[0]:
            raise RuntimeError("기록에서 예외")
        return real_add(*args, **kw)

    b._session_log.add = flaky
    try:
        with caplog.at_level(logging.ERROR, logger="device.device_b"):
            asr.say(GOOD)
            fail[0] = False
            asr.say(GOOD)
            fail[0] = True
            asr.say(GOOD)
    finally:
        b.close()
    assert caplog.text.count("세션 로그에 spoken 행을 못 넣었다") == 2


class StuckLog(SessionLog):
    """기록 스레드가 gate 가 열릴 때까지 디스크에 손을 못 댄다."""

    def __init__(self, path, gate):
        self.gate = gate
        super().__init__(path)

    def _work(self):
        self.gate.wait(5.0)
        super()._work()


def test_recording_does_not_wait_for_the_disk(tmp_path):
    """루프 · 받아 적는 쪽 · 재생 스레드는 큐에 넣고 바로 돌아온다. 기록 스레드가 막혀 있어도 발화는 나간다."""
    gate = threading.Event()
    path = tmp_path / "s.db"
    asr, source, ctl = FakeAsr(), MockSource(), Control()
    mt = MockTranslator(["Hello."])
    b = DeviceB(source, transcriber=asr, lang="ko", mt=mt, split=split, session_log=StuckLog(path, gate),
                device_no="ssafy-03")
    seen = []
    b.screen = SubtitleScreen()
    b.screen.translated = lambda seq, text, done, stopped=False: seen.append((text, done))
    b.start(ctl)
    b.handle(SessionStarted("s-1"))
    b.handle(MicOpen(1, 20.0))
    assert wait_until(lambda: source.running and mt.is_ready)
    try:
        asr.say(GOOD)
        b.handle(received())
        assert [e.text for e in ctl.of(Spoken)] == [GOOD]
        assert wait_until(lambda: ("Hello.", True) in seen), "기록이 막혀 있어도 번역 자막은 닫혀야 한다"
        assert not path.exists() or rows(path, "SELECT name FROM sqlite_master WHERE name = 'lines'") == []
        gate.set()
        # 닫기 전에 다 써질 때까지 기다린다. close() 의 0.3초 안에 열기 · 표 만들기까지 몰면 느린 디스크에서 흔들린다
        assert wait_until(lambda: len(rows(path)) == 3)
    finally:
        gate.set()
        b.close()
    assert sorted(r[1] for r in rows(path)) == ["heard", "spoken", "translated"]


def test_a_turn_keeps_the_session_it_was_opened_in_even_if_the_open_waits_in_the_queue(tmp_path):
    """모델을 올리는 동안 MicOpen 이 큐에서 기다리고, 그사이 세션이 바뀐다. 발언은 받은 때의 세션으로 남는다."""
    path = tmp_path / "s.db"
    asr, source, ctl = FakeAsr(load_s=0.3), MockSource(), Control()
    b = DeviceB(source, transcriber=asr, lang="ko", session_log=SessionLog(path), device_no="ssafy-03")
    b.screen = SubtitleScreen()
    b.start(ctl)
    try:
        b.handle(SessionStarted("s-1"))
        b.handle(MicOpen(1, 20.0))  # 작업 스레드는 아직 모델을 올리는 중이다
        b.handle(SessionEnded("s-1"))
        b.handle(SessionStarted("s-2"))
        assert not source.running, "모델을 올리기 전에 열렸으면 이 시험이 기다림을 못 만든 것이다"
        assert wait_until(lambda: source.running)
        asr.say(GOOD)
    finally:
        b.close()
    assert [(r[0], r[1]) for r in rows(path)] == [("s-1", "spoken")]


def test_a_sentence_that_could_not_be_handed_to_a_is_not_kept(tmp_path):
    """루프가 닫혀 A 에 못 넘긴 문장은 아무도 못 들었다. 기록에 넣지 않는다."""
    b, asr, ctl, path = make(tmp_path)

    def closed_loop(_event):
        raise RuntimeError("Event loop is closed")

    b._to_control = closed_loop
    try:
        asr.say(GOOD)
    finally:
        b.close()
    assert ctl.of(Spoken) == []
    assert [r[1] for r in rows(path)] == []


def test_rows_that_fail_make_close_say_so(tmp_path, caplog):
    """행마다 낸 오류는 LogGate 가 누를 수 있다. 끝에서 못 쓴 수를 모아 거짓으로 답한다."""
    path = tmp_path / "s.db"
    log = SessionLog(path)
    log._put("INSERT INTO no_such_table VALUES (?)", ("x",))
    with caplog.at_level(logging.ERROR, logger="device.session_log"):
        assert log.close(timeout=2.0) is False
    assert log.failed == 1
    assert "세션 로그 1행을 못 썼다" in caplog.text



def test_rows_queued_before_a_failed_open_are_counted_as_failed(tmp_path):
    """못 열기 전에 들어와 있던 행도 센다. 조용히 없어지지 않게."""
    path = tmp_path / "s.db"
    path.write_bytes(b"not a database" * 100)
    gate = threading.Event()
    log = StuckLog(path, gate)
    log.started("s-1")
    log.add("heard", "s-1", text="x")
    gate.set()
    assert wait_until(lambda: log._broken)
    assert log.close(timeout=2.0) is False
    assert log.failed == 2  # 시작 · 받은 원문
    assert log.dropped == 1  # close() 가 적으려던 끝 시각


def test_a_close_that_times_out_counts_the_rows_it_may_lose(tmp_path, caplog):
    """시한을 넘기면 잃을 수 있는 행 수를 적는다. _STOP 은 행이 아니다."""
    gate = threading.Event()
    log = StuckLog(tmp_path / "s.db", gate)
    log.started("s-1")
    log.add("heard", "s-1", text="x")
    with caplog.at_level(logging.ERROR, logger="device.session_log"):
        assert log.close(timeout=0.05) is False
    gate.set()
    assert "최대 3행을 잃는다 (큐 3 · 쓰는 중 0" in caplog.text  # 시작 · 받은 원문 · close() 의 끝 시각


# ---- 고른 후보 다시 읽기 (S15P31E111-239) ----


def test_read_picks_counts_each_pair_per_language_and_ignores_other_kinds(tmp_path):
    from device.session_log import read_picks

    path = tmp_path / "session.db"
    log = SessionLog(path)
    log.started("s-1")
    log.add("picked", "s-1", lang="ko", text="크레인", heard="트레인")
    log.add("spoken", "s-1", lang="ko", text="크레인 작업")            # 고른 행이 아니다
    log.add("picked", "s-1", lang="ko", text="크레인", heard="트레인")
    log.started("s-2")                                               # 다른 세션에서 고른 것도 같이 센다
    log.add("picked", "s-2", lang="ko", text="포크레인", heard="트레인")
    log.add("picked", "s-2", lang="en", text="crane", heard="train")
    assert log.close()

    assert sorted(read_picks(path)) == [("en", "train", "crane", 1), ("ko", "트레인", "크레인", 2), ("ko", "트레인", "포크레인", 1)]


def test_read_picks_is_empty_without_a_file_or_a_table_and_does_not_raise_on_a_broken_file(tmp_path, caplog):
    from device.session_log import read_picks

    assert read_picks(tmp_path / "없음.db") == []
    empty = tmp_path / "empty.db"
    empty.write_bytes(b"")
    assert read_picks(empty) == []                                    # 표가 아직 없다
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"not a database at all" * 10)
    assert read_picks(broken) == []
    assert "고른 후보 기록을 못 읽었다" in caplog.text
