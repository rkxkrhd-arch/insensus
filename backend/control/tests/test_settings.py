# test_settings.py: 단말 설정 파일·공통 설정 읽기 시험 (S15P31E111-99, -139)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_settings.py -q
#
# conftest.py 가 XDG_CONFIG_HOME 을 tmp_path/config 로 바꿔 둔다. 그래서 설정 파일은 늘 그 아래에 쓴다.

import json
from pathlib import Path

import pytest

from control.node import parse_args
from control.settings import config_path

GOOD = {"schema": 1, "device_id": "ssafy-02", "role": "moderator", "lang": "en"}


def write(tmp_path, data):
    path = tmp_path / "config" / "e111" / "device.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def test_설정_파일이_없으면_기본값이다(capsys):
    args = parse_args(["--name", "ssafy-09"])
    assert (args.name, args.role, args.lang) == ("ssafy-09", "participant", "ko")
    assert capsys.readouterr().err == ""


def test_설정_파일의_단말_번호_역할_언어를_읽는다(tmp_path):
    write(tmp_path, GOOD)
    args = parse_args([])
    assert (args.name, args.role, args.lang) == ("ssafy-02", "moderator", "en")


def test_인자가_설정_파일보다_먼저다(tmp_path):
    write(tmp_path, GOOD)
    args = parse_args(["--name", "ssafy-07", "--lang", "ko"])
    assert (args.name, args.role, args.lang) == ("ssafy-07", "moderator", "ko")


def test_역할과_언어가_없으면_첫_부팅이고_기본값을_쓴다(tmp_path):
    write(tmp_path, {"schema": 1, "device_id": "ssafy-02"})
    args = parse_args([])
    assert (args.name, args.role, args.lang) == ("ssafy-02", "participant", "ko")


@pytest.mark.parametrize(
    "data, why",
    [
        pytest.param("{not json", "읽을 수 없음 (JSONDecodeError)", id="broken"),
        pytest.param([1], "dict 아님", id="list"),
        pytest.param({**GOOD, "schema": 2}, "schema 가 1이 아님", id="schema"),
        pytest.param({**GOOD, "role": "host"}, "role 값이 틀림", id="role"),
        pytest.param({**GOOD, "lang": "ja"}, "lang 값이 틀림", id="lang"),
        pytest.param({**GOOD, "device_id": 2}, "device_id 값이 틀림", id="device_id"),
    ],
)
def test_설정_파일이_틀리면_알리고_통째로_무시한다(tmp_path, capsys, data, why):
    path = write(tmp_path, data)
    args = parse_args(["--name", "ssafy-09"])
    assert (args.name, args.role, args.lang) == ("ssafy-09", "participant", "ko")
    assert capsys.readouterr().err.splitlines() == [f"설정 파일 무시: {path} {why}"]


def test_단말_번호가_어디에도_없으면_끝낸다():
    with pytest.raises(SystemExit, match="단말 번호 없음"):
        parse_args([])


def test_다른_설정_파일을_고를_수_있다(tmp_path):
    other = tmp_path / "other.json"
    other.write_text(json.dumps(GOOD), encoding="utf-8")
    assert parse_args(["--config", str(other)]).name == "ssafy-02"


def test_경로는_XDG_CONFIG_HOME_이_먼저고_없으면_홈_아래다():
    assert config_path({"XDG_CONFIG_HOME": "/x"}) == Path("/x/e111/device.json")
    assert config_path({}) == Path.home() / ".config" / "e111" / "device.json"


# 공통 설정 /etc/e111/common.json (S15P31E111-139). 시험은 --common 으로 tmp_path 아래 파일을 준다

LINK_DEFAULTS = {"host": "localhost", "port": 1883, "keepalive": 7, "will_delay": 5, "session_expiry": 60,
                 "reconnect_min": 1, "reconnect_max": 8}
COMMON = {
    "schema": 1,
    "languages": ["ko", "en"],  # 백엔드가 안 읽는 키는 그대로 둔다
    "mqtt": {"host": "10.42.0.1", "port": 1884, "keepalive_s": 9},
    "link": {"rssi_warn_dbm": -70, "will_delay_s": 3, "session_expiry_s": 30, "reconnect_min_s": 2,
             "reconnect_max_s": 4},
}


