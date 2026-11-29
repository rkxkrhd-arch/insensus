# test_device_info.py: device_info 모양·읽기와 진행자 둘·단말 번호 겹침 경고, 브로커 없이 (S15P31E111-121)
#   .venv/bin/python -m pytest backend/control/tests/test_device_info.py -q

import json

import paho.mqtt.client as mqtt
import pytest

from contract.events import DeviceWarning, WarningKind
from control.device_info import (
    APP_VERSION,
    CLASH_HOLD,
    INFO_FMT,
    REQUIRED,
    DeviceInfo,
    Roster,
    announce_info,
    info_message,
    parse_info,
)
from control.floor_link import MODERATOR, PARTICIPANT

ME = "ssafy-01"  # 진행자
TOPIC = INFO_FMT.format("ssafy-02")
TWO_MODS = DeviceWarning(WarningKind.TWO_MODERATORS, (ME, "ssafy-03"))
CLASH = DeviceWarning(WarningKind.SAME_NUMBER, ("ssafy-02",))


def make_info(**changes):
    msg = info_message("ssafy-02", PARTICIPANT, "ko", "run-a")
    msg.update(changes)
    return json.dumps(msg, ensure_ascii=False).encode()


def make_info_without(key):
    msg = info_message("ssafy-02", PARTICIPANT, "ko", "run-a")
    del msg[key]
    return json.dumps(msg).encode()


def info(role=PARTICIPANT, run_id="A"):
    return DeviceInfo(role, "ko", APP_VERSION, run_id)


class FakeClient:
    def __init__(self):
        self.published = []

    def publish(self, topic, payload, qos, retain=False):
        self.published.append((topic, json.loads(payload), qos, retain))
        return mqtt.MQTTMessageInfo(len(self.published))


# ---- 보내기·읽기 ----


def test_retained_QoS_1_로_역할_언어_버전_run_id_를_알린다():
    client = FakeClient()
    announce_info(client, "ssafy-02", PARTICIPANT, "en", "run-a")

    [(topic, msg, qos, retain)] = client.published
    assert (topic, qos, retain) == ("e111/v1/device/ssafy-02/info", 1, True)
    assert {k: msg[k] for k in ("v", "type", "sender", "role", "lang", "app_version", "run_id")} == {
        "v": 1, "type": "device_info", "sender": "ssafy-02", "role": PARTICIPANT, "lang": "en",
        "app_version": APP_VERSION, "run_id": "run-a",
    }


def test_모르는_역할은_보내지_않는다():
    with pytest.raises(ValueError):
        info_message("ssafy-02", "host", "ko", "run-a")


def test_보낸_것을_그대로_읽는다():
    assert parse_info(TOPIC, make_info()) == (("ssafy-02", DeviceInfo(PARTICIPANT, "ko", APP_VERSION, "run-a")), None)


def test_run_id_가_없는_스텁_device_info_도_받는다():
    # sim/device/stub_device.py 와 §4.2 예시에는 run_id 가 없다
    stub = json.loads(make_info_without("run_id"))
    stub["app_version"] = "stub-0.1"
    got = parse_info(TOPIC, json.dumps(stub).encode())
    assert got == (("ssafy-02", DeviceInfo(PARTICIPANT, "ko", "stub-0.1", None)), None)


def test_언어_목록은_가리지_않는다():
    # §4.2 O-03
    assert parse_info(TOPIC, make_info(lang="ja"))[0][1].lang == "ja"


@pytest.mark.parametrize(
    "topic",
    ["e111/v1/device/ssafy-02/presence", "e111/v1/device//info", "e111/v1/device/a/b/info", "e111/v2/device/ssafy-02/info"],
)
def test_device_info_토픽이_아니면_버린다(topic):
    assert parse_info(topic, make_info()) == (None, "device_info 토픽 아님")


@pytest.mark.parametrize(
    ("payload", "reason"),
    [
        (b"{", "JSON 아님"),
        (b"", "JSON 아님"),  # 빈 retained = 지우기
        (b"[]", "dict 아님"),
        (make_info(type="device_presence"), "device_info 아님"),
        (make_info(v=2), "v가 1이 아님"),
        (make_info(v=True), "v 타입 틀림"),
        (make_info(role=1), "role 타입 틀림"),
        (make_info(role="host"), "모르는 role: host"),
        (make_info(lang=""), "lang 비었음"),
        (make_info(app_version=1), "app_version 타입 틀림"),
        (make_info(run_id=7), "run_id 타입 틀림"),
        (make_info(run_id=""), "run_id 타입 틀림"),
        (make_info(sender="ssafy-03"), "토픽과 sender 다름"),
    ],
    ids=["깨진JSON", "빈payload", "목록", "다른type", "v2", "v_bool", "role_숫자", "모르는role", "lang_빈글자",
         "버전_숫자", "run_id_숫자", "run_id_빈글자", "sender_다름"],
)
def test_모양이_틀리면_버린다(payload, reason):
    assert parse_info(TOPIC, payload) == (None, reason)


@pytest.mark.parametrize("key", sorted(set(REQUIRED) - {"type"}))
def test_필수_필드가_없으면_버린다(key):
    assert parse_info(TOPIC, make_info_without(key)) == (None, f"{key} 없음")


# ---- 경고 ----


