# test_events.py: A·B 사건 계약 시험 (S15P31E111-114 완료 조건)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/contract/tests -q
#
# 완료 조건의 셋: 만들기, 값 바꾸기 금지(frozen), 필수 필드.
# 더해서 둘: 사건마다 방향이 정확히 하나인가, contract/ 가 표준 라이브러리만 쓰는가.
# 사건 안에 드는 값(DeviceWarning)은 방향이 없다. 만들기 · frozen · 필수 필드만 본다.

import ast
import dataclasses
import sys
import typing
from pathlib import Path

import pytest

from contract import events
from contract.events import (
    ButtonIntent,
    ButtonPress,
    CommandResult,
    DeviceFault,
    DeviceState,
    DeviceStatus,
    DeviceWarning,
    EndReason,
    FaultKind,
    FloorView,
    LangChanged,
    MicClose,
    MicOpen,
    Play,
    RejectReason,
    ScreenGrant,
    ScreenRevoke,
    ScreenSessionEnd,
    ScreenSessionStart,
    ScreenToggle,
    SessionEnded,
    SessionStarted,
    SilenceReached,
    Spoken,
    StopPlay,
    ToControl,
    ToDevice,
    WarningKind,
)

CONTRACT_DIR = Path(events.__file__).resolve().parent

# 사건마다 정상 값 한 벌. 필드 이름 → 값
SAMPLES = {
    MicOpen: {"turn": 3, "silence_limit_s": 10.0},
    MicClose: {"reason": EndReason.SELF},
    Play: {
        "sender": "ssafy-01",
        "turn": 3,
        "index": 1,
        "lang": "ko",
        "text": "출구는 어디에 있나요?",
        "translate": True,
        "voice": "female",
    },
    StopPlay: {"sender": "ssafy-02"},
    DeviceState: {"status": DeviceStatus.REQUESTING, "has_requests": False, "moderator": "ssafy-01"},
    FloorView: {
        "session_id": "s-1",
        "speaker": "ssafy-01",
        "turn": 3,
        "queue": ("ssafy-03",),
        "online": ("ssafy-01", "ssafy-03"),
        "offline": ("ssafy-02",),
        "leaving": (),
        "warnings": (DeviceWarning(WarningKind.TWO_MODERATORS, ("ssafy-01", "ssafy-04")),),
        "ended": "ssafy-02",
        "reason": EndReason.DISCONNECT,
    },
    SessionStarted: {"session_id": "s-e0000001-1"},
    SessionEnded: {"session_id": "s-e0000001-1"},
    Spoken: {"turn": 3, "lang": "ko", "text": "출구는 어디에 있나요?", "local_id": "a1b2", "voice": "female"},
    SilenceReached: {"turn": 3},
    DeviceFault: {"kind": FaultKind.MIC_OPEN, "turn": 3},
    ButtonPress: {"intent": ButtonIntent.CANCEL, "turn": 3},
    ScreenGrant: {"device": "ssafy-03"},
    ScreenRevoke: {"device": "ssafy-01"},
    ScreenSessionStart: {},
    ScreenSessionEnd: {},
    ScreenToggle: {"turn": 3},
    CommandResult: {"command": ScreenGrant("ssafy-03"), "accepted": False, "reason": RejectReason.NOT_IN_QUEUE},
    LangChanged: {"lang": "en"},
}

# 사건이 아니라 사건 안에 드는 값. 방향 묶음에 넣지 않는다
VALUES = {
    DeviceWarning: {"kind": WarningKind.SAME_NUMBER, "devices": ("ssafy-02",)},
}

SHAPES = {**SAMPLES, **VALUES}
WITH_FIELDS = [cls for cls in SHAPES if dataclasses.fields(cls)]
REQUIRED_FIELDS = [cls for cls in WITH_FIELDS if cls is not ButtonPress]  # 칸이 비어 있는 것이 뜻이다 (ButtonPress 주석)


def all_dataclasses():
    """events.py 에 있는 dataclass 전부. 빠진 것이 없는지 보려고 모듈에서 직접 센다."""
    return {obj for obj in vars(events).values() if isinstance(obj, type) and dataclasses.is_dataclass(obj)}


def all_events():
    return all_dataclasses() - set(VALUES)


def test_samples_cover_every_event():
    assert set(SAMPLES) == all_events()
    assert set(SHAPES) == all_dataclasses()