BACKEND_DEFAULTS = {"http_port": 8000, "healthz": "/healthz"}  # 화면 앱 서버 (S15P31E111-158)


def link_of(args):
    return {key: getattr(args, key) for key in LINK_DEFAULTS}


def backend_of(args):
    return {key: getattr(args, key) for key in BACKEND_DEFAULTS}


def write_common(tmp_path, data):
    path = tmp_path / "common.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def test_공통_설정이_없으면_지금_기본값이다(tmp_path, capsys):
    args = parse_args(["--name", "ssafy-09", "--common", str(tmp_path / "없음.json")])
    assert link_of(args) == LINK_DEFAULTS
    assert capsys.readouterr().err == ""


def test_공통_설정의_브로커_주소와_끊김_값을_읽는다(tmp_path):
    args = parse_args(["--name", "ssafy-09", "--common", str(write_common(tmp_path, COMMON))])
    assert link_of(args) == {"host": "10.42.0.1", "port": 1884, "keepalive": 9, "will_delay": 3,
                             "session_expiry": 30, "reconnect_min": 2, "reconnect_max": 4}


def test_인자가_공통_설정보다_먼저다(tmp_path):
    path = write_common(tmp_path, COMMON)
    args = parse_args(["--name", "ssafy-09", "--common", str(path), "--host", "127.0.0.1", "--port", "1999"])
    assert (args.host, args.port, args.keepalive) == ("127.0.0.1", 1999, 9)


def test_공통_설정에_없는_키는_기본값이다(tmp_path):
    path = write_common(tmp_path, {"schema": 1, "mqtt": {"host": "10.42.0.1"}})
    args = parse_args(["--name", "ssafy-09", "--common", str(path)])
    assert link_of(args) == {**LINK_DEFAULTS, "host": "10.42.0.1"}


def test_단말_설정과_공통_설정을_같이_읽는다(tmp_path):
    write(tmp_path, GOOD)
    args = parse_args(["--common", str(write_common(tmp_path, COMMON))])
    assert (args.name, args.role, args.host, args.will_delay) == ("ssafy-02", "moderator", "10.42.0.1", 3)


@pytest.mark.parametrize(
    "data, why",
    [
        pytest.param("{not json", "읽을 수 없음 (JSONDecodeError)", id="broken"),
        pytest.param([1], "dict 아님", id="list"),
        pytest.param({**COMMON, "schema": 2}, "schema 가 1이 아님", id="schema"),
    ],
)
def test_공통_설정을_읽을_수_없으면_알리고_통째로_무시한다(tmp_path, capsys, data, why):
    path = write_common(tmp_path, data)
    args = parse_args(["--name", "ssafy-09", "--common", str(path)])
    assert link_of(args) == LINK_DEFAULTS
    assert capsys.readouterr().err.splitlines() == [f"공통 설정 무시: {path} {why}"]


@pytest.mark.parametrize(
    "group, values, arg, why",
    [
        pytest.param("mqtt", {"host": ""}, "host", "mqtt.host 값이 틀림", id="host-empty"),
        pytest.param("mqtt", {"port": "1883"}, "port", "mqtt.port 값이 틀림", id="port-str"),
        pytest.param("mqtt", {"keepalive_s": 0}, "keepalive", "mqtt.keepalive_s 값이 틀림", id="keepalive-0"),
        pytest.param("mqtt", {"keepalive_s": True}, "keepalive", "mqtt.keepalive_s 값이 틀림", id="keepalive-bool"),
        pytest.param("link", {"will_delay_s": -1}, "will_delay", "link.will_delay_s 값이 틀림", id="will-negative"),
        pytest.param("link", {"reconnect_max_s": 1.5}, "reconnect_max", "link.reconnect_max_s 값이 틀림", id="float"),
        pytest.param("backend", {"port": "8000"}, "http_port", "backend.port 값이 틀림", id="http-port-str"),
        pytest.param("backend", {"healthz": ""}, "healthz", "backend.healthz 값이 틀림", id="healthz-empty"),
    ],
)
def test_공통_설정의_틀린_키만_기본값을_쓰고_나머지는_유지한다(tmp_path, capsys, group, values, arg, why):
    base = {**COMMON, "backend": {"port": 8080, "healthz": "/hz"}}
    path = write_common(tmp_path, {**base, group: {**base[group], **values}})
    args = parse_args(["--name", "ssafy-09", "--common", str(path)])
    expected = {"host": "10.42.0.1", "port": 1884, "keepalive": 9, "will_delay": 3, "session_expiry": 30,
                "reconnect_min": 2, "reconnect_max": 4, "http_port": 8080, "healthz": "/hz"}
    expected[arg] = {**LINK_DEFAULTS, **BACKEND_DEFAULTS}[arg]
    assert {key: getattr(args, key) for key in expected} == expected
    assert capsys.readouterr().err.splitlines() == [f"공통 설정 무시: {path} {why}, 기본값을 쓴다"]


