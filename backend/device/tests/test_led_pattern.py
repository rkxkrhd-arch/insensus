# 상태 → 패턴 표 테스트 (S15P31E111-117)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/device/tests/test_led_pattern.py -q
#
# **핀이 없다. gpiozero 도 안 쓴다.** 여기 있는 것은 전부 순수 함수다 — 상태를 넣으면
# (색, 점멸) 이 나오는지만 본다. 핀에 거는 쪽은 test_gpio_led.py 다.

import subprocess
import sys
from pathlib import Path

import pytest

from contract.events import DeviceState, DeviceStatus
from device.led_pattern import (
    _COVER_WITH,
    OFF,
    Color,
    Local,
    Pattern,
    Role,
    pattern_for,
    table,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def state_of(s: DeviceStatus, q: bool = False) -> DeviceState:
    return DeviceState(status=s, has_requests=q, moderator=None)


def table_cells(role: Role) -> dict[tuple, list[str]]:
    """표의 줄을 **이 층이 받는 값**으로 모은다. 같은 값이 되는 줄은 한 칸에 모인다.

    ⚠️ 이것이 이 시험 묶음의 핵심이다. 진행자 표의 두 줄이 여기서 한 칸이 된다.

        세션 중 · 발언자 없음 · 대기열 1 이상   ┐
        참여자 발언 중 · 대기열 1 이상        ┘  둘 다 (IDLE, 대기열 있음) 이다

    "누가 말하고 있나" 를 가르는 것은 A 이고, 진행자 단말에서는 둘 다 IDLE 로 온다
    (SPEAKING 은 이 단말이 말할 때만 온다). 그래서 **이 층에는 그 둘이 애초에 구별되어
    도착하지 않는다.** 표가 둘에 같은 파랑을 준 것도 그래서다.

    줄 이름으로 세면 "파랑이 두 줄" 로 보여서 F-08-R7 을 어긴 것처럼 읽힌다 — 안 어겼다.
    """
    cell: dict[tuple, list[str]] = {}
    for name, state, local in table(role):
        cell.setdefault((state.status, state.has_requests, local), []).append(name)
    return cell


def test_참여자_표():
    p = Role.PARTICIPANT
    assert pattern_for(DeviceStatus.SESSION_WAIT, role=p) == OFF
    assert pattern_for(DeviceStatus.IDLE, role=p) == OFF
    assert pattern_for(DeviceStatus.REQUESTING, role=p) == Pattern(Color.YELLOW, blink=True)
    assert pattern_for(DeviceStatus.SPEAKING, role=p) == Pattern(Color.GREEN, blink=False)
    assert pattern_for(DeviceStatus.DISCONNECTED, role=p) == Pattern(Color.RED, blink=True)


def test_참여자는_대기열을_안_본다():
    """has_requests 는 진행자 단말만 쓴다. 참여자에게는 늘 False 로 오는데, True 가 와도 같아야 한다."""
    for s in DeviceStatus:
        assert pattern_for(s, role=Role.PARTICIPANT, has_requests=True) == pattern_for(
            s, role=Role.PARTICIPANT, has_requests=False
        )


def test_진행자_표():
    m = Role.MODERATOR
    blue = Pattern(Color.BLUE, blink=False)
    # 세션 없음
    assert pattern_for(DeviceStatus.SESSION_WAIT, role=m) == OFF
    # 세션 중 · 발언자 없음 · 대기열 0  /  참여자 발언 중 · 대기열 0 — 진행자 쪽에서는 둘 다 IDLE 이다
    assert pattern_for(DeviceStatus.IDLE, role=m, has_requests=False) == OFF
    # 세션 중 · 발언자 없음 · 대기열 1 이상  /  참여자 발언 중 · 대기열 1 이상
    assert pattern_for(DeviceStatus.IDLE, role=m, has_requests=True) == blue
    # 진행자 발언 중
    assert pattern_for(DeviceStatus.SPEAKING, role=m) == Pattern(Color.GREEN, blink=False)
    # 브로커 끊김
    assert pattern_for(DeviceStatus.DISCONNECTED, role=m) == Pattern(Color.RED, blink=True)


def test_진행자_발언_중에는_대기열이_색을_안_바꾼다():
    """표의 "참여자 발언 중" 줄만 대기열을 본다. 진행자가 말하는 중이면 초록이다."""
    for q in (False, True):
        assert pattern_for(DeviceStatus.SPEAKING, role=Role.MODERATOR, has_requests=q) == Pattern(
            Color.GREEN, blink=False
        )


def test_역할과_무관한_줄():
    for role in Role:
        assert pattern_for(DeviceStatus.IDLE, role=role, local=Local.SETUP) == OFF
        assert pattern_for(DeviceStatus.IDLE, role=role, local=Local.CONFIG_ERROR) == Pattern(
            Color.RED, blink=False
        )


def test_설정_오류도_급하지_않은_것만_덮는다():
    """앞 판은 상태를 통째로 덮었다. 근거가 「A 의 상태를 못 믿는다」였는데 그게 틀렸다.

    A 는 깨진 설정 파일을 알리고 **무시한 채 계속 돈다** (control/settings.py 의
    apply_config). 그래서 설정 오류가 떠도 A 가 보내는 발언권 상태는 맞다.
    """
    for role in Role:
        for s in (DeviceStatus.SESSION_WAIT, DeviceStatus.IDLE, DeviceStatus.REQUESTING):
            assert pattern_for(s, role=role, local=Local.CONFIG_ERROR) == Pattern(
                Color.RED, blink=False
            ), s
        assert pattern_for(DeviceStatus.SPEAKING, role=role, local=Local.CONFIG_ERROR) == Pattern(
            Color.GREEN, blink=False
        ), "말하는 중에 마이크가 열린 것을 가렸다"
        assert pattern_for(
            DeviceStatus.DISCONNECTED, role=role, local=Local.CONFIG_ERROR
        ) == Pattern(Color.RED, blink=True), "끊긴 것을 가렸다 (D-18)"


def test_설정_오류와_설정_화면이_안_덮는_칸이_같다():
    """둘이 **같은 표**를 쓴다. 한쪽만 고치면 여기서 갈린다.

    ⚠️ 「결과가 평소와 같으면 안 덮은 것」으로 세면 안 된다. 설정 화면이 덮는 값도 소등이라
    평소가 소등인 칸과 구별이 안 된다. 그래서 **안 덮는 상태를 글자로 적고** 맞댄다.
    """
    passes = (DeviceStatus.SPEAKING, DeviceStatus.DISCONNECTED)
    for role in Role:
        for s in DeviceStatus:
            normal = pattern_for(s, role=role)
            for lo, covered in (
                (Local.SETUP, OFF),
                (Local.CONFIG_ERROR, Pattern(Color.RED, blink=False)),
            ):
                want = normal if s in passes else covered
                assert pattern_for(s, role=role, local=lo) == want, (role, s, lo)


def test_오타_난_역할이어도_설정_오류는_보여_준다():
    """⚠️ 「ValueError 가 나면 설정 오류로 바꿔 다시 불러라」가 성립해야 한다.

    role 을 local 보다 먼저 바꿔 받으면 다시 불러도 같은 줄에서 또 예외가 난다 — 설정 오류를
    알리려고 만든 길이 정작 역할이 오타일 때만 막힌다.
    """
    with pytest.raises(ValueError):
        pattern_for(DeviceStatus.IDLE, role="superuser")
    assert pattern_for(DeviceStatus.IDLE, role="superuser", local=Local.CONFIG_ERROR) == Pattern(
        Color.RED, blink=False
    )
    assert pattern_for(DeviceStatus.SPEAKING, role="superuser", local=Local.SETUP) == Pattern(
        Color.GREEN, blink=False
    ), "역할과 무관한 줄인데 역할 오타에 막혔다"


def test_설정_화면은_급하지_않은_것만_덮는다():
    """⚠️ 설정 화면은 설정 파일이 **멀쩡한** 상태다. 「믿을 것이 못 된다」가 안 선다.

    앞 판은 설정 오류와 똑같이 상태를 통째로 덮었다. 조합을 적어 보니 두 칸이 어긋났다.
    조합표는 pattern_for 독스트링에 있다.
    """
    for role in Role:
        for s in (DeviceStatus.SESSION_WAIT, DeviceStatus.IDLE, DeviceStatus.REQUESTING):
            assert pattern_for(s, role=role, local=Local.SETUP) == OFF
        assert pattern_for(
            DeviceStatus.IDLE, role=role, has_requests=True, local=Local.SETUP
        ) == OFF, "진행자 대기열 파랑은 급하지 않다 — 덮는 쪽이다"

        assert pattern_for(DeviceStatus.SPEAKING, role=role, local=Local.SETUP) == Pattern(
            Color.GREEN, blink=False
        ), "설정 화면이 발언 중을 덮었다 — 마이크가 열려 있는데 LED 가 꺼진다"
        assert pattern_for(DeviceStatus.DISCONNECTED, role=role, local=Local.SETUP) == Pattern(
            Color.RED, blink=True
        ), "설정 화면이 연결 끊김을 덮었다 — D-18 이 빨강 점멸을 요구한다"


def test_진행자_표의_두_줄은_같은_값으로_도착한다():
    """위 함수가 왜 줄 이름이 아니라 값으로 모으는지. 이것이 깨지면 조합 시험도 같이 다시 본다."""
    cell = table_cells(Role.MODERATOR)
    merged = [rows for rows in cell.values() if len(rows) > 1]
    assert len(merged) == 2, merged
    assert {"세션 중 · 발언자 없음 · 대기열 0", "참여자 발언 중 · 대기열 0"} in [set(x) for x in merged]
    assert {"세션 중 · 발언자 없음 · 대기열 1 이상", "참여자 발언 중 · 대기열 1 이상"} in [
        set(x) for x in merged
    ]


def test_소등을_뺀_모든_조합이_서로_다르다():
    """F-08-R7. 서로 다른 상태는 (색, 점등/점멸) 조합이 달라야 한다.

    ⚠️ 소등은 센 것에서 뺀다. 표에 소등인 칸이 여럿이고 (아래 시험이 그것을 적어 둔다) 소등은
    "다른 상태" 가 아니라 "보여 줄 것이 없다" 라서다. 소등을 넣고 세면 표가 저를 어긴다.
    """
    for role in Role:
        seen: dict[Pattern, tuple] = {}
        for key in table_cells(role):
            status, has_requests, local = key
            pattern = pattern_for(status, role=role, has_requests=has_requests, local=local)
            if pattern.color is Color.OFF:
                continue
            earlier = seen.get(pattern)
            assert earlier is None, f"{role.value}: {earlier} 과 {key} 가 같은 '{pattern}' 이다"
            seen[pattern] = key
        assert len(seen) == 4, f"{role.value} 에서 소등 아닌 칸이 {len(seen)}개다: {seen}"


def test_소등인_칸이_여럿이다():
    """위 시험이 왜 소등을 빼는지 여기에 적어 둔다. 숫자가 바뀌면 둘 중 하나를 다시 본다.

    참여자 셋 — 세션 대기 · 대기 · 설정 화면
    진행자 셋 — 세션 없음 · 대기열 0(발언자 없음과 참여자 발언 중이 한 칸) · 설정 화면

    ⚠️ **「설정 화면」은 표에 있는 그 한 줄이다** (대기 상태 + 설정 화면). 설정 화면이 항상
    소등이라는 말이 아니다 — 발언 중과 연결 끊김은 안 덮는다.
    그 쪽은 test_설정_화면은_급하지_않은_것만_덮는다 가 지킨다.
    """
    dark = [
        (role, key)
        for role in Role
        for key in table_cells(role)
        if pattern_for(key[0], role=role, has_requests=key[1], local=key[2]).color is Color.OFF
    ]
    assert len(dark) == 6, dark


def test_빨강_둘은_점멸로_갈린다():
    """빨강이 두 줄인 것이 괜찮은 이유. 이 한 줄이 F-08-R7 을 지킨다."""
    lost = pattern_for(DeviceStatus.DISCONNECTED, role=Role.PARTICIPANT)
    config_error = pattern_for(DeviceStatus.IDLE, role=Role.PARTICIPANT, local=Local.CONFIG_ERROR)
    assert lost.color is config_error.color is Color.RED
    assert lost.blink is True and config_error.blink is False


def test_표가_다섯_상태를_다_덮는다():
    """DeviceStatus 에 값이 하나 늘면 여기서 걸린다 — 표에 줄을 더하라는 신호다."""
    for s in DeviceStatus:
        for role in Role:
            pattern_for(s, role=role)  # AssertionError 가 안 나면 덮은 것이다


def test_설정에서_온_글자_역할도_진행자로_읽는다():
    """⚠️ Role 이 str Enum 이라 `"moderator" == Role.MODERATOR` 는 참인데 `is` 는 거짓이다.

    설정 파일에서 글자로 오면 진행자가 **조용히 참여자로** 그려졌다. 대기열 파랑이 영영
    안 켜지고 세는 칸도 안 늘어서 아무 데도 안 걸린다.
    """
    blue = Pattern(Color.BLUE, blink=False)
    assert pattern_for(DeviceStatus.IDLE, role="moderator", has_requests=True) == blue
    assert pattern_for(DeviceStatus.IDLE, role=Role.MODERATOR, has_requests=True) == blue


def test_설정에서_온_글자_설정오류도_읽는다():
    assert pattern_for(
        DeviceStatus.IDLE, role="participant", local="config_error"
    ) == Pattern(Color.RED, blink=False)


def test_모르는_역할은_그리기_전에_예외를_낸다():
    """설정이 틀린 것이라 조용히 참여자로 두지 않는다. 부르는 쪽이 설정 오류로 바꾼다."""
    with pytest.raises(ValueError):
        pattern_for(DeviceStatus.IDLE, role="superuser")


def test_import_에_gpiozero_가_안_딸려_온다():
    """표 모듈은 핀 라이브러리를 아예 모른다. **이 파일을 가른 이유가 이것이다.**

    gpio_led.py 쪽은 open() 안에서만 import 해서 안 딸려 오는 것이고, 여기는 import 문
    자체가 없다. 둘은 다른 종류의 「안 딸려 온다」라서 따로 지킨다.
    """
    snippet = "import sys; import device.led_pattern; print('gpiozero' in sys.modules)"
    r = subprocess.run(
        [sys.executable, "-c", f"import sys; sys.path.insert(0, '.'); {snippet}"],
        cwd=REPO_ROOT / "backend",
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "False", f"gpiozero 가 import 됐다: {r.stdout!r}"


def test_덮는_값이_local_셋을_다_덮는다():
    """⚠️ Local 에 값이 늘면 **여기서** 빨개진다.

    「설정 오류가 아니면 설정 화면」으로 쓰면 새 값이 조용히 소등으로 그려지고, 소등은
    대기와 구별이 안 돼서 아무 데도 안 걸린다 — 못 세는 쪽으로 조용히 틀린다.
    늘릴 때 _COVER_WITH 에 줄을 더하거나, 급한 줄이면 _LOCAL_CANNOT_HIDE 를 고친다.
    """
    assert set(_COVER_WITH) | {Local.NORMAL} == set(Local), "덮는 값이 안 정해진 local 이 있다"
    assert Local.NORMAL not in _COVER_WITH, "평소 상태를 덮고 있다"


def test_지금_있는_local_셋은_그물에_안_걸린다():
    """위 시험이 표만 보고 끝나지 않게, 실제로 셋을 다 돌려 본다."""
    for lo in Local:
        for s in DeviceStatus:
            pattern_for(s, role=Role.PARTICIPANT, local=lo)
