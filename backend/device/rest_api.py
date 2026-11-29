# rest_api.py: 화면 앱이 부르는 REST API — 설정 저장과 대화 기록 내보내기 (S15P31E111-194)
#
#   GET  /api/config   {deviceNo, role, lang, langs, voice} — 다시 띄우면 돌 값 (명령 인자 > 파일 > 지금 값, RestApi.current)
#   PUT  /api/config   {role?, lang?, voice?} → 200 (GET 과 같은 모양) · 400 (깨진 JSON · 틀린 값 · 아는 칸 없음) · 500 (못 읽거나 못 썼다)
#                      빠진 칸은 지금 값(current)을 쓴다. voice 는 저장하고 **바로** 합성기에 적용한다 (apply_voice) —
#                      role 과 달리 다시 띄울 필요가 없다. lang 도 바로 건다 (on_lang, 아래 「언어는 바로 건다」).
#                      여성 · 남성 → 번호 표는 device/device_b.py VOICE_SID
#   GET  /api/log      {sessions: [...], lines: [...]}.  ?session=<세션 번호> 면 그 세션만
#
# 길은 화면 WS 계약 v3 §7 이다.  WebSocket 은 요청-응답 짝이 없어서 「저장 실패」를 돌려주기 어렵다.
# 화면의 Join 이 저장을 겸한다 — 설정 화면 → Join → PUT → 200 이면 참여자 · 진행자 화면.
#
# ⚠️ 역할은 파일에만 저장한다.  돌고 있는 백엔드에는 **다시 띄운 뒤부터** 적용된다.
#    백엔드는 device.json 을 시작할 때만 읽고(control/settings.py apply_config), 역할이 바뀌면
#    A 의 발언권 판정 · 브로커 접속이 통째로 달라진다.
#    그래서 저장 뒤 화면에 다시 보내는 device.info 의 role 은 **지금 돌고 있는 값** 그대로다 (2026-11-09 결정).
#    저장한 값은 GET 으로 보인다 (명령 인자로 받은 칸은 빼고).
# ⚠️ 역할이 바뀐 PUT 이면 답을 보낸 뒤 단말 유닛을 다시 띄운다 (on_role = main.py systemctl try-restart, S15P31E111-221).
#    그 PUT 뒤에는(끝나기 전에 온 PUT 도) device.info 를 안 보낸다 — 옛 역할을 싣기 때문이다.  다시 뜬 백엔드가 새 역할로 보낸다.
#    on_role 이 예외를 내거나 RESTART_GIVE_UP_S 가 지나도 이 프로세스가 돌면 그때 보낸다 (_restart_failed · _restart_gave_up).
#    on_role 이 없는 회차(유닛 밖 노트북)는 위처럼 저장만 한다
# ⚠️ 언어는 저장하고 **바로 건다** (S15P31E111-203, on_lang = DeviceB.set_lang).  받아 적기 · 옮기기 · 합성 모델이
#    두 언어를 이미 올려 두어서 다시 띄울 까닭이 없다.  발언 중이면 다음 발언부터다 (device_b.py set_lang).
#    device.info 의 lang 은 새 값, configured 는 true 다.
#    명령 인자(--lang)와 부딪히면: 돌고 있는 동안은 **화면이 고른 값**이 이긴다 - 사람이 마지막으로 고른 값이다.
#    다시 띄우면 **명령 인자**가 이긴다 (apply_config, -194 그대로).  그래서 단말은 backend.env 에 --lang 을 두지 않는다.
#    ⚠️ infra/systemd/e111-backend.service:20 의 예가 --lang en 이다.  그대로 두면 다시 띄울 때 화면에서 고른 언어가 풀린다.
#    그때는 PUT 때와 시작할 때 경고 한 줄씩 남는다 (아래 _put_config · main.py parse_args).
#
# 설정 파일 쓰기 규칙은 infra/device-config.md §3 이다.
#   규칙 3  같은 폴더에 device.json.tmp → fsync → os.replace.  바꿔 넣은 이름도 남게 폴더까지 fsync 한다
#   규칙 6  파일 0600 · 폴더 0700
#   role · lang · updated_at · app_version 만 바꾸고 schema · device_id 와 모르는 키는 그대로 둔다.
#   같은 규칙으로 쓰는 곳이 하나 더 있다: infra/scripts/e111 의 cmd_role.
#
# ⚠️ 이 파일은 control/ 을 import 하지 않는다 (contract/events.py 「패키지 배치와 실행」).
#    설정 경로 · 읽는 함수(control/settings.py read_config) · 허용값은 main.py 가 넘긴다.
#
# 쓰기는 **루프 스레드에서 동기로** 한다.  읽기 → 비교 → 쓰기 사이에 await 가 없어서 PUT 둘이
# 겹쳐도 하나씩 끝난다 — .tmp 하나를 두 요청이 같이 쓰는 일이 없다.  파일이 작아서 막히는 시간은 fsync 두 번(파일 · 폴더)이다.
# 대화 기록 읽기는 커질 수 있어서 스레드로 넘긴다 (asyncio.to_thread).  읽기 전용이라 겹쳐도 된다.

