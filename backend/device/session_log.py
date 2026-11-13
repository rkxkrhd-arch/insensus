# 세션 로그 — 한 세션 안에서 누가 무엇을 말했고 어떻게 번역됐나를 SQLite 에 쌓는다 (S15P31E111-192)
#
# ⚠️ 계측 로그(contract/eventlog.py, 시간 재기용 JSON 줄)와 다른 것이다. 이것은 대화 기록이다.
#    로그 내보내기(GET /api/log, device/rest_api.py read_log)가 이 파일을 읽기 전용으로 읽는다.
#
# ---- 표 ----
#
#   sessions(id, started, ended)
#   lines(n, session, at, kind, sender, turn, idx, lang, text, heard, local_id)
#
#   kind        누가 부르나 (device_b.py)          text          heard     idx
#   spoken      내 발화 — A 에 넘긴 글              넘긴 글        -         -
#   heard       받은 원문 (Play)                   원문          -         Play.index
#   translated  번역문 (옮기다 잘린 것도 이것)       옮긴 글        -         Play.index
#   picked      밑줄 후보를 골랐다                  고른 용어      들은 말     -
#
#   picked 의 (heard, text, lang) 은 용어집 misheard 와 같은 짝이라 그대로 옮겨진다.
#   ⚠️ heard 가 있는데 translated 가 없는 발화가 있다 - 옮기기 전에 버린 것이다 (대기 중 끼어들기 · 끝내기 ·
#      번역기가 없거나 못 올라감). 옮기다 잘린 것은 잘린 데까지 translated 로 남고, 잘렸다는 표시는 없다.
#   ⚠️ spoken 은 「B 가 A 에 넘겼다」까지다. A 가 그 뒤 버리는 문장(발언권 회수 뒤 늦게 온 문장,
#      control/device_link.py KEPT)도 남는다 - B 는 A 가 버렸는지 모른다. 남이 들었나는 받은 쪽의 heard 로 본다.
#   ⚠️ picked 는 「사용자가 골랐다」는 일 자체다. 그 문장이 나갔는지와 상관없이 남는다. spoken 과의 짝은 local_id 로 맞춘다.
#   at · started · ended 는 time.time() 이다. ⚠️ 단말 시계는 서로 안 맞는다 — 한 단말 안의 순서만 믿는다.
#
# ---- 스레드 ----
#
#   쓰는 것은 기록 전용 스레드 하나다. 루프 · 받아 적는 쪽 · 재생 · 보류 타이머 스레드는 큐에 넣고 바로 돌아온다.
#   sqlite3 연결도 그 스레드 안에서만 만든다 (연결은 만든 스레드에서만 쓸 수 있다).
#   꺼낸 행을 바로 커밋한다 — 전원이 나가도 그 행까지는 남는다. WAL 모드라 쓰는 중에도 읽을 수 있다.
#   ⚠️ synchronous 는 기본값(FULL) 그대로다. 커밋마다 SD 카드에 fsync 를 한다. NORMAL 로 낮추면 거의 공짜지만
#      전원이 나갈 때 마지막 커밋이 빠질 수 있어 위 약속이 깨진다 (2026-11-09 ssafy-03 SD 카드 100회:
#      FULL 중앙 3.5 ms · 최대 81 ms, NORMAL 0.02 ms - 방향을 고르려고 잰 값이다)
#   ⚠️ 대신 **큐에 여러 행이 쌓여 있으면 한 번에 커밋한다.** 평소에는 한 행씩 오므로 한 행 한 커밋이고,
#      끝낼 때처럼 몰려 들어오면(보류 문장 · 늦은 번역) fsync 한 번으로 끝난다.
#
# ---- 세션 번호 ----
#
#   current 는 루프 스레드(handle)와 끝낼 때의 close() 만 바꾸고, 다른 스레드는 읽기만 한다.
#   ⚠️ **기록하는 쪽이 세션 번호를 직접 넘긴다** (add 의 session). 발화가 들어온 때의 번호를 그 발화에
#      붙여 두었다가 넘긴다. 쓰는 때의 번호를 보면, 보류한 내 발화(밑줄, 최대 몇 초)나 옮기는 중인 발화가
#      세션이 끝난 뒤 나가면서 「세션 밖」으로 버려진다.
#   session 이 None 이면 기록하지 않는다 — 세션 밖에서 온 발화다.
#   내 발화는 **그 발언의 MicOpen 을 받은 때**의 번호다 (device_b.py handle). 문장이 확정되는 때로 잡으면
#   세션 끝과 받아 적기 마무리(asr.stop) 사이에 확정된 마지막 문장이 빠진다.
#
#   ⚠️ ended 는 회의가 끝난 때가 아니라 **이 단말이 그 세션의 기록을 멈춘 때**다.
#   끝낼 때(close) 열려 있던 세션에는 **그때를 끝 시각으로** 적는다. A 는 세션이 바뀔 때만 끝을 알려서
#      (control/device_link.py _session) 회의 중에 단말을 끄면 끝이 영영 안 온다. 같은 세션에 다시 붙으면
#      (다시 켜서 같은 회의에 들어가면) 시작 행이 끝 시각을 지운다 - started 는 처음 값을 둔다.