@pytest.mark.parametrize("cls", list(SHAPES), ids=lambda c: c.__name__)
def test_make(cls):
    event = cls(**SHAPES[cls])
    for name, value in SHAPES[cls].items():
        assert getattr(event, name) == value
    assert event == cls(**SHAPES[cls])  # 값이 같으면 같은 사건이다


@pytest.mark.parametrize("cls", WITH_FIELDS, ids=lambda c: c.__name__)
def test_frozen(cls):
    event = cls(**SHAPES[cls])
    name = dataclasses.fields(cls)[0].name
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(event, name, SHAPES[cls][name])


@pytest.mark.parametrize("cls", REQUIRED_FIELDS, ids=lambda c: c.__name__)
def test_every_field_is_required(cls):
    # 기본값이 있으면 만드는 쪽이 빠뜨려도 조용히 지나간다. 계약에는 기본값을 두지 않는다
    for f in dataclasses.fields(cls):
        assert f.default is dataclasses.MISSING, f.name
        assert f.default_factory is dataclasses.MISSING, f.name


@pytest.mark.parametrize("cls", REQUIRED_FIELDS, ids=lambda c: c.__name__)
def test_missing_field_fails(cls):
    for name in SHAPES[cls]:
        partial = {k: v for k, v in SHAPES[cls].items() if k != name}
        with pytest.raises(TypeError, match=name):
            cls(**partial)


def test_unknown_field_fails():
    with pytest.raises(TypeError):
        SilenceReached(turn=3, sender="ssafy-01")


def test_no_field_events_are_equal():
    assert ScreenSessionStart() == ScreenSessionStart()
    assert ScreenSessionEnd() != ScreenSessionStart()


@pytest.mark.parametrize("cls", list(SAMPLES), ids=lambda c: c.__name__)
def test_one_direction_each(cls):
    event = cls(**SAMPLES[cls])
    assert isinstance(event, ToDevice) != isinstance(event, ToControl)


def test_screen_events_go_to_control():
    for cls in all_events():
        if cls.__name__.startswith("Screen"):
            assert isinstance(cls(**SAMPLES[cls]), ToControl), cls.__name__


def test_button_press_without_values_is_the_physical_button():
    assert ButtonPress() == ButtonPress(None, None)
    assert ButtonPress().intent is None and ButtonPress().turn is None


def test_button_press_fault_and_lang_go_to_control():
    for cls in (ButtonPress, DeviceFault, LangChanged):
        assert isinstance(cls(**SAMPLES[cls]), ToControl), cls.__name__


def test_command_result_can_carry_button_press():
    # 화면 버튼의 결과도 넘긴 사건을 그대로 싣는다. 장치 실패는 화면 조작이 아니다
    carried = typing.get_args(typing.get_type_hints(CommandResult)["command"])
    assert ButtonPress in carried
    assert DeviceFault not in carried


def test_session_events_go_to_device():
    # 세션 시작 · 종료는 A 가 floor_state 에서 읽어 B 에 알린다. 화면의 ScreenSession* 과 방향이 반대다
    for cls in (SessionStarted, SessionEnded):
        assert isinstance(cls(**SAMPLES[cls]), ToDevice), cls.__name__


def test_warning_values_are_not_events():
    warning = DeviceWarning(**VALUES[DeviceWarning])
    assert not isinstance(warning, ToDevice) and not isinstance(warning, ToControl)


def test_enum_values_are_their_own_names():
    # 로그·화면에 글자로 나간다. 이름과 값이 어긋나면 읽는 사람이 헷갈린다
    for enum in (EndReason, DeviceStatus, RejectReason, WarningKind, ButtonIntent, FaultKind):
        for member in enum:
            assert member.value == member.name.lower()


def test_device_status_has_five():
    assert len(DeviceStatus) == 5  # floor-control §3 참여자 단말 5상태


def imported_modules(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # from . import x — contract 안이다
                continue
            yield node.module.split(".")[0]


def test_contract_uses_stdlib_only():
    # 시험 파일은 빼고 contract/ 의 코드만 본다. control/ · device/ 도 표준 라이브러리가 아니라서 여기서 걸린다
    files = [p for p in CONTRACT_DIR.rglob("*.py") if "tests" not in p.relative_to(CONTRACT_DIR).parts]
    assert files
    for path in files:
        for module in imported_modules(path):
            assert module in sys.stdlib_module_names, f"{path.name}: {module}"