import asyncio
import json
import logging
import os
import sqlite3
from datetime import datetime
from pathlib import Path

from aiohttp import web

_log = logging.getLogger(__name__)

SCHEMA = 1  # infra/device-config.md §3. control/settings.py SCHEMA 와 같아야 한다 (시험이 맞춰 본다)
CONFIG = "/api/config"
LOG = "/api/log"
QUIT = "/api/quit"  # 설정 화면 「종료」 (S15P31E111-217 화면 → -224 백엔드)
QUIT_DELAY_S = 0.5  # 200 을 답한 뒤 이만큼 지나서 끈다 — 답이 화면에 닿을 시간.  역할이 바뀐 PUT 뒤 on_role 도 같은 값 (S15P31E111-221)
# on_role 을 부르고 이만큼 지나도 이 프로세스가 살아 있으면 다시 띄우기가 안 된 것으로 본다 (S15P31E111-221).
# on_role(systemctl --no-block)은 작업을 못 걸어도 예외를 안 낸다.  단말 유닛 TimeoutStopSec(5초) 뒤 SIGKILL 보다 넉넉히 길게
RESTART_GIVE_UP_S = 10.0

SESSION_KEYS = ("id", "started", "ended")
LINE_KEYS = ("n", "session", "at", "kind", "sender", "turn", "idx", "lang", "text", "heard", "local_id")


class SaveError(Exception):
    """설정 파일을 못 썼다.  PUT 은 500 으로 답한다."""