def test_keepalive_값이_틀려도_브로커_주소는_파일_값을_쓴다(tmp_path, capsys):
    # 값 하나 때문에 파일을 버리면 localhost 에 붙는다. 단말끼리 못 만난다 (S15P31E111-168)
    data = {**COMMON, "mqtt": {**COMMON["mqtt"], "keepalive_s": 0}}
    path = write_common(tmp_path, data)
    args = parse_args(["--name", "ssafy-09", "--common", str(path)])
    assert link_of(args) == {"host": "10.42.0.1", "port": 1884, "keepalive": 7, "will_delay": 3,
                             "session_expiry": 30, "reconnect_min": 2, "reconnect_max": 4}
    assert capsys.readouterr().err.splitlines() == [f"공통 설정 무시: {path} mqtt.keepalive_s 값이 틀림, 기본값을 쓴다"]


def test_공통_설정의_틀린_키가_여럿이면_키마다_알린다(tmp_path, capsys):
    data = {**COMMON, "mqtt": {"host": "", "port": 1884}, "link": {**COMMON["link"], "will_delay_s": -1}}
    path = write_common(tmp_path, data)
    args = parse_args(["--name", "ssafy-09", "--common", str(path)])
    assert link_of(args) == {"host": "localhost", "port": 1884, "keepalive": 7, "will_delay": 5,
                             "session_expiry": 30, "reconnect_min": 2, "reconnect_max": 4}
    assert capsys.readouterr().err.splitlines() == [
        f"공통 설정 무시: {path} mqtt.host 값이 틀림, 기본값을 쓴다",
        f"공통 설정 무시: {path} link.will_delay_s 값이 틀림, 기본값을 쓴다",
    ]


def test_공통_설정의_묶음이_dict_가_아니면_그_묶음만_기본값이고_한_번만_알린다(tmp_path, capsys):
    path = write_common(tmp_path, {**COMMON, "mqtt": "10.42.0.1"})
    args = parse_args(["--name", "ssafy-09", "--common", str(path)])
    assert link_of(args) == {"host": "localhost", "port": 1883, "keepalive": 7, "will_delay": 3,
                             "session_expiry": 30, "reconnect_min": 2, "reconnect_max": 4}
    assert capsys.readouterr().err.splitlines() == [f"공통 설정 무시: {path} mqtt 가 dict 아님, 기본값을 쓴다"]


def test_공통_설정이_없으면_HTTP_포트는_8000_이다(tmp_path, capsys):
    args = parse_args(["--name", "ssafy-09", "--common", str(tmp_path / "없음.json")])
    assert backend_of(args) == BACKEND_DEFAULTS
    assert capsys.readouterr().err == ""


def test_공통_설정의_HTTP_포트와_healthz_경로를_읽는다(tmp_path):
    data = {**COMMON, "backend": {"port": 8080, "healthz": "/hz"}}
    args = parse_args(["--name", "ssafy-09", "--common", str(write_common(tmp_path, data))])
    assert backend_of(args) == {"http_port": 8080, "healthz": "/hz"}


def test_공통_설정_경로는_etc_e111_이다():
    assert parse_args(["--name", "ssafy-09"]).common == Path("/etc/e111/common.json")
