# 설정 저장과 대화 기록 내보내기 REST API (S15P31E111-194, device/rest_api.py)
#
# 설정 파일 쓰기   원자적 쓰기 · 폴더 fsync · schema · device_id · 모르는 키 보존 · 권한(바꿔 넣기 전) · 같은 값이면 안 쓴다 ·
#                 첫 부팅 파일 · 깨진 파일 · 값 하나만 틀린 파일 · 못 쓰는 폴더
# HTTP           GET · PUT 200 · 400 셋 · 500 · 화면 device.info · 정적 라우트보다 먼저
# 언어 바로 걸기    저장 뒤 on_lang · device.info 한 번 · 400 · 500 이면 안 건다 · 인자로 받은 언어 (S15P31E111-203)
# 대화 기록        전부 · 한 세션 · 파일 없음 · 표 없음 · 기록 중에 읽기
# 역할 바뀌면 끝내기  200 뒤 on_role 한 번 · device.info 안 보냄 · 양쪽 방향 · 안 끝내는 경우 · role 없는 PUT · 끝나기 전 PUT · 끝내기 실패 · 조용한 실패 뒤 포기 (S15P31E111-221)
#
# 읽는 함수는 진짜 control/settings.py read_config 를 쓴다 — 쓴 파일을 읽기가 그대로 받아야 해서다.

import asyncio
import json
import logging
import os
import re
import sqlite3
import stat
import threading
import time
from datetime import datetime

import pytest
from aiohttp import ClientSession, web

import httpd
from control import settings
from device.rest_api import CONFIG, LOG, RestApi, SaveError, read_log, write_config
from device.screen_ws import MODERATOR, PARTICIPANT, ScreenServer
from device.session_log import SessionLog

ME = "ssafy-03"
VERSION = "9.9.9"
WAIT_S = 2.0