def write_config(path, role, lang, *, device_no, app_version, read_config, voice=None):
    """설정 파일에 role · lang · voice 가운데 None 이 아닌 것만 쓴다.  썼으면 True, 이미 같은 값이라 안 썼으면 False.
    voice 가 None 이면 그 칸은 건드리지 않는다 (옛 화면 · 스크립트가 role · lang 만 보낼 때).
    role · lang 이 None 이면 그 둘을 건드리지 않는다 (목소리만 바꾸는 PUT — 첫 부팅 단말에 role · lang 이 생기면 안 된다,
    !125 리뷰).

    read_config 는 control/settings.py 의 read_config 다 — ({인자 이름: 값}, 문제) 를 돌려준다.
    파일이 깨져서 읽기가 무시한 회차(§3 규칙 4 가 설정 화면으로 보내는 단말)도 여기서 다시 세운다.
      JSON 이 아니거나 schema 가 다르면   옛 내용을 버리고 새로 쓴다
      schema 는 맞는데 값 하나가 틀리면    원문을 지킨다.  role · lang 은 덮고, device_id 가 글자가 아니면 그것만 바꾼다
      있는데 못 읽으면(권한 · 남의 소유)    덮지 않는다.  SaveError
    ⚠️ 값 하나가 틀렸다고 통째로 버리면 device_id 와 모르는 키까지 같이 사라진다.
    device_id 를 채울 때는 지금 돌고 있는 단말 번호(device_no)다.

    ⚠️ 못 읽거나 못 쓰면 SaveError.  .tmp 는 지우고 나간다 — 남겨 두면 다음 쓰기가 그 위에 쓰긴 하지만
       「반쯤 쓴 설정」이 폴더에 보이게 된다.
    """
    path = Path(path)
    got, problem = read_config(path)
    if problem is None and all(value is None or got.get(key) == value
                               for key, value in (("role", role), ("lang", lang), ("voice", voice))):
        return False  # 같은 값이다.  Join 을 여러 번 눌러도 파일 · updated_at 이 그대로다
    try:
        data = _raw(path)
    except OSError as exc:
        # ⚠️ 있는데 못 읽는 파일(권한 · 남의 소유)은 덮지 않는다.  다시 세우면 device_id 와 모르는 키가 소리 없이 사라진다
        raise SaveError(f"{path} 를 못 읽어 덮지 않았다: {type(exc).__name__}: {exc}") from exc
    data.setdefault("schema", SCHEMA)
    if not isinstance(data.get("device_id"), str) or not data["device_id"]:
        data["device_id"] = device_no  # 없거나 틀린 값이면 읽기가 또 무시한다.  그대로 두면 다시 세운 파일도 깨진 파일이다
    data.update({key: value for key, value in (("role", role), ("lang", lang), ("voice", voice)) if value is not None})
    data.update(app_version=app_version,
                # §3 표의 모양(ISO 8601, +09:00)이다.  strftime %z 는 +0900 으로 콜론이 빠진다.
                # infra/scripts/e111 cmd_role 과 같은 식이라 누가 마지막에 썼든 모양이 같다.  로그용이고 시계는 안 믿는다
                updated_at=datetime.now().astimezone().isoformat(timespec="seconds"))
    tmp = path.with_name(path.name + ".tmp")
    try:
        if not path.parent.is_dir():
            # ⚠️ 폴더 권한은 **새로 만들 때만** 준다.  있는 폴더(XDG_CONFIG_HOME 을 남의 폴더로 준 회차)를 바꾸면 안 된다.
            #    session_log.py 와 같은 규칙이다
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # 0600 으로 연다.  open() 으로 만들면 umask 를 따라 0644 가 되고, 그 사이에 남이 읽을 틈이 생긴다
        # O_NOFOLLOW — 폴더가 남의 것일 수 있다(위 주석).  거기 심긴 심볼릭 링크 .tmp 를 따라가 다른 파일을 덮지 않게
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            # ⚠️ 권한은 **바꿔 넣기 전에** .tmp 에 맞춘다.  os.open 의 0o600 은 새로 만들 때만 먹는다(남은 .tmp 는 그대로).
            #    바꿔 넣은 뒤에 chmod 하면, 그게 실패할 때 새 설정은 이미 들어갔는데 500 으로 답하게 된다
            os.fchmod(f.fileno(), 0o600)
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError as exc:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass  # 폴더에 못 쓰는 회차면 지우기도 못 한다.  원래 예외를 올린다
        raise SaveError(f"{path}: {type(exc).__name__}: {exc}") from exc
    _sync_dir(path.parent)
    return True


def _sync_dir(folder):
    """바꿔 넣은 이름(os.replace)까지 디스크에 남긴다 — 폴더를 fsync 한다.

    파일을 fsync 해도 「이 이름이 새 파일을 가리킨다」는 폴더 쪽 기록은 따로다.  안 하면 저장 직후
    전원이 나갔을 때 옛 설정으로 뜰 수 있다.
    ⚠️ 실패해도 SaveError 로 안 올린다.  새 설정은 이미 들어갔다 — 여기서 500 을 주면 화면이 「저장 실패」를 보인다.
    """
    try:
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError as exc:
        _log.warning("설정 폴더를 fsync 하지 못했다 (%s: %s). 저장은 됐다", type(exc).__name__, exc)


