# test_settings.py: 단말 설정 파일 읽기 시험 (S15P31E111-99)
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