def first_boot(path):
    """인프라가 굽거나 복제한 직후의 파일 — device_id 만 있고 role · lang 이 없다 (§3 규칙 4)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": 1, "device_id": ME}), encoding="utf-8")
    return path


def configured_file(path, role=PARTICIPANT, lang="ko", **extra):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"schema": 1, "device_id": ME, "role": role, "lang": lang, "updated_at": "2026-10-20T14:05:12+09:00",
            "app_version": "0.0.1", **extra}
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def save(path, role, lang):
    return write_config(path, role, lang, device_no=ME, app_version=VERSION, read_config=settings.read_config)


def api(config, *, screen=None, log_path=None, role=PARTICIPANT, lang="ko", pinned=(), voice=None, apply_voice=None,
        on_lang=None, quit=None, on_role=None):
    return RestApi(config_path=config, read_config=settings.read_config, device_no=ME, role=role, lang=lang,
                   roles=settings.FIELDS["role"][1], langs=settings.FIELDS["lang"][1], app_version=VERSION,
                   screen=screen, log_path=log_path, pinned=pinned,
                   voices=settings.FIELDS["voice"][1], voice=voice, apply_voice=apply_voice, on_lang=on_lang, quit=quit,
                   on_role=on_role)


def serve(rest, scenario, *, bundle=None, screen=None):
    """rest 를 단 서버를 띄우고 scenario(call, session, base) 를 돌린다.

    bundle 을 주면 진짜 화면 앱 서버(httpd.start)에 단다 — 정적 라우트와 같이 서는 회차다.
    screen 을 주면 /ws 도 같이 단다 (main.py _routes 와 같은 모양).
    """

    def attach(app):
        if screen is not None:
            screen.attach(app)
        rest.attach(app)

    async def main():
        if bundle is not None:
            runner = await httpd.start(bundle, port=0, host="127.0.0.1", log=lambda _line: None, ws=attach)
        else:
            app = web.Application()
            attach(app)
            runner = web.AppRunner(app, access_log=None)
            await runner.setup()
            await web.TCPSite(runner, "127.0.0.1", 0).start()
        base = f"http://127.0.0.1:{runner.addresses[0][1]}"
        if screen is not None:
            screen.start(lambda _event: None)
        try:
            async with ClientSession() as session:
                async def call(method, path, **kw):
                    async with session.request(method, base + path, **kw) as r:
                        text = await r.text()
                        try:
                            return r.status, json.loads(text)
                        except ValueError:
                            return r.status, text

                return await scenario(call, session, base)
        finally:
            if screen is not None:
                screen.close()
            await runner.cleanup()

    return asyncio.run(main())


def run(rest, *requests, **kw):
    """요청을 차례로 보내고 (상태, 몸통) 목록을 준다."""

    async def scenario(call, _session, _base):
        return [await call(method, path, **opts) for method, path, opts in requests]

    return serve(rest, scenario, **kw)


# ---- 설정 파일 쓰기 ----


def test_schema_matches_the_reader():
    from device import rest_api
    assert rest_api.SCHEMA == settings.SCHEMA


def test_the_voice_names_match_the_number_table():
    """설정이 받는 목소리 이름(control/settings.py VOICES)과 번호표(device/device_b.py VOICE_SID)는 같아야 한다.
    한쪽만 늘리면 PUT 은 받는데 main 이 켤 때 VOICE_SID[voice] 에서 KeyError 로 멈춘다 (!125 리뷰)."""
    from device.device_b import VOICE_SID

    assert set(settings.FIELDS["voice"][1]) == set(VOICE_SID)


def test_save_writes_role_and_lang_and_keeps_schema_device_id_and_unknown_keys(tmp_path):
    path = configured_file(tmp_path / "e111" / "device.json", future_key={"a": 1})
    assert save(path, MODERATOR, "en") is True
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["schema"] == 1 and data["device_id"] == ME and data["future_key"] == {"a": 1}
    assert (data["role"], data["lang"], data["app_version"]) == (MODERATOR, "en", VERSION)
    assert data["updated_at"] != "2026-10-20T14:05:12+09:00"
    # §3 표의 모양 — ISO 8601, 콜론 있는 +HH:MM (infra/device-config.md · cmd_role 과 같다)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d", data["updated_at"])
    assert datetime.fromisoformat(data["updated_at"]).tzinfo is not None
    assert settings.read_config(path) == ({"name": ME, "role": MODERATOR, "lang": "en"}, None)


def test_save_leaves_no_tmp_and_uses_replace(tmp_path, monkeypatch):
    path = first_boot(tmp_path / "e111" / "device.json")
    replaced = []
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda src, dst: (replaced.append((str(src), str(dst))), real(src, dst)))
    save(path, PARTICIPANT, "ko")
    assert replaced == [(str(path) + ".tmp", str(path))]
    assert sorted(p.name for p in path.parent.iterdir()) == ["device.json"]


def test_save_fsyncs_before_replace(tmp_path, monkeypatch):
    path = first_boot(tmp_path / "e111" / "device.json")
    order = []
    real_fsync, real_replace = os.fsync, os.replace
    monkeypatch.setattr(os, "fsync", lambda fd: (order.append("fsync"), real_fsync(fd)))
    monkeypatch.setattr(os, "replace", lambda s, d: (order.append("replace"), real_replace(s, d)))
    save(path, PARTICIPANT, "en")
    assert order == ["fsync", "replace", "fsync"]  # 파일 → 바꿔 넣기 → 폴더


def test_saved_file_is_0600_and_a_new_folder_is_0700(tmp_path):
    path = tmp_path / "xdg" / "e111" / "device.json"
    save(path, PARTICIPANT, "ko")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_an_existing_folder_keeps_its_mode(tmp_path):
    folder = tmp_path / "e111"
    folder.mkdir(mode=0o755)
    os.chmod(folder, 0o755)
    save(folder / "device.json", PARTICIPANT, "ko")
    assert stat.S_IMODE(folder.stat().st_mode) == 0o755


def test_an_old_0644_file_becomes_0600(tmp_path):
    path = configured_file(tmp_path / "device.json")
    os.chmod(path, 0o644)
    save(path, MODERATOR, "ko")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_same_values_do_not_rewrite_the_file(tmp_path):
    path = configured_file(tmp_path / "device.json", MODERATOR, "en")
    before = path.read_bytes()
    os.utime(path, ns=(1_000_000_000, 1_000_000_000))
    assert save(path, MODERATOR, "en") is False
    assert path.read_bytes() == before
    assert path.stat().st_mtime_ns == 1_000_000_000


def test_first_boot_file_is_written_even_with_the_default_values(tmp_path):
    """기본값(참여자 · 한국어)과 같아도 파일에 없으면 쓴다. 안 쓰면 configured 가 끝내 false 로 남는다."""
    path = first_boot(tmp_path / "device.json")
    assert save(path, PARTICIPANT, "ko") is True
    assert settings.read_config(path)[0] == {"name": ME, "role": PARTICIPANT, "lang": "ko"}


def test_missing_file_is_created_with_schema_and_this_device_id(tmp_path):
    path = tmp_path / "e111" / "device.json"
    save(path, PARTICIPANT, "en")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert (data["schema"], data["device_id"]) == (1, ME)


@pytest.mark.parametrize("broken", ["{not json", "[1, 2]", json.dumps({"schema": 2, "device_id": "x"}),
                                    json.dumps({"schema": 1, "device_id": ME, "role": "boss"})])
def test_broken_file_is_replaced_by_a_fresh_one(tmp_path, broken):
    """깨진 파일 · schema 가 다른 파일 · 값이 틀린 파일은 읽기가 통째로 무시한다. 새로 써서 다시 세운다."""
    path = tmp_path / "device.json"
    path.write_text(broken, encoding="utf-8")
    assert save(path, MODERATOR, "ko") is True
    got, problem = settings.read_config(path)
    assert problem is None and got == {"name": ME, "role": MODERATOR, "lang": "ko"}


def test_one_bad_value_keeps_device_id_and_unknown_keys(tmp_path):
    """schema 는 맞고 값 하나만 틀린 파일. 읽기는 통째로 무시하지만, 다시 쓸 때 원문을 버리지 않는다."""
    path = tmp_path / "device.json"
    path.write_text(json.dumps({"schema": 1, "device_id": "ssafy-07", "role": "host", "extra": [1]}), encoding="utf-8")
    assert settings.read_config(path)[1] is not None
    save(path, MODERATOR, "en")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert (data["device_id"], data["extra"], data["role"]) == ("ssafy-07", [1], MODERATOR)
    assert settings.read_config(path) == ({"name": "ssafy-07", "role": MODERATOR, "lang": "en"}, None)


@pytest.mark.parametrize("bad", [7, "", None])
def test_a_bad_device_id_is_replaced_so_the_new_file_reads_back(tmp_path, bad):
    path = tmp_path / "device.json"
    path.write_text(json.dumps({"schema": 1, "device_id": bad, "role": PARTICIPANT, "lang": "ko"}), encoding="utf-8")
    save(path, MODERATOR, "ko")
    got, problem = settings.read_config(path)
    assert problem is None and got["name"] == ME


def test_a_leftover_0644_tmp_still_yields_a_0600_file(tmp_path):
    """os.open 의 0o600 은 새로 만들 때만 먹는다. 남은 .tmp 를 다시 써도 0600 이어야 한다."""
    path = configured_file(tmp_path / "device.json")
    tmp = tmp_path / "device.json.tmp"
    tmp.write_text("old", encoding="utf-8")
    os.chmod(tmp, 0o644)
    save(path, MODERATOR, "en")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert not tmp.exists()


def test_permissions_are_set_before_the_replace(tmp_path, monkeypatch):
    """바꿔 넣은 뒤에는 chmod 하지 않는다 - 그게 실패하면 저장은 됐는데 500 으로 답하게 된다."""
    path = configured_file(tmp_path / "device.json")
    order = []
    real_fchmod, real_replace = os.fchmod, os.replace
    monkeypatch.setattr(os, "fchmod", lambda fd, mode: (order.append("fchmod"), real_fchmod(fd, mode)))
    monkeypatch.setattr(os, "replace", lambda s, d: (order.append("replace"), real_replace(s, d)))
    monkeypatch.setattr(os, "chmod", lambda *_a, **_k: pytest.fail("바꿔 넣은 뒤 chmod 를 불렀다"))
    save(path, MODERATOR, "en")
    assert order == ["fchmod", "replace"]


def test_the_folder_is_fsynced_after_the_replace(tmp_path, monkeypatch):
    path = configured_file(tmp_path / "device.json")
    synced = []
    real_fsync, real_replace = os.fsync, os.replace
    monkeypatch.setattr(os, "replace", lambda s, d: (synced.append("replace"), real_replace(s, d)))
    monkeypatch.setattr(os, "fsync", lambda fd: (synced.append("dir" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file"),
                                                 real_fsync(fd)))
    save(path, MODERATOR, "en")
    assert synced == ["file", "replace", "dir"]


def test_a_failed_folder_fsync_is_logged_not_a_save_error(tmp_path, monkeypatch, caplog):
    path = configured_file(tmp_path / "device.json")
    real_fsync = os.fsync

    def fsync(fd):
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError(5, "Input/output error")
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", fsync)
    with caplog.at_level("WARNING", logger="device.rest_api"):
        assert save(path, MODERATOR, "en") is True
    assert settings.read_config(path)[0]["role"] == MODERATOR
    assert "fsync" in caplog.text


def test_an_unreadable_file_is_not_overwritten(tmp_path):
    """있는데 못 읽는 파일은 덮지 않는다 - 다시 세우면 device_id 와 모르는 키가 소리 없이 사라진다."""
    path = configured_file(tmp_path / "device.json", extra="keep")
    before = path.read_bytes()
    os.chmod(path, 0o000)
    try:
        if os.access(path, os.R_OK):
            pytest.skip("root 로 돌면 권한이 안 막는다")
        with pytest.raises(SaveError):
            save(path, MODERATOR, "en")
    finally:
        os.chmod(path, 0o600)
    assert path.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["device.json"]


def test_unwritable_folder_raises_save_error_and_leaves_no_tmp(tmp_path):
    folder = tmp_path / "e111"
    path = configured_file(folder / "device.json")
    before = path.read_bytes()
    os.chmod(folder, 0o500)
    try:
        if os.access(folder, os.W_OK):
            pytest.skip("root 로 돌면 권한이 안 막는다")
        with pytest.raises(SaveError):
            save(path, MODERATOR, "en")
    finally:
        os.chmod(folder, 0o700)
    assert path.read_bytes() == before
    assert sorted(p.name for p in folder.iterdir()) == ["device.json"]


def test_a_failure_after_the_tmp_is_written_removes_the_tmp(tmp_path, monkeypatch):
    path = configured_file(tmp_path / "device.json")

    def fail(_src, _dst):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(SaveError):
        save(path, MODERATOR, "en")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["device.json"]


# ---- HTTP ----


def test_get_config_reads_the_file_and_lists_langs(tmp_path):
    path = configured_file(tmp_path / "device.json", MODERATOR, "en")
    [(status, body)] = run(api(path), ("GET", CONFIG, {}))
    assert status == 200
    assert body == {"deviceNo": ME, "role": MODERATOR, "lang": "en", "langs": list(settings.FIELDS["lang"][1]), "voice": None}


def test_get_config_fills_missing_fields_with_the_running_values(tmp_path):
    path = first_boot(tmp_path / "device.json")
    [(_status, body)] = run(api(path, role=MODERATOR, lang="en"), ("GET", CONFIG, {}))
    assert (body["role"], body["lang"]) == (MODERATOR, "en")


def test_put_saves_and_get_reads_it_back(tmp_path):
    path = first_boot(tmp_path / "device.json")
    got = run(api(path), ("PUT", CONFIG, {"json": {"role": MODERATOR, "lang": "en"}}), ("GET", CONFIG, {}))
    assert got[0][0] == 200
    assert got[0][1] == got[1][1]
    assert (got[1][1]["role"], got[1][1]["lang"]) == (MODERATOR, "en")
    assert settings.read_config(path)[0] == {"name": ME, "role": MODERATOR, "lang": "en"}


@pytest.mark.parametrize("opts", [
    {"data": "{not json", "headers": {"Content-Type": "application/json"}},
    {"data": b"\xff\xfe", "headers": {"Content-Type": "application/json"}},
    {"data": ""},
    {"json": ["moderator", "en"]},
    {"json": {"role": "boss", "lang": "en"}},
    {"json": {"role": MODERATOR, "lang": "fr"}},
    {"json": {}},   # 아는 칸이 하나도 없다. role 만 보내는 것은 이제 된다 (lang 은 지금 값) — 목소리만 바꾸는 PUT 과 같은 규칙
])
def test_bad_put_is_400_and_does_not_touch_the_file(tmp_path, opts):
    path = configured_file(tmp_path / "device.json")
    before = path.read_bytes()
    [(status, body)] = run(api(path), ("PUT", CONFIG, opts))
    assert status == 400 and "error" in body
    assert path.read_bytes() == before


def test_an_unknown_charset_is_400_json_not_a_500(tmp_path):
    path = configured_file(tmp_path / "device.json")
    [(status, body)] = run(api(path), ("PUT", CONFIG, {"data": b'{"role": "moderator", "lang": "en"}',
                                                       "headers": {"Content-Type": "application/json; charset=nope"}}))
    assert status == 400 and "error" in body


def test_a_symlinked_tmp_is_not_followed(tmp_path):
    path = configured_file(tmp_path / "device.json")
    victim = tmp_path / "victim.txt"
    victim.write_text("keep", encoding="utf-8")
    (tmp_path / "device.json.tmp").symlink_to(victim)
    with pytest.raises(SaveError):
        save(path, MODERATOR, "en")
    assert victim.read_text(encoding="utf-8") == "keep"
    assert settings.read_config(path)[0]["role"] == PARTICIPANT


def test_put_that_cannot_write_is_500(tmp_path, monkeypatch):
    path = configured_file(tmp_path / "device.json")

    def fail(_src, _dst):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(os, "replace", fail)
    [(status, body)] = run(api(path), ("PUT", CONFIG, {"json": {"role": MODERATOR, "lang": "en"}}))
    assert status == 500 and "error" in body
    assert sorted(p.name for p in tmp_path.iterdir()) == ["device.json"]


def test_same_put_twice_keeps_the_file_and_updated_at(tmp_path):
    path = first_boot(tmp_path / "device.json")
    put = ("PUT", CONFIG, {"json": {"role": PARTICIPANT, "lang": "en"}})
    run(api(path), put)
    first = path.read_bytes()
    mtime = path.stat().st_mtime_ns
    [(status, _body)] = run(api(path), put)
    assert status == 200
    assert path.read_bytes() == first and path.stat().st_mtime_ns == mtime


def test_a_field_given_as_an_argument_wins_in_get(tmp_path):
    """시작할 때 명령 인자가 파일보다 앞선다 (control/settings.py apply_config). GET 은 다시 띄우면 돌 값을 보인다."""
    path = configured_file(tmp_path / "device.json", MODERATOR, "ko")
    [(_status, body)] = run(api(path, role=MODERATOR, lang="en", pinned={"lang"}), ("GET", CONFIG, {}))
    assert (body["role"], body["lang"]) == (MODERATOR, "en")


def test_put_of_a_pinned_field_saves_but_warns_and_answers_the_pinned_value(tmp_path, caplog):
    path = first_boot(tmp_path / "device.json")
    with caplog.at_level("WARNING", logger="device.rest_api"):
        [(status, body)] = run(api(path, lang="en", pinned={"lang"}),
                               ("PUT", CONFIG, {"json": {"role": MODERATOR, "lang": "ko"}}))
    assert status == 200
    assert (body["role"], body["lang"]) == (MODERATOR, "en")  # 다시 띄우면 돌 값
    assert settings.read_config(path)[0]["lang"] == "ko"      # 파일에는 저장했다
    assert "--lang en" in caplog.text


def test_put_of_a_pinned_field_with_the_same_value_does_not_warn(tmp_path, caplog):
    path = first_boot(tmp_path / "device.json")
    with caplog.at_level("WARNING", logger="device.rest_api"):
        run(api(path, lang="en", pinned={"lang"}), ("PUT", CONFIG, {"json": {"role": MODERATOR, "lang": "en"}}))
    assert "앞선다" not in caplog.text


async def _device_infos(ws, seconds=0.3):
    """이 동안 온 device.info 의 payload 목록."""
    got = []
    while True:
        try:
            body = await asyncio.wait_for(ws.receive_json(), seconds)
        except asyncio.TimeoutError:
            return got
        if body["type"] == "device.info":
            got.append(body["payload"])


def test_put_sends_device_info_with_configured_true_once_and_keeps_the_running_role(tmp_path):
    """첫 부팅 단말. 저장 뒤 configured 만 true 가 되고 role · lang 은 돌고 있는 값이다 (다시 띄운 뒤 적용)."""
    path = first_boot(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=False)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            before = await _device_infos(ws)
            status, _body = await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "en"})
            after = await _device_infos(ws)
        return before, status, after

    before, status, after = serve(api(path, screen=screen), scenario, screen=screen)
    assert [p["configured"] for p in before] == [False]
    assert status == 200
    assert after == [{"deviceNo": ME, "role": PARTICIPANT, "lang": "ko", "configured": True}]


def test_a_screen_that_joins_after_the_save_sees_configured_true(tmp_path):
    path = first_boot(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=False)

    async def scenario(call, session, base):
        await call("PUT", CONFIG, json={"role": PARTICIPANT, "lang": "ko"})
        async with session.ws_connect(base + "/ws") as ws:
            return await _device_infos(ws)

    assert [p["configured"] for p in serve(api(path, screen=screen), scenario, screen=screen)] == [True]


class Applied:
    """on_lang 자리 (DeviceB.set_lang 흉내). 받은 언어를 적고, 화면이 있으면 그 lang 을 바꾼다 - 진짜와 같게."""

    def __init__(self, screen=None):
        self.langs, self.screen = [], screen

    def __call__(self, lang):
        self.langs.append(lang)
        if self.screen is not None:
            self.screen.lang = lang


def test_put_applies_the_language_now_and_device_info_carries_it_once(tmp_path):
    """언어는 저장하고 바로 건다 (-203). device.info 는 한 번 - 새 언어와 configured=true. 역할은 다시 띄운 뒤다."""
    path = first_boot(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=False)
    applied = Applied(screen)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            await _device_infos(ws)
            status, _body = await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "en"})
            return status, await _device_infos(ws)

    status, after = serve(api(path, screen=screen, on_lang=applied), scenario, screen=screen)
    assert status == 200
    assert applied.langs == ["en"]
    assert after == [{"deviceNo": ME, "role": PARTICIPANT, "lang": "en", "configured": True}]
    assert settings.read_config(path)[0]["lang"] == "en"  # 다시 띄워도 남는다


@pytest.mark.parametrize("opts", [
    {"json": {"role": MODERATOR, "lang": "fr"}},
    {"json": {"role": MODERATOR, "lang": None}},
    {"json": {"role": MODERATOR, "lang": "EN"}},
])
def test_a_language_outside_ko_and_en_is_400_and_not_applied(tmp_path, opts):
    path = configured_file(tmp_path / "device.json")
    applied = Applied()
    [(status, _body)] = run(api(path, on_lang=applied), ("PUT", CONFIG, opts))
    assert status == 400
    assert applied.langs == []


def test_a_put_that_cannot_save_does_not_apply_the_language(tmp_path, monkeypatch):
    """500 이면 화면은 「저장 실패」를 보인다. 그런데 언어만 바뀌어 있으면 안 된다."""
    path = configured_file(tmp_path / "device.json")
    applied = Applied()

    def fail(_src, _dst):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(os, "replace", fail)
    [(status, _body)] = run(api(path, on_lang=applied), ("PUT", CONFIG, {"json": {"role": PARTICIPANT, "lang": "en"}}))
    assert status == 500
    assert applied.langs == []


def test_a_language_pinned_by_an_argument_is_applied_now_with_a_restart_warning(tmp_path, caplog):
    """돌고 있는 동안은 화면이 고른 값이 이긴다. 다시 띄우면 명령 인자가 이긴다 (rest_api.py 머리)."""
    path = first_boot(tmp_path / "device.json")
    applied = Applied()
    with caplog.at_level("WARNING", logger="device.rest_api"):
        [(status, body)] = run(api(path, lang="en", pinned={"lang"}, on_lang=applied),
                               ("PUT", CONFIG, {"json": {"role": PARTICIPANT, "lang": "ko"}}))
    assert status == 200
    assert applied.langs == ["ko"]       # 지금 건다
    assert body["lang"] == "en"           # 다시 띄우면 돌 값
    assert "--lang en" in caplog.text and "다시 띄우면 인자 값으로 돈다" in caplog.text


def test_the_language_is_applied_even_when_the_file_already_has_it(tmp_path):
    """파일은 이미 en 인데 인자로 ko 가 돌고 있다. 파일은 안 쓰지만(같은 값) 언어는 건다."""
    path = configured_file(tmp_path / "device.json", lang="en")
    before = path.read_bytes()
    applied = Applied()
    [(status, _body)] = run(api(path, lang="ko", pinned={"lang"}, on_lang=applied),
                            ("PUT", CONFIG, {"json": {"role": PARTICIPANT, "lang": "en"}}))
    assert status == 200
    assert path.read_bytes() == before
    assert applied.langs == ["en"]


@pytest.mark.parametrize("body", [{"role": MODERATOR}, {"voice": "male"}])
def test_a_put_without_lang_does_not_touch_the_running_language(tmp_path, body):
    """칸을 골라 보내는 PUT (-211). 빠진 lang 은 current() 로 채우는데, 인자로 받은 언어면 그것은 「다시 띄운 뒤 값」이다.
    화면에서 ko 로 바꿔 돌고 있는 단말(인자 --lang en)에 역할이나 목소리만 보냈다고 지금 언어를 en 으로 되돌리면 안 된다.
    """
    path = first_boot(tmp_path / "device.json")
    applied = Applied()
    [(status, _body)] = run(api(path, lang="en", pinned={"lang"}, on_lang=applied), ("PUT", CONFIG, {"json": body}))
    assert status == 200
    assert applied.langs == []


def test_a_rejected_put_sends_nothing_to_the_screen(tmp_path):
    path = first_boot(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=False)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            await _device_infos(ws)
            await call("PUT", CONFIG, json={"role": "boss", "lang": "ko"})
            return await _device_infos(ws)

    assert serve(api(path, screen=screen), scenario, screen=screen) == []
    assert screen.configured is False


def test_api_wins_over_a_bundle_file_with_the_same_path(tmp_path):
    """번들에 api/config · api/log 라는 파일이 있어도 /api/* 가 받는다 (정적 라우트는 httpd 가 뒤에 단다)."""
    dist = tmp_path / "dist"
    (dist / "api").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html>", encoding="utf-8")
    (dist / "api" / "config").write_text("STATIC", encoding="utf-8")
    (dist / "api" / "log").write_text("STATIC", encoding="utf-8")
    path = configured_file(tmp_path / "device.json")
    got = run(api(path), ("GET", CONFIG, {}), ("GET", LOG, {}), ("GET", "/", {}), bundle=dist)
    assert got[0][0] == 200 and got[0][1]["deviceNo"] == ME
    assert got[1] == (200, {"sessions": [], "lines": []})
    assert got[2] == (200, "<!doctype html>")


# ---- 대화 기록 ----


def fill(path, sessions):
    """SessionLog 로 진짜 기록을 만든다. sessions = {세션 번호: [텍스트, ...]}."""
    log = SessionLog(path)
    for session, texts in sessions.items():
        log.started(session)
        for turn, text in enumerate(texts, 1):
            log.add("spoken", session, sender=ME, turn=turn, lang="ko", text=text)
        log.ended(session)
    assert log.close(timeout=5)


def test_log_returns_every_session_and_line_in_order(tmp_path):
    path = tmp_path / "session.db"
    fill(path, {"s1": ["하나", "둘"], "s2": ["셋"]})
    [(status, body)] = run(api(tmp_path / "device.json", log_path=path), ("GET", LOG, {}))
    assert status == 200
    assert [s["id"] for s in body["sessions"]] == ["s1", "s2"]
    assert all(s["started"] is not None and s["ended"] is not None for s in body["sessions"])
    assert [(line["session"], line["text"]) for line in body["lines"]] == [("s1", "하나"), ("s1", "둘"), ("s2", "셋")]
    assert body["lines"][0]["kind"] == "spoken" and body["lines"][0]["sender"] == ME


def test_log_with_session_returns_only_that_session(tmp_path):
    path = tmp_path / "session.db"
    fill(path, {"s1": ["하나"], "s2": ["셋", "넷"]})
    [(_status, body)] = run(api(tmp_path / "device.json", log_path=path), ("GET", LOG, {"params": {"session": "s2"}}))
    assert [s["id"] for s in body["sessions"]] == ["s2"]
    assert [line["text"] for line in body["lines"]] == ["셋", "넷"]


def test_an_empty_session_parameter_returns_everything(tmp_path):
    path = tmp_path / "session.db"
    fill(path, {"s1": ["하나"], "s2": ["셋"]})
    [(_status, body)] = run(api(tmp_path / "device.json", log_path=path), ("GET", LOG + "?session=", {}))
    assert [s["id"] for s in body["sessions"]] == ["s1", "s2"]


def test_log_of_an_unknown_session_is_empty(tmp_path):
    path = tmp_path / "session.db"
    fill(path, {"s1": ["하나"]})
    assert read_log(path, "nope") == {"sessions": [], "lines": []}


def test_log_is_empty_when_there_is_no_file_or_no_table_or_logging_is_off(tmp_path):
    assert read_log(tmp_path / "none.db") == {"sessions": [], "lines": []}
    empty = tmp_path / "empty.db"
    empty.touch()  # SessionLog 가 빈 파일을 먼저 만들고, 표는 기록 스레드가 만든다 - 그 사이
    assert read_log(empty) == {"sessions": [], "lines": []}
    [(status, body)] = run(api(tmp_path / "device.json"), ("GET", LOG, {}))
    assert (status, body) == (200, {"sessions": [], "lines": []})


def test_log_read_does_not_create_a_file(tmp_path):
    read_log(tmp_path / "none.db")
    assert list(tmp_path.iterdir()) == []


def test_a_broken_log_file_is_500(tmp_path):
    path = tmp_path / "session.db"
    path.write_bytes(b"this is not a database" * 100)
    [(status, body)] = run(api(tmp_path / "device.json", log_path=path), ("GET", LOG, {}))
    assert status == 500 and "error" in body


def test_log_reads_while_a_write_transaction_is_open(tmp_path):
    """기록 스레드가 쓰는 중(커밋 전)에도 읽힌다. 읽는 쪽은 커밋된 행까지만 본다 (WAL)."""
    path = tmp_path / "session.db"
    fill(path, {"s1": ["하나"]})
    writer = sqlite3.connect(path)
    try:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("INSERT INTO lines(session, at, kind, text) VALUES ('s1', 0, 'spoken', '아직')")
        got = read_log(path, "s1")
    finally:
        writer.rollback()
        writer.close()
    assert [line["text"] for line in got["lines"]] == ["하나"]


def test_log_reads_while_the_session_log_keeps_writing(tmp_path):
    """진짜 SessionLog 가 계속 쓰는 동안 여러 번 읽는다. 매번 그 세션의 행이 늘어 가거나 같고, 예외가 없다."""
    path = tmp_path / "session.db"
    log = SessionLog(path)
    log.started("s1")
    stop = threading.Event()

    def keep_writing():
        n = 0
        while not stop.is_set():
            n += 1
            log.add("spoken", "s1", sender=ME, turn=n, lang="ko", text=f"말 {n}")
            # ⚠️ 틈을 둔다. 기록 스레드는 큐를 다 비운 뒤에 커밋해서(session_log.py _work) 틈 없이 넣으면
            #    커밋이 끝내 안 온다. 진짜 발화 행은 이렇게 빨리 오지 않는다
            time.sleep(0.001)

    writer = threading.Thread(target=keep_writing)
    writer.start()
    counts = []
    try:
        # 행이 보이기 시작한 뒤로 스무 번 더 읽는다. 시한을 넘기면 그대로 끝내고 아래 단정이 잡는다
        deadline = time.monotonic() + WAIT_S
        while time.monotonic() < deadline and sum(1 for c in counts if c > 0) < 20:
            counts.append(len(read_log(path, "s1")["lines"]))
    finally:
        stop.set()
        writer.join(WAIT_S)
        assert log.close(timeout=10)
    assert counts == sorted(counts)
    assert counts[-1] > 0
    assert len(read_log(path, "s1")["lines"]) >= counts[-1]


# ---------------- 합성 목소리 (설정 화면 → voice, 바로 적용) ----------------


def test_put_voice_alone_saves_applies_at_once_and_get_reads_it_back(tmp_path):
    path = configured_file(tmp_path / "device.json", role=MODERATOR, lang="en")
    applied = []
    got = run(api(path, role=MODERATOR, lang="en", apply_voice=applied.append),
              ("PUT", CONFIG, {"json": {"voice": "male"}}), ("GET", CONFIG, {}))
    assert got[0][0] == 200 and got[0][1]["voice"] == "male"
    assert (got[0][1]["role"], got[0][1]["lang"]) == (MODERATOR, "en")   # 안 보낸 칸은 지금 값 그대로
    assert got[1][1]["voice"] == "male"
    assert applied == ["male"]                                            # 저장 직후 합성기에 넣었다
    assert settings.read_config(path)[0]["voice"] == "male"              # 다시 띄워도 읽힌다
    assert settings.read_config(path)[0]["role"] == MODERATOR            # role · lang 은 안 건드렸다


def test_put_voice_alone_on_a_first_boot_device_leaves_role_lang_and_configured_alone(tmp_path):
    """설정 화면에서 목소리만 바꿨다 (화면은 바꿀 때마다 PUT {voice}). role · lang 은 Join 이 정한다 - 파일에도 화면에도
    안 건드린다 (!125 리뷰). 안 그러면 첫 부팅 단말이 다음 부팅부터 configured 가 되고, 설정 화면에서 고른 역할·언어가
    돌고 있는 값으로 되돌아간다."""
    path = first_boot(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=False)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            await _device_infos(ws)
            status, _body = await call("PUT", CONFIG, json={"voice": "male"})
            return status, await _device_infos(ws)

    status, after = serve(api(path, screen=screen), scenario, screen=screen)
    got, problem = settings.read_config(path)
    assert status == 200 and problem is None
    assert got == {"name": ME, "voice": "male"}   # role · lang 은 파일에 안 생겼다 - 다음 부팅도 설정 화면
    assert after == []                            # configured=true 인 device.info 를 안 보냈다 - 화면의 role · lang 을 안 덮는다


def test_get_without_a_saved_voice_shows_the_running_value(tmp_path):
    path = first_boot(tmp_path / "device.json")
    [(_, body)] = run(api(path, voice="female"), ("GET", CONFIG, {}))
    assert body["voice"] == "female"
    [(_, body)] = run(api(path), ("GET", CONFIG, {}))
    assert body["voice"] is None


def test_put_role_and_lang_without_voice_keeps_the_saved_voice(tmp_path):
    path = configured_file(tmp_path / "device.json", voice="male")
    applied = []
    [(status, body)] = run(api(path, apply_voice=applied.append), ("PUT", CONFIG, {"json": {"role": MODERATOR, "lang": "en"}}))
    assert status == 200 and body["voice"] == "male"
    assert applied == []                                                  # 안 보낸 목소리는 다시 적용하지 않는다
    assert settings.read_config(path)[0]["voice"] == "male"


@pytest.mark.parametrize("body", [{"voice": "robot"}, {"voice": 2}, {"color": "red"}])
def test_put_with_a_bad_voice_or_no_known_field_is_400(tmp_path, body):
    path = configured_file(tmp_path / "device.json")
    [(status, got)] = run(api(path), ("PUT", CONFIG, {"json": body}))
    assert status == 400 and "error" in got


def test_a_broken_voice_in_the_file_is_a_read_problem_like_any_other_field(tmp_path):
    path = configured_file(tmp_path / "device.json", voice="soprano")
    got, problem = settings.read_config(path)
    assert got == {} and "voice" in problem


def test_device_b_set_voice_keeps_the_name_for_the_next_sentence_and_leaves_the_synthesizer_alone():
    """목소리는 **듣는 단말**이 낸다. 내 합성기 번호를 바꾸는 게 아니라 다음 문장에 실을 이름을 바꾼다 (device_b.py _speak)."""
    from types import SimpleNamespace

    from device.device_b import DeviceB

    tts = SimpleNamespace(voice=0)
    b = SimpleNamespace(_tts=tts, _voice=None)
    DeviceB.set_voice(b, "male")
    assert (b._voice, tts.voice) == ("male", 0)
    DeviceB.set_voice(SimpleNamespace(_tts=None, _voice="male"), "female")  # --play 없는 단말에서도 뜻이 있다


# ---- POST /api/quit (S15P31E111-224) ----


def test_post_quit_answers_200_first_and_calls_quit_after_the_delay(tmp_path):
    """설정 화면 「종료」.  답(200)이 먼저 나가고, QUIT_DELAY_S 뒤에 끄는 함수가 루프에서 불린다 — 끄는 함수는 이 프로세스까지
    멈추므로 답보다 먼저 부르면 화면이 「종료하는 중…」을 못 받는다."""
    from device.rest_api import QUIT, QUIT_DELAY_S

    called = []
    path = configured_file(tmp_path / "device.json")

    async def scenario(call, _session, _base):
        status, body = await call("POST", QUIT)
        at_answer = list(called)
        await asyncio.sleep(QUIT_DELAY_S + 0.3)
        return status, body, at_answer, list(called)

    status, body, at_answer, after = serve(api(path, quit=lambda: called.append(threading.current_thread().name)), scenario)
    assert (status, body) == (200, {"ok": True})
    assert at_answer == []                       # 답이 나갈 때는 아직 안 불렀다
    assert after == ["MainThread"]               # 그 뒤 루프 스레드에서 한 번


def test_post_quit_without_a_quit_function_is_404(tmp_path):
    """유닛 밖에서 띄운 회차(노트북)에는 끌 것이 없다.  화면 규칙(quitApp.ts)이 404 · 405 를 「아직 못 끔」으로 본다."""
    from device.rest_api import QUIT

    path = configured_file(tmp_path / "device.json")
    [(status, body)] = run(api(path), ("POST", QUIT, {}))
    assert status == 404 and "error" in body


def test_a_quit_function_that_raises_is_logged_not_fatal(tmp_path, caplog):
    from device.rest_api import QUIT, QUIT_DELAY_S

    def boom():
        raise RuntimeError("systemctl 없음")

    path = configured_file(tmp_path / "device.json")

    async def scenario(call, _session, _base):
        status, _ = await call("POST", QUIT)
        await asyncio.sleep(QUIT_DELAY_S + 0.3)
        return status

    with caplog.at_level(logging.ERROR, logger="device.rest_api"):
        assert serve(api(path, quit=boom), scenario) == 200
    assert "끄는 함수가 예외를 냈다" in caplog.text


# ---- 역할이 바뀐 PUT 뒤 끝내기 (S15P31E111-221) ----


@pytest.fixture
def short_delay(monkeypatch):
    """끝내기를 미루는 시간을 줄인다 — 「안 불렸다」를 보려고 회차마다 0.8초씩 안 자게 (답이 먼저 나가는 순서는 그대로 본다)."""
    from device import rest_api

    monkeypatch.setattr(rest_api, "QUIT_DELAY_S", 0.05)


def _put_then_wait(body, **kw):
    """PUT 하나를 보내고 QUIT_DELAY_S 넘게 기다린다.  (상태, 몸통, 답할 때 불린 수, 기다린 뒤 불린 스레드들, 그동안 온 device.info)."""
    from device.rest_api import QUIT_DELAY_S

    called = []
    screen = kw.pop("screen", None)

    async def scenario(call, session, base):
        infos = []
        if screen is not None:
            async with session.ws_connect(base + "/ws") as ws:
                await _device_infos(ws)
                status, answer = await call("PUT", CONFIG, **body)
                at_answer = len(called)
                infos = await _device_infos(ws, QUIT_DELAY_S + 0.3)
        else:
            status, answer = await call("PUT", CONFIG, **body)
            at_answer = len(called)
            await asyncio.sleep(QUIT_DELAY_S + 0.3)
        return status, answer, at_answer, list(called), infos

    rest = api(kw.pop("path"), screen=screen, on_role=lambda: called.append(threading.current_thread().name), **kw)
    return serve(rest, scenario, screen=screen)


@pytest.mark.parametrize("now, new", [(PARTICIPANT, MODERATOR), (MODERATOR, PARTICIPANT)],
                         ids=["참여자→진행자", "진행자→참여자"])
def test_a_role_change_answers_200_first_then_calls_on_role_once_and_sends_no_device_info(tmp_path, now, new, short_delay):
    """답(200, 새 역할)이 먼저 나가고 QUIT_DELAY_S 뒤 루프 스레드에서 on_role 이 한 번 불린다.
    그 사이 device.info 는 안 나간다 — 옛 역할을 실어 화면을 옛 역할 화면으로 되돌리기 때문이다."""
    path = configured_file(tmp_path / "device.json", role=now)
    screen = ScreenServer(ME, now, "ko", configured=True)
    status, body, at_answer, after, infos = _put_then_wait({"json": {"role": new, "lang": "ko"}},
                                                           path=path, role=now, screen=screen)
    assert (status, body["role"]) == (200, new)
    assert at_answer == 0
    assert after == ["MainThread"]
    assert infos == []
    assert settings.read_config(path)[0]["role"] == new  # 다시 뜨면 이 역할로 돈다


def test_a_first_boot_device_that_picks_another_role_also_restarts(tmp_path, short_delay):
    """첫 부팅(파일에 역할 없음, 참여자로 돈다)에서 진행자를 고른 Join."""
    path = first_boot(tmp_path / "device.json")
    status, body, _at, after, _infos = _put_then_wait({"json": {"role": MODERATOR, "lang": "ko"}}, path=path)
    assert (status, body["role"], after) == (200, MODERATOR, ["MainThread"])


@pytest.mark.parametrize("body", [
    {"lang": "en"},                              # 언어만 — -203 이 바로 건다
    {"voice": "female"},                         # 목소리만
    {"role": PARTICIPANT, "lang": "en"},         # 지금과 같은 역할
    {"role": PARTICIPANT},
], ids=["언어만", "목소리만", "같은 역할 + 언어", "같은 역할만"])
def test_a_put_that_keeps_the_role_does_not_restart_and_still_sends_device_info(tmp_path, body, short_delay):
    path = configured_file(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=True)
    status, _answer, _at, after, infos = _put_then_wait({"json": body}, path=path, screen=screen)
    assert status == 200 and after == []
    assert len(infos) == (0 if body == {"voice": "female"} else 1)  # 목소리만이면 원래 안 보낸다 (!125)


def test_a_role_pinned_by_an_argument_does_not_restart(tmp_path, caplog, short_delay):
    """--role 인자로 띄운 단말.  인자가 파일보다 앞서 다시 띄워도 역할이 안 바뀌므로 끝내지 않는다 (몸통 role = 인자 값)."""
    path = configured_file(tmp_path / "device.json")
    status, body, _at, after, _infos = _put_then_wait({"json": {"role": MODERATOR, "lang": "ko"}},
                                                      path=path, pinned={"role"})
    assert (status, body["role"], after) == (200, PARTICIPANT, [])
    assert settings.read_config(path)[0]["role"] == MODERATOR  # 저장은 한다 (-194 그대로)


def test_a_role_already_saved_but_not_running_restarts_on_a_put_that_keeps_it(tmp_path, short_delay):
    """파일은 진행자인데 참여자로 돌고 있다 (옛 판에서 저장만 하고 안 띄운 단말).  같은 진행자를 다시 PUT 하면
    파일은 안 바뀌어도 「다시 띄우면 돌 역할」이 지금과 다르므로 끝낸다 — 기준은 파일이 아니라 돌고 있는 역할이다."""
    path = configured_file(tmp_path / "device.json", role=MODERATOR)
    status, body, _at, after, _infos = _put_then_wait({"json": {"role": MODERATOR, "lang": "ko"}}, path=path)
    assert (status, body["role"], after) == (200, MODERATOR, ["MainThread"])


@pytest.mark.parametrize("body", [{"lang": "en"}, {"voice": "female"}], ids=["언어만", "목소리만"])
def test_a_put_without_role_does_not_restart_even_if_the_file_role_differs(tmp_path, body, short_delay):
    """파일은 진행자인데 참여자로 돌고 있다 (끝내기가 실패했거나 파일을 손으로 고쳤다).  언어만 · 목소리만 바꾼 PUT 은
    세션 도중일 수 있다 — 끝내지 않는다.  역할을 실은 PUT 만 본다."""
    path = configured_file(tmp_path / "device.json", role=MODERATOR)
    status, _answer, _at, after, _infos = _put_then_wait({"json": body}, path=path)
    assert status == 200 and after == []


@pytest.mark.parametrize("body", [{"role": "boss", "lang": "ko"}, {"role": MODERATOR, "lang": "fr"}])
def test_a_bad_put_does_not_restart(tmp_path, body, short_delay):
    path = configured_file(tmp_path / "device.json")
    status, _answer, _at, after, _infos = _put_then_wait({"json": body}, path=path)
    assert status == 400 and after == []


def test_a_put_that_cannot_save_does_not_restart(tmp_path, monkeypatch, short_delay):
    path = configured_file(tmp_path / "device.json")

    def fail(_src, _dst):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", fail)
    status, _answer, _at, after, _infos = _put_then_wait({"json": {"role": MODERATOR, "lang": "ko"}}, path=path)
    assert status == 500 and after == []


def test_a_role_change_without_on_role_only_saves_and_sends_device_info(tmp_path):
    """on_role 이 없는 회차(유닛 밖 노트북)는 -194 그대로 — 저장하고 지금 역할로 device.info 를 보낸다."""
    path = configured_file(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=True)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            await _device_infos(ws)
            status, _ = await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "ko"})
            return status, await _device_infos(ws)

    status, infos = serve(api(path, screen=screen), scenario, screen=screen)
    assert status == 200 and [p["role"] for p in infos] == [PARTICIPANT]


def test_an_on_role_that_raises_is_logged_and_the_held_device_info_is_sent(tmp_path, caplog, short_delay):
    """끝내기가 예외를 내면 백엔드는 그대로 돈다.  미뤄 둔 device.info(configured=true)를 그때 보낸다 — 첫 부팅 단말의
    화면이 설정 화면에 남지 않게.  다음 역할 PUT 은 다시 끝내기를 건다."""
    from device import rest_api

    tries = []

    def boom():
        tries.append(1)
        raise RuntimeError("신호를 못 보냈다")

    path = first_boot(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=False)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            await _device_infos(ws)
            status, _ = await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "ko"})
            infos = await _device_infos(ws, rest_api.QUIT_DELAY_S + 0.3)
            again, _ = await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "ko"})
            await asyncio.sleep(rest_api.QUIT_DELAY_S + 0.3)
            return status, infos, again

    with caplog.at_level(logging.ERROR, logger="device.rest_api"):
        status, infos, again = serve(api(path, screen=screen, on_role=boom), scenario, screen=screen)
    assert (status, again) == (200, 200)  # 서버는 그대로 답한다
    assert "역할을 바꾸려고 다시 띄우는 함수가 예외를 냈다" in caplog.text
    assert infos == [{"deviceNo": ME, "role": PARTICIPANT, "lang": "ko", "configured": True}]
    assert len(tries) == 2


def test_a_put_that_arrives_before_the_restart_sends_no_device_info_and_does_not_restart_twice(tmp_path, short_delay):
    """역할 PUT 뒤 끝나기 전(QUIT_DELAY_S 안)에 또 PUT — 언어만이든 역할을 되돌리든 device.info 를 안 보내고
    끝내기도 한 번뿐이다.  device.info 는 옛 역할을 실어 화면을 옛 역할 화면으로 되돌리기 때문이다.  저장은 한다."""
    from device import rest_api

    rest_api.QUIT_DELAY_S = 0.3  # monkeypatch 가 되돌린다 — 두 번째 PUT 이 그 안에 들어가게
    called = []
    path = configured_file(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=True)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            await _device_infos(ws)
            first, _ = await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "ko"})
            second, _ = await call("PUT", CONFIG, json={"lang": "en"})
            third, _ = await call("PUT", CONFIG, json={"role": PARTICIPANT})
            return (first, second, third), await _device_infos(ws, 0.6)

    statuses, infos = serve(api(path, screen=screen, on_role=lambda: called.append(1)), scenario, screen=screen)
    assert statuses == (200, 200, 200)
    assert infos == [] and called == [1]
    assert settings.read_config(path)[0] == {"name": ME, "role": PARTICIPANT, "lang": "en"}


def test_an_on_role_that_fails_silently_is_given_up_and_the_next_role_put_tries_again(tmp_path, monkeypatch, short_delay):
    """on_role(systemctl --no-block)은 작업을 못 걸어도 예외를 안 낸다.  RESTART_GIVE_UP_S 가 지나도 이 프로세스가 돌면
    미뤄 둔 device.info(configured=true)를 보내고 표시를 푼다 — 첫 부팅 화면이 설정 화면에 갇히지 않고, 다음 역할 PUT 이
    다시 시도한다.  지난 시도의 포기 타이머는 새 시도를 되돌리지 않는다."""
    from device import rest_api

    monkeypatch.setattr(rest_api, "RESTART_GIVE_UP_S", 0.3)
    called = []
    path = first_boot(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=False)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            await _device_infos(ws)
            await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "ko"})
            early = await _device_infos(ws, 0.15)          # 포기 전 — 아무것도 안 간다
            late = await _device_infos(ws, 0.5)            # 포기 뒤 — device.info 한 번
            await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "ko"})
            await asyncio.sleep(0.15)
            return early, late, list(called), await _device_infos(ws, 0.15)

    early, late, calls, after_retry = serve(api(path, screen=screen, on_role=lambda: called.append(1)), scenario,
                                            screen=screen)
    assert early == []
    assert late == [{"deviceNo": ME, "role": PARTICIPANT, "lang": "ko", "configured": True}]
    assert calls == [1, 1]          # 두 번째 역할 PUT 이 다시 시도했다
    assert after_retry == []        # 새 시도 중에는 device.info 를 다시 미룬다



def test_the_give_up_timer_of_a_failed_try_does_not_undo_the_next_try(tmp_path, monkeypatch, short_delay):
    """첫 시도는 on_role 이 예외를 내 바로 풀렸고(_restart_failed), 그 포기 타이머가 아직 남은 사이 두 번째 시도를 걸었다.
    첫 타이머가 두 번째 시도의 device.info 미루기를 풀면 안 된다."""
    from device import rest_api

    monkeypatch.setattr(rest_api, "RESTART_GIVE_UP_S", 1.0)  # 첫 타이머 약 1.05초 · 두 번째 약 1.47초
    tries = []

    def on_role():
        tries.append(1)
        if len(tries) == 1:
            raise RuntimeError("첫 시도 실패")

    path = configured_file(tmp_path / "device.json")
    screen = ScreenServer(ME, PARTICIPANT, "ko", configured=True)

    async def scenario(call, session, base):
        async with session.ws_connect(base + "/ws") as ws:
            await _device_infos(ws)
            await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "ko"})
            first = await _device_infos(ws, 0.4)            # 첫 시도 실패 → device.info 한 번
            await call("PUT", CONFIG, json={"role": MODERATOR, "lang": "ko"})   # 첫 타이머가 남은 사이 (약 0.42초)
            return first, await _device_infos(ws, 0.85)     # 약 1.27초까지 — 첫 타이머는 지나가고 두 번째는 아직. 아무것도 안 가야 한다

    first, second = serve(api(path, screen=screen, on_role=on_role), scenario, screen=screen)
    assert [p["role"] for p in first] == [PARTICIPANT]
    assert second == []
    assert len(tries) == 2