def _raw(path):
    """설정 파일 원문 사전.  없거나 JSON 객체가 아니거나 schema 가 다르면 빈 사전.
    있는데 못 읽으면(FileNotFoundError 밖의 OSError) 그대로 올린다 — write_config 가 500 으로 바꾼다.

    ⚠️ read_config 는 아는 키만 돌려준다.  쓰기는 모르는 키(updated_at · 다음 판에 생길 키)까지
       지켜야 해서 원문을 한 번 더 읽는다.  두 번 읽는 사이에 파일이 바뀌면 빈 사전으로 새로 쓴다.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}  # 깨진 파일이다.  다시 세운다 (§3 규칙 4)
    return data if isinstance(data, dict) and data.get("schema") == SCHEMA else {}


def read_log(path, session=None):
    """대화 기록(device/session_log.py)을 읽어 {sessions, lines} 로.  **읽기 전용 연결**이다.

    WAL 모드라 기록 스레드가 쓰는 중에도 읽힌다 — 읽는 쪽은 그때까지 커밋된 행을 본다.
    파일이 없거나 표가 아직 없으면(SessionLog 가 빈 파일을 먼저 만들고 표는 기록 스레드가 만든다)
    빈 목록이다.  그 밖의 sqlite3 오류는 그대로 올린다 — 500 이다.
    """
    path = Path(path)
    if not path.is_file():
        return {"sessions": [], "lines": []}
    db = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)
    try:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"sessions", "lines"} <= tables:
            return {"sessions": [], "lines": []}
        where, params = ("WHERE id = ?", (session,)) if session is not None else ("", ())
        sessions = db.execute(f"SELECT {', '.join(SESSION_KEYS)} FROM sessions {where} ORDER BY started", params).fetchall()
        where = "WHERE session = ?" if session is not None else ""
        lines = db.execute(f"SELECT {', '.join(LINE_KEYS)} FROM lines {where} ORDER BY n", params).fetchall()
    finally:
        db.close()
    return {"sessions": [dict(zip(SESSION_KEYS, row)) for row in sessions],
            "lines": [dict(zip(LINE_KEYS, row)) for row in lines]}


class RestApi:
    """/api/* 라우트 묶음.  main.py 가 진짜 B 회차에 하나 만들어 화면 앱 서버에 단다.

    config_path · read_config  설정 파일 자리와 읽는 함수 (control/settings.py config_path · read_config)
    device_no · role · lang    지금 돌고 있는 값.  파일에 아직 없는 칸은 GET 이 이것으로 채운다
    roles · langs              받을 수 있는 값.  langs 는 GET 에도 그대로 실린다
    app_version                파일에 같이 적는 백엔드 버전 (control/device_info.py APP_VERSION)
    screen                     ScreenServer.  저장 뒤 configured=true 인 device.info 를 다시 보낸다.  None 이면 안 보낸다
    log_path                   대화 기록 파일.  None 이면(기록을 끈 회차) /api/log 는 빈 목록이다
    voices · voice · apply_voice  합성 목소리 (S15P31E111-209 후속). voices 는 받을 수 있는 값, voice 는 지금 값(없으면 None),
                               apply_voice(값) 은 저장 직후 단말에 넣는 함수 (DeviceB.set_voice: 다음 문장부터 실어 보낸다). None 이면 저장만 한다
    pinned                     명령 인자(--role · --lang)로 받은 칸 이름들 (device/configured.py given_args).
                               ⚠️ 시작할 때 **명령 인자가 파일보다 앞선다** (control/settings.py apply_config).
                               그 칸은 파일에 저장해도 다시 띄운 뒤에 적용되지 않는다 — GET 은 인자 값을 보이고,
                               PUT 은 저장은 하되 경고를 남긴다.  단말 유닛은 backend.env 의 E111_BACKEND_ARGS 로
                               인자를 받을 수 있다 (infra/systemd/e111-backend.service:20 의 예가 --lang en)
                               ⚠️ 언어는 인자로 받았어도 on_lang 으로 **지금** 건다 (머리 「언어는 바로 건다」).
                               그래서 role · lang 은 「시작할 때 값」이다 — 바꾼 뒤 지금 언어는 device.info 가 보인다
    on_lang                    저장한 언어를 지금 돌고 있는 단말에 거는 함수 (DeviceB.set_lang, S15P31E111-203).
                               **루프 스레드**에서 부른다.  None 이면 저장만 한다
    quit                       설정 화면 「종료」가 부르는 함수 (S15P31E111-224, main.py _systemctl stop: 화면 앱 · 백엔드 유닛을
                               같이 멈춘다).  POST /api/quit 이 200 을 답한 뒤 QUIT_DELAY_S 지나서 루프 스레드에서 부른다.
                               None 이면(유닛 밖에서 띄운 노트북 회차) 404 — 화면은 「아직 이 단말에서 종료할 수 없습니다」로 받는다
    on_role                    역할이 바뀐 PUT 뒤에 백엔드 유닛을 다시 띄우는 함수 (S15P31E111-221, main.py _systemctl try-restart).
                               역할은 시작할 때 한 번 읽으므로(control/node.py) 다시 띄워야 바뀐다.
                               PUT 이 200 이고 **role 칸이 왔고** 다시 띄우면 돌 역할(답의 몸통 role)이 지금 역할과 다를 때만,
                               답을 보낸 뒤 QUIT_DELAY_S 지나서 루프 스레드에서 **한 번** 부른다(그 사이 온 PUT 은 다시 안 건다).
                               그래서 언어만 · 목소리만 · 같은 역할 ·
                               명령 인자 --role(몸통 role = 인자 값) · 400 · 500 이면 안 부른다.  None 이면 저장만 한다(노트북 회차)
    """

    def __init__(self, *, config_path, read_config, device_no, role, lang, roles, langs, app_version,
                 screen=None, log_path=None, pinned=(), voices=(), voice=None, apply_voice=None,
                 on_lang=None, quit=None, on_role=None):
        self.config_path = Path(config_path)
        self._read_config = read_config
        self.device_no = device_no
        self.role = role
        self.lang = lang
        self.roles = tuple(roles)
        self.langs = tuple(langs)
        self.app_version = app_version
        self.screen = screen
        self.log_path = Path(log_path) if log_path is not None else None
        self.pinned = frozenset(pinned)
        self.voices = tuple(voices)
        self.voice = voice
        self._apply_voice = apply_voice
        self._on_lang = on_lang
        self._quit = quit
        self._on_role = on_role
        self._restarting = False  # on_role 을 걸어 두었다 — 끝나기 전까지 device.info 를 안 보내고 다시 걸지 않는다
        self._restart_try = 0  # 몇 번째 다시 띄우기인가 — 지난 시도의 포기 타이머가 새 시도를 되돌리지 않게

    def attach(self, app):
        """화면 앱 서버에 /api/* 를 단다.  /ws 와 같은 자리에서 한 번.

        ⚠️ 정적 파일 라우트(add_static("/"))와 순서를 다투지 않는다.  aiohttp 3.10 부터 주소를
           뒤에서부터 잘라 가며 찾아서 /api/config 가 먼저 걸린다 (screen_ws.py attach 와 같은 이유).
           번들에 api/config 라는 파일을 둔 시험이 확인한다.
        """
        app.router.add_get(CONFIG, self._get_config)
        app.router.add_put(CONFIG, self._put_config)
        app.router.add_get(LOG, self._get_log)
        app.router.add_post(QUIT, self._post_quit)

    def current(self):
        """GET /api/config 의 몸통 — **다시 띄우면 돌 값**이다.

        칸마다  명령 인자로 받은 칸(pinned)이면 그 값  →  아니면 파일 값  →  파일에 없으면 지금 돌고 있는 값.
        파일이 깨졌으면(read_config 가 문제를 돌려주면) 파일 값은 없는 것으로 본다 — 깨진 파일 값을 화면에 안 보인다.
        """
        got, _problem = self._read_config(self.config_path)
        role = self.role if "role" in self.pinned else got.get("role", self.role)
        lang = self.lang if "lang" in self.pinned else got.get("lang", self.lang)
        return {"deviceNo": self.device_no, "role": role, "lang": lang, "langs": list(self.langs),
                "voice": got.get("voice", self.voice)}

    async def _get_config(self, _request):
        return web.json_response(self.current())

    async def _put_config(self, request):
        try:
            body = await request.json()
        except (ValueError, LookupError):
            # ValueError — 깨진 JSON(JSONDecodeError) · 글자 디코딩 실패(UnicodeDecodeError) 둘 다 이것의 자식이다.
            # LookupError — Content-Type 의 charset 이 없는 이름일 때.  안 받으면 aiohttp 가 글자 500 으로 답한다
            return _error(400, "JSON 이 아니다")
        if not isinstance(body, dict):
            return _error(400, "JSON 객체가 아니다")
        if not any(k in body for k in ("role", "lang", "voice")):
            return _error(400, "role · lang · voice 중 하나는 있어야 한다")
        # 목소리만 왔나.  그러면 role · lang 은 파일에도 화면에도 안 건드린다 — 첫 부팅 단말이 configured 가 되거나
        # 설정 화면에서 고른 역할·언어가 돌고 있는 값으로 되돌아가면 안 된다 (!125 리뷰).  configured 는 role · lang 의 일이다
        voice_only = "role" not in body and "lang" not in body
        now = self.current()  # 빠진 칸은 지금 값으로 — 검사만 한다.  목소리만 왔으면 저장하지 않는다 (voice_only)
        role, lang, voice = body.get("role", now["role"]), body.get("lang", now["lang"]), body.get("voice")
        if role not in self.roles:
            return _error(400, f"role 은 {' · '.join(self.roles)} 중 하나")
        if lang not in self.langs:
            return _error(400, f"lang 은 {' · '.join(self.langs)} 중 하나")
        if voice is not None and voice not in self.voices:
            return _error(400, f"voice 는 {' · '.join(self.voices) or '(받지 않음)'} 중 하나")
        try:
            wrote = write_config(self.config_path, None if voice_only else role, None if voice_only else lang,
                                 device_no=self.device_no, app_version=self.app_version, read_config=self._read_config,
                                 voice=voice)
        except SaveError as exc:
            _log.error("설정을 못 저장했다 (%s)", exc)
            return _error(500, "설정 파일을 못 썼다")
        if wrote and voice_only:
            _log.info("설정 저장: voice=%s (%s)", voice, self.config_path)
        elif wrote:
            _log.info("설정 저장: role=%s lang=%s voice=%s (%s). 언어 · 목소리는 지금 걸고, 역할은 다시 띄운 뒤부터 적용된다",
                      role, lang, voice, self.config_path)
        if voice is not None:
            self.voice = voice
            if self._apply_voice is not None:
                self._apply_voice(voice)  # 목소리는 바로 바뀐다 — 다음 구부터
        shadowed = [f"--{name} {getattr(self, name)}" for name, value in (("role", role), ("lang", lang))
                    if name in self.pinned and getattr(self, name) != value]
        if shadowed:
            # 저장은 한다 — 인자를 빼고 다시 띄우면 적용된다.  답의 몸통(current)이 인자 값을 보이므로 화면도 알 수 있다
            # 언어는 아래에서 지금 걸리지만 다시 띄우면 인자 값으로 돌아간다 (머리 「언어는 바로 건다」)
            _log.warning("명령 인자 %s 가 설정 파일보다 앞선다. 다시 띄우면 인자 값으로 돈다 - "
                         "화면에서 고른 값을 남기려면 backend.env 의 E111_BACKEND_ARGS 에서 인자를 뺀다",
                         " · ".join(shadowed))
        # ⚠️ 저장에 **성공한 뒤에만** 건다.  못 썼으면(500) 화면은 「저장 실패」를 보이는데 언어만 바뀌어 있으면 안 된다.
        #    파일이 이미 같은 값이라 안 썼어도(wrote=False) 건다 — 인자로 다른 언어가 돌고 있을 수 있다
        # ⚠️ **lang 칸이 왔을 때만** 건다.  빠진 칸은 current() 로 채우는데, 인자로 받은 언어면 그것은
        #    「다시 띄운 뒤 값」이다.  역할만 보낸 PUT 이 화면에서 고른 지금 언어를 인자 값으로 되돌리면 안 된다
        if "lang" in body and self._on_lang is not None:
            self._on_lang(lang)
        answer = self.current()
        # ⚠️ device.info 는 **옛 역할**을 싣는다.  끝내기 전에 보내면 화면이 고른 역할 화면을 옛 화면으로 되돌렸다가
        #    다시 뜬 뒤에 또 바꾼다 (화면 앱은 device.info 의 role 로 화면을 고른다).  다시 뜬 백엔드가 새 역할로 보낸다
        if self._restarting:
            # 이미 끝내기를 걸어 둔 뒤에 온 PUT (QUIT_DELAY_S 안).  저장은 했다 — 다시 뜨면 이 값으로 돈다.  한 번만 끝낸다
            _log.info("끝내기를 걸어 둔 뒤의 저장이다. device.info 는 다시 뜬 뒤에 간다")
        elif self._on_role is not None and "role" in body and answer["role"] != self.role:
            # ⚠️ **role 칸이 온 PUT 만** 본다.  파일 역할이 이미 지금과 다른 단말(끝내기가 실패했거나 파일을 손으로 고쳤다)에서
            #    언어만 · 목소리만 바꾼 PUT 이 세션 도중에 백엔드를 끝내면 안 된다
            # 역할이 바뀌었다 — 답을 먼저 보내고 끝낸다
            self._restarting = True
            self._restart_try += 1
            self._call_later(self._on_role, "역할을 바꾸려고 다시 띄우는 함수가 예외를 냈다", self._restart_failed)
            try_no = self._restart_try
            asyncio.get_running_loop().call_later(QUIT_DELAY_S + RESTART_GIVE_UP_S, self._restart_gave_up, try_no)
            _log.warning("역할이 %s → %s 로 바뀌었다. %.1f초 뒤 단말 유닛을 다시 띄운다",
                         self.role, answer["role"], QUIT_DELAY_S)
        elif self.screen is not None and not voice_only:
            self.screen.mark_configured()  # device.info 한 번. 위에서 건 언어를 싣는다
        return web.json_response(answer)

    def _restart_failed(self):
        """다시 띄우기가 안 됐다 — 백엔드가 그대로 돈다.  미뤄 둔 device.info 를 보내고 걸어 둔 표시를 푼다.
        안 그러면 첫 부팅 단말의 화면이 configured=true 를 못 받아 설정 화면에 남고, 다음 역할 PUT 도 다시 띄우지 않는다.
        on_role 이 예외를 냈을 때(_call_later) 와 RESTART_GIVE_UP_S 가 지났을 때(_restart_gave_up) 부른다."""
        self._restarting = False
        if self.screen is not None:
            self.screen.mark_configured()

    def _restart_gave_up(self, try_no):
        """on_role 을 부르고 RESTART_GIVE_UP_S 가 지났는데 이 프로세스가 돈다 — systemctl 이 조용히 실패했다.
        그 사이 실패로 이미 풀었거나(_restart_failed) 새로 걸었으면(try_no 가 다르다) 아무것도 안 한다."""
        if not self._restarting or try_no != self._restart_try:
            return
        _log.error("다시 띄우기를 걸고 %.0f초가 지나도 백엔드가 그대로 돈다. 역할은 저장만 됐다", RESTART_GIVE_UP_S)
        try:
            self._restart_failed()
        except Exception:  # noqa: BLE001 - 뒷수습이 루프를 깨지 않는다
            _log.exception("다시 띄우기를 포기한 뒤 device.info 를 못 보냈다")

    @staticmethod
    def _call_later(fn, failed, on_error=None):
        """답을 보낸 뒤 QUIT_DELAY_S 지나서 루프 스레드에서 fn 을 부른다.  예외는 로그로 막아 루프를 지킨다 (그 뒤 on_error)."""
        def go():
            try:
                fn()
            except Exception:  # noqa: BLE001 - 무엇을 내든 루프는 지킨다
                _log.exception(failed)
                if on_error is None:
                    return
                try:
                    on_error()
                except Exception:  # noqa: BLE001 - 뒷수습도 루프를 깨지 않는다
                    _log.exception("%s - 뒷수습도 예외를 냈다", failed)

        asyncio.get_running_loop().call_later(QUIT_DELAY_S, go)

    async def _post_quit(self, _request):
        """POST /api/quit — 설정 화면 「종료」 (S15P31E111-224).  200 을 **먼저** 답하고 QUIT_DELAY_S 뒤에 끄는 함수를 부른다.

        끄는 함수는 이 프로세스까지 멈추므로(main.py _systemctl stop: e111-backend 유닛) 답을 보낸 뒤에 불러야 화면이 「종료하는 중…」을
        받는다.  그 뒤 연결이 끊기면 화면의 연결 중 덮개가 이어 받는다 (frontend quitApp.ts).  quit 이 없으면 404 — 화면 규칙이
        404 · 405 를 「아직 이 단말에서 종료할 수 없다」로 본다.
        """
        if self._quit is None:
            return _error(404, "이 단말에서는 끌 수 없다")

        # 못 끈 것은 로그로 남고 화면은 시한 뒤 「종료하지 못했습니다」
        self._call_later(self._quit, "끄는 함수가 예외를 냈다")
        _log.warning("설정 화면에서 종료를 눌렀다. %.1f초 뒤 끈다", QUIT_DELAY_S)
        return web.json_response({"ok": True})

    async def _get_log(self, request):
        session = request.query.get("session") or None  # 빈 ?session= 은 거르지 않는다 (빈 목록으로 답하지 않게)
        if self.log_path is None:
            return web.json_response({"sessions": [], "lines": []})
        try:
            # JSON 글자로 바꾸는 것까지 스레드에서 한다.  기록이 길면 json.dumps 도 루프를 막는다
            text = await asyncio.to_thread(lambda: json.dumps(read_log(self.log_path, session), ensure_ascii=False))
        except sqlite3.Error as exc:
            _log.error("대화 기록을 못 읽었다 (%s: %s)", type(exc).__name__, exc)
            return _error(500, "대화 기록을 못 읽었다")
        return web.Response(text=text, content_type="application/json")


def _error(status, reason):
    return web.json_response({"error": reason}, status=status)