import logging
import os
import queue
import sqlite3
import threading
import time
from pathlib import Path

from device.log_gate import LogGate

_log = logging.getLogger(__name__)

KINDS = ("spoken", "heard", "translated", "picked")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, started REAL, ended REAL);
CREATE TABLE IF NOT EXISTS lines (
  n INTEGER PRIMARY KEY AUTOINCREMENT,
  session TEXT NOT NULL, at REAL NOT NULL, kind TEXT NOT NULL,
  sender TEXT, turn INTEGER, idx INTEGER, lang TEXT, text TEXT, heard TEXT, local_id TEXT);
CREATE INDEX IF NOT EXISTS lines_session ON lines(session, n);
"""

_STOP = object()


def read_picks(path):
    """대화 기록의 picked 행을 [(언어, 들은 말, 고른 용어, 횟수)] 로 모은다 (S15P31E111-239). **읽기 전용 연결**이다.

    밑줄 후보에서 지난번에 고른 것을 앞에 보이려고 켤 때 한 번 읽는다 (main.py → interp.asr.suggest load_suggester picks).
    표를 따로 두지 않는다 - picked 행이 이미 (들은 말, 고른 용어, 언어) 를 갖고 있다 (머리 표).
    파일이나 표가 없으면 빈 목록이다. 못 읽어도 빈 목록이다 - 순서를 못 기억하는 것과 단말이 안 뜨는 것은 다르다.
    """
    path = Path(path)
    if not path.is_file():
        return []
    try:
        db = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)
        try:
            return [tuple(row) for row in db.execute(
                "SELECT lang, heard, text, COUNT(*) FROM lines WHERE kind = 'picked'"
                " AND lang IS NOT NULL AND heard IS NOT NULL AND text IS NOT NULL"
                " GROUP BY lang, heard, text ORDER BY MIN(n)")]
        finally:
            db.close()
    except sqlite3.Error as exc:
        _log.warning("고른 후보 기록을 못 읽었다 (%s: %s). 후보 순서를 처음부터 다시 배운다", path, exc)
        return []


def default_path(env=os.environ):
    """$XDG_DATA_HOME/e111/session.db, 없으면 ~/.local/share/e111/session.db.

    설정 파일(control/settings.py config_path)과 같은 규칙이다 — sudo 없이 쓰고 사용자 이름을 안 박는다.
    설정이 아니라 쌓이는 데이터라서 config 가 아니라 data 쪽에 둔다.
    """
    return Path(env.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "e111" / "session.db"


class SessionLog:
    """세션 로그 하나. 만들면 기록 스레드가 선다. close() 로 큐를 비우고 닫는다.

    ⚠️ 폴더나 파일을 못 만들면 **여기서** OSError 를 일으킨다 — 단말을 띄우는 쪽(main.py)이 받아서
       기록 없이 뜰지 정한다. DB 를 여는 것은 스레드 안이라 그 실패는 오류 한 줄로 적고 기록만 끈다.
    """

    def __init__(self, path):
        self.path = Path(path)
        # 대화 내용이 들어간다. 폴더 0700 · 파일 0600 (infra/device-config.md 규칙 6 의 값)
        #    ⚠️ 폴더 권한은 **새로 만들 때만** 준다. --session-db 로 남의 폴더(/tmp 같은)를 줬을 때
        #       그 폴더를 0700 으로 바꾸면 안 된다. 파일은 늘 0600 으로 맞춘다 - 이전 버전이나 손으로 만든 것도
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # ⚠️ 빈 파일을 먼저 만든다. sqlite3 가 만들면 umask 를 따라 0644 가 된다.
        #    -wal · -shm 은 SQLite 가 이 파일과 같은 권한으로 만든다
        os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600))
        os.chmod(self.path, 0o600)
        self.current = None  # 지금 열린 세션 번호. 루프 스레드만 바꾼다 (머리 "세션 번호")
        self._queue = queue.Queue()
        self._closed = False
        self._broken = False  # DB 를 못 열었다. close() 가 「다 썼다」로 답하면 안 된다
        self.failed = 0  # 못 쓴 행 수 (기록 스레드만 늘린다). 하나라도 있으면 close() 가 거짓을 돌려준다
        # ⚠️ 「닫혔나 보고 넣기」와 「닫고 _STOP 넣기」를 한 덩어리로 묶는다. 안 묶으면 끝내는 중에 늦게 끝난
        #    재생 스레드의 행이 _STOP **뒤에** 들어가 소리 없이 사라지고, close() 는 「다 썼다」로 답한다
        self._put_lock = threading.Lock()
        self._gate = LogGate()  # 「한 행을 못 썼다」. 디스크가 찼을 때 행마다 쌓이지 않게
        self._late_gate = LogGate()  # 「닫은 뒤에 온 행을 버렸다」
        self.dropped = 0  # 닫은 뒤(또는 DB 를 못 연 뒤)에 와서 버린 행 수. 못 센 채로 조용히 없어지지 않게
        self._writing = 0  # 기록 스레드가 지금 쓰는 묶음의 행 수. 시한을 넘겼을 때 잃는 수를 맞게 적으려고
        self._thread = threading.Thread(target=self._work, name="session-log", daemon=True)
        self._thread.start()

    # ---- 아무 스레드에서나 부른다. 큐에 넣고 바로 돌아온다 ----

    def started(self, session_id):
        """세션이 시작됐다. **루프 스레드**에서 부른다."""
        self.current = session_id
        # 같은 세션에 다시 붙으면 끝 시각을 지운다. started 는 처음 값을 둔다 (머리 "세션 번호")
        self._put("INSERT INTO sessions(id, started) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET ended = NULL",
                  (session_id, time.time()))

    def ended(self, session_id):
        """세션이 끝났다. **루프 스레드**에서 부른다. 다른 번호의 끝이 와도 그 번호의 끝 시각만 적는다."""
        if self.current == session_id:
            self.current = None
        self._put("UPDATE sessions SET ended = ? WHERE id = ?", (time.time(), session_id))

    def add(self, kind, session, *, sender=None, turn=None, idx=None, lang=None, text=None, heard=None,
            local_id=None):
        """한 행. session 이 None 이면 아무것도 안 한다 (세션 밖)."""
        if session is None:
            return
        if kind not in KINDS:
            raise ValueError(f"모르는 kind: {kind!r}")
        self._put(
            "INSERT INTO lines(session, at, kind, sender, turn, idx, lang, text, heard, local_id)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (session, time.time(), kind, sender, turn, idx, lang, text, heard, local_id),
        )

    def close(self, timeout=None):
        """큐에 남은 것을 다 쓰고 DB 를 닫는다. 다 썼으면 참.

        두 번 불러도 된다. 닫은 뒤에 들어온 행은 버린다 (끝내는 중에 늦게 끝난 번역 같은 것).
        열려 있던 세션에는 지금을 끝 시각으로 적는다 (머리 "세션 번호").
        """
        if self.current is not None:
            self.ended(self.current)
        with self._put_lock:
            if not self._closed:
                self._closed = True
                self._queue.put(_STOP)
        self._thread.join(timeout)
        # ⚠️ 시한 초과를 **먼저** 본다. 기록 스레드가 아직 돌면 failed 도 아직 늘 수 있고,
        #    남아 있는 행은 failed 에 안 든다 - 둘 다 적는다
        if self._thread.is_alive():
            # ⚠️ _STOP 은 행이 아니라 빼고 센다 - 기록 스레드가 이미 꺼내 갔으면 큐에 없다.
            #    쓰는 중이던 묶음은 아직 커밋 전이라 같이 잃을 수 있다
            with self._queue.mutex:
                queued = sum(1 for item in self._queue.queue if item is not _STOP)
            writing = self._writing
            _log.error("세션 로그를 %.1f초 안에 다 못 썼다. 최대 %d행을 잃는다 (큐 %d · 쓰는 중 %d · 그때까지 못 쓴 행 %d)"
                       " - 그 앞 행은 커밋돼 있다", timeout, queued + writing, queued, writing, self.failed)
            return False
        if self._broken:
            return False  # 못 연 것은 _work 가 이미 오류로 적었다. 한 행도 안 썼다
        if self.failed:
            # 행마다 낸 오류는 LogGate 가 눌렀을 수 있다. 끝에서 모은 수를 한 번 적는다
            _log.error("세션 로그 %d행을 못 썼다 (%s)", self.failed, self.path)
            return False
        return True

    def _put(self, sql, params):
        with self._put_lock:
            if not self._closed:
                self._queue.put((sql, params))
                return
            self.dropped += 1
        # ⚠️ 끝내기가 시한을 넘긴 스레드(늦게 끝난 번역 같은 것)의 행이다. close() 는 이미 돌아갔으니 여기서 적는다
        if not self._broken and self._late_gate.fail():
            _log.warning("세션 로그를 닫은 뒤에 온 행을 버렸다 (지금까지 %d행): %.200r", self.dropped, params)

    # ---- 기록 스레드 ----

    def _work(self):
        db = None
        try:
            db = sqlite3.connect(self.path)
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
        except Exception:
            if db is not None:
                db.close()  # 열리고 나서 깨진 회차다 (데이터베이스가 아닌 파일 · WAL 을 못 켜는 자리)
            # 단말은 그대로 돈다. 기록만 꺼진다 - 그것을 아무도 모르면 안 되니 오류로 적는다
            _log.exception("세션 로그를 못 열었다 (%s). 이번 회차는 대화를 기록하지 않는다", self.path)
            with self._put_lock:
                self._broken = True
                self._closed = True
                # 못 열기 전에 들어와 있던 행을 비우며 센다 (_STOP 은 빼고). 이 뒤에 오는 것은 dropped 로 센다
                while True:
                    try:
                        item = self._queue.get_nowait()
                    except queue.Empty:
                        break
                    if item is not _STOP:
                        self.failed += 1
            return
        try:
            while True:
                batch = [self._queue.get()]
                # 쌓여 있는 것을 한 번에 꺼낸다. 커밋 한 번(fsync 한 번)으로 끝내려고 (머리 "스레드")
                while batch[-1] is not _STOP:
                    try:
                        batch.append(self._queue.get_nowait())
                    except queue.Empty:
                        break
                stop = batch[-1] is _STOP
                self._write([item for item in batch if item is not _STOP], db)
                if stop:
                    return  # _STOP 뒤로는 들어오지 않는다 (_put_lock)
        finally:
            db.close()

    def _write(self, items, db):
        """행 여럿을 넣고 한 번 커밋한다. 실패하면 되돌리고 한 행씩 다시 쓴다.

        ⚠️ 디스크가 차거나(SQLITE_FULL) 입출력 오류면 SQLite 는 보통 그 문장만 되돌리지만, 경우에 따라
           **묶음 전체**를 되돌린다 - 어느 쪽인지 여기서는 모른다 (sqlite.org lang_transaction.html
           「Response To Errors Within A Transaction」). 그래서 ROLLBACK 으로 상태를 맞추고 한 행씩 다시 쓴다.
           그래야 못 쓴 행만 잃고, 그 수가 오류 줄에 맞는다.
        """
        if not items:
            return
        self._writing = len(items)
        try:
            for sql, params in items:
                db.execute(sql, params)
            db.commit()  # 전원이 나가도 여기까지는 남는다
        except Exception:
            self._rollback(db)
            self._write_each(items, db)
        else:
            self._gate.clear()
        finally:
            self._writing = 0

    def _write_each(self, items, db):
        failed = 0
        for sql, params in items:
            try:
                db.execute(sql, params)
                db.commit()
            except Exception:
                # 한 행을 못 썼다고 스레드를 죽이지 않는다. 디스크가 잠깐 찼다가 비워질 수 있다
                failed += 1
                self.failed += 1
                self._rollback(db)
                if self._gate.fail():
                    _log.exception("세션 로그 한 행을 못 썼다: %.200r", params)
        if not failed:
            self._gate.clear()

    @staticmethod
    def _rollback(db):
        try:
            db.rollback()
        except Exception:
            _log.exception("세션 로그를 되돌리다 예외가 발생했다")