def roster_with(*devices):
    """접속한 단말들. devices = (번호, 역할, run_id). report 로 받은 줄은 roster.lines 에 쌓인다."""
    lines = []
    roster = Roster(ME, lines.append)
    roster.lines = lines
    for name, role, run_id in devices:
        roster.presence(name, "online", now=0)
        roster.info(name, info(role, run_id), now=0)
    return roster


def test_정상이면_경고가_없다():
    roster = roster_with((ME, MODERATOR, "m"), ("ssafy-02", PARTICIPANT, "a"), ("ssafy-03", PARTICIPANT, "b"))
    assert roster.warnings(now=0) == ()
    assert roster.lines == []


def test_진행자가_둘이면_경고하고_한쪽이_offline_이면_푼다():
    roster = roster_with((ME, MODERATOR, "m"), ("ssafy-03", MODERATOR, "x"))
    assert roster.shown == (TWO_MODS,)
    roster.presence("ssafy-03", "offline", now=0)
    assert roster.shown == ()
    assert roster.lines == ["경고: 진행자 둘 ssafy-01,ssafy-03", "경고 풀림"]


def test_꺼진_단말의_retained_진행자_정보는_세지_않는다():
    roster = roster_with((ME, MODERATOR, "m"))
    roster.presence("ssafy-05", "offline", now=0)
    roster.info("ssafy-05", info(MODERATOR, "old"), now=0)
    assert roster.shown == ()


def test_presence_를_아직_못_받은_진행자는_세지_않는다():
    roster = roster_with((ME, MODERATOR, "m"))
    roster.info("ssafy-03", info(MODERATOR, "x"), now=0)
    assert roster.shown == ()
    roster.presence("ssafy-03", "online", now=0)
    assert roster.shown == (TWO_MODS,)


def test_내_정보와_presence_가_없어도_나는_접속한_진행자로_친다():
    roster = Roster(ME, lambda line: None)
    roster.presence("ssafy-03", "online", now=0)
    roster.info("ssafy-03", info(MODERATOR, "x"), now=0)
    assert roster.shown == (TWO_MODS,)


def test_같은_번호의_run_id_가_되돌아오면_겹침이다():
    roster = roster_with(("ssafy-02", PARTICIPANT, "A"))
    roster.info("ssafy-02", info(run_id="B"), now=1)
    assert roster.shown == ()
    roster.info("ssafy-02", info(run_id="A"), now=2)
    assert roster.shown == (CLASH,)
    assert roster.lines == ["경고: 단말 번호 겹침 ssafy-02"]


def test_겹침은_마지막으로_되돌아온_뒤_CLASH_HOLD_초가_지나면_풀린다():
    roster = roster_with(("ssafy-02", PARTICIPANT, "A"))
    for now, run_id in ((1, "B"), (2, "A"), (3, "B")):
        roster.info("ssafy-02", info(run_id=run_id), now=now)
    assert roster.warnings(now=3 + CLASH_HOLD - 0.1) == (CLASH,)
    assert roster.warnings(now=3 + CLASH_HOLD) == ()


def test_겹침_경고는_사건이_없어도_돌려준_초_뒤_recheck_로_풀린다():
    roster = roster_with(("ssafy-02", PARTICIPANT, "A"))
    assert roster.info("ssafy-02", info(run_id="B"), now=1) is None
    assert roster.info("ssafy-02", info(run_id="A"), now=2) == CLASH_HOLD
    assert roster.info("ssafy-02", info(run_id="B"), now=3) is None  # 타이머가 이미 있다
    assert roster.recheck(now=2 + CLASH_HOLD) == 1  # 마지막 겹침(3초)까지 남은 만큼 다시
    assert roster.shown == (CLASH,)
    assert roster.recheck(now=3 + CLASH_HOLD) is None
    assert roster.lines == ["경고: 단말 번호 겹침 ssafy-02", "경고 풀림"]


def test_다시_켜면_run_id_가_새것이라_겹침이_아니다():
    roster = roster_with(("ssafy-02", PARTICIPANT, "A"))
    roster.info("ssafy-02", info(run_id="B"), now=1)  # 다시 켬
    roster.info("ssafy-02", info(run_id="B"), now=2)  # 재접속·retained 로 같은 값
    roster.info("ssafy-02", info(run_id="C"), now=3)  # 또 다시 켬
    assert roster.lines == []


def test_run_id_가_없는_단말은_겹침을_가리지_않는다():
    roster = roster_with(("ssafy-02", PARTICIPANT, None))
    for now in (1, 2, 3):
        roster.info("ssafy-02", info(run_id=None), now=now)
    assert roster.lines == []


def test_경고는_종류_순서이고_번호는_이름순이다():
    roster = roster_with((ME, MODERATOR, "m"), ("ssafy-04", PARTICIPANT, "A"), ("ssafy-03", MODERATOR, "x"),
                         ("ssafy-02", PARTICIPANT, "C"))
    for name, a, b in (("ssafy-04", "B", "A"), ("ssafy-02", "D", "C")):
        roster.info(name, info(run_id=a), now=1)
        roster.info(name, info(run_id=b), now=2)
    assert roster.shown == (TWO_MODS, DeviceWarning(WarningKind.SAME_NUMBER, ("ssafy-02", "ssafy-04")))
    assert roster.lines[-1] == "경고: 진행자 둘 ssafy-01,ssafy-03 · 단말 번호 겹침 ssafy-02,ssafy-04"


def test_모양이_틀린_device_info_는_버린다고_알린다():
    roster = roster_with()
    roster.take(TOPIC, b"{", now=0)
    assert roster.lines == ["버림: device_info JSON 아님"]
