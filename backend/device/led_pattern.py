# led_pattern.py: 단말 상태를 (색, 점멸) 로 바꾸는 표 (S15P31E111-117)
#
# **순수 함수만 있다. 핀도 시간도 설정값도 안 본다.** gpiozero 를 import 하지 않아서
# 기기가 없는 곳에서도 그냥 돈다. 패턴을 **핀에 거는** 쪽은 gpio_led.py 의 StatusLed 다.
#
# ⚠️ 패턴을 고르는 것이 **여기**인 것이 이 티켓의 핵심이다 (D-34).
#    A 는 상태만 보낸다 — contract/events.py 의 DeviceState 가 그 계약이고, 그 독스트링에
#    "A 가 LED 패턴을 보낸다" 를 버린 대안으로 적어 두었다. 그래서 색이나 점멸 주기가 바뀌어도
#    A 는 고칠 것이 없다. 화면과 LED 가 **같은 DeviceState 하나**에서 나온다 (F-08-R10).
#
# 지켜야 할 규칙 하나 — 이것이 아래 표 전체를 떠받친다
#   서로 다른 상태는 (색, 점등/점멸) 조합이 달라야 하고, 같은 조합을 두 상태에 쓰면 안 된다
#   (F-08-R7). 그래서 빨강이 둘인 것이 괜찮다 — 연결 끊김은 점멸, 설정 오류는 점등이다.
#
#   ⚠️ **소등은 이 규칙에서 뺀다.** 소등인 칸이 여섯이다 — 참여자 셋(세션 대기 · 대기 ·
#      설정 화면), 진행자 셋(세션 없음 · 대기열 0 · 설정 화면). 규칙을 글자 그대로 읽으면
#      표가 저를 어긴다. 소등은 "다른 상태" 가 아니라 "보여 줄 것이 없다" 라서 겹쳐도 된다 —
#      test_led_pattern.py 의 조합 시험이 소등을 빼고 센다.
#
#      ⚠️ **여기 「설정 화면」은 표에 있는 그 한 줄이다** — 대기 상태 + 설정 화면. 설정 화면이
#         항상 소등이라는 말이 아니다. 발언 중과 연결 끊김은 못 덮는다 (_LOCAL_CANNOT_HIDE).
#         설정 화면 중에 마이크가 열려 있으면 초록이 그대로 켜져 있고, 끊기면 빨강이 뜬다.
#
#   ⚠️ **진행자 표의 두 줄은 겹치는 것이 아니라 한 칸으로 도착한다.**
#        세션 중 · 발언자 없음 · 대기열 1 이상   ┐  둘 다 (IDLE, 대기열 있음) 으로 온다.
#        참여자 발언 중 · 대기열 1 이상        ┘  파랑이 두 줄인 것이 아니다
#      "누가 말하고 있나" 를 가르는 것은 A 이고 진행자 단말에는 둘 다 IDLE 로 온다 —
#      SPEAKING 은 이 단말이 말할 때만 온다. 줄 이름으로 세면 어긴 것처럼 읽힌다. 안 어겼다.
#
# 여기서 안 하는 것
#   상태를 정하는 것        발언권 규칙이고 A 에 있다. 요청 버튼을 눌렀을 때 답을 안 기다리고
#                        요청 중으로 바꾸는 것(낙관적 표시)도 A 다. 이 층은 받은 것을 그릴 뿐이다
#   화면 문구              화면 WS 계약이다. 같은 DeviceState 에서 나오지만 거기는 B-8 몫이다
#   저전압 · 스로틀링       LED 로 표시하지 않기로 정해져 있다. 화면과 로그에만 간다
#   핀에 거는 것           gpio_led.py 의 StatusLed
#   색값 · 점멸 주기 · 밝기   gpio_led.py 의 LedColors · LedTiming. 전부 설정값이다 (D-57 이 열려 있다)
#   모르는 상태를 세는 것     StatusLed.show() 가 **도착할 때** 센다. 여기서 세면 설정 오류·
#                        설정 화면일 때 상태를 안 보고 빠져나가 못 센다

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from contract.events import DeviceState, DeviceStatus


class Role(str, Enum):
    """이 단말이 진행자인가 참여자인가.

    설정 파일에서 온다 (D-33 의 role). 그 설정을 사건으로 받는 길은 아직 계약에 없다 —
    contract/events.py 머리가 "B → A 설정" 을 다음 MR 로 미뤄 두었다. 그때까지는 만들 때 받는다.
    """

    PARTICIPANT = "participant"
    MODERATOR = "moderator"


class Local(str, Enum):
    """A 가 모르는 단말 사정. 설정 오류·설정 화면은 B 가 DeviceStatus 와 합쳐 보여 준다.

    contract/events.py 96행이 "설정 오류·설정 화면은 B 가 이 값과 합쳐 보여 준다(안건 14, -117)"
    로 이 파일을 가리킨다. 그래서 A 의 5상태 옆에 이 칸을 따로 둔다.

    설정 오류는 **설정 파일(device.json)이 깨졌을 때**다 — 읽을 수 없음 · dict 아님 · schema 가 틀림 ·
    값이 틀림 (control/settings.py read_config 가 이유를 돌려준다). main.py 가 그 결과를 진짜 B 에 넘긴다
    (S15P31E111-174).
    ⚠️ **번호를 --name 으로 준 회차만** 종료하지 않고 기본값으로 계속 돈다. 깨진 파일은 번호(device_id)도
       같이 버려서, 번호를 파일에서 읽는 단말 유닛은 「단말 번호 없음」으로 끝나 이 값까지 못 온다.
    ⚠️ **파일이 없는 것은 설정 오류로 안 친다** (infra/device-config.md 6절도 그렇게 맞췄다) —
       단말은 첫 부팅이 늘 파일을 만들고(같은 문서 5절), 없는 것은 노트북의 보통 상태다. 그리고 아직
       설정 화면(SETUP)을 알릴 길이 없어서, 없음까지 넣으면 첫 부팅 단말이 빨강 점등이 된다.
    """

    NORMAL = "normal"
    SETUP = "setup"  # 설정 화면을 띄워 놓은 중
    CONFIG_ERROR = "config_error"  # 설정을 못 읽었다


class Color(str, Enum):
    """표가 말하는 "색". 실제 RGB 값은 LedColors 가 들고 있다.

    표와 값을 나눠 두는 이유: F-08-R7 의 "같은 조합을 두 상태에 쓰면 안 된다" 는 **표**에 걸리는
    규칙이지 색값에 걸리는 규칙이 아니다. 노랑을 다른 값으로 바꿔도 표는 그대로 성립해야 한다.
    나눠 두면 조합 시험이 설정값과 무관하게 돈다.
    """

    OFF = "off"
    YELLOW = "yellow"
    GREEN = "green"
    RED = "red"
    BLUE = "blue"


@dataclass(frozen=True)
class Pattern:
    """LED 가 보여 주는 한 가지. 표의 한 칸이다."""

    color: Color
    blink: bool

    def __str__(self) -> str:
        if self.color is Color.OFF:
            return "소등"
        return f"{self.color.value} {'점멸' if self.blink else '점등'}"


OFF = Pattern(Color.OFF, blink=False)


# 설정 화면도 설정 오류도 덮지 못하는 상태. 위 조합표의 ⚠️ 두 줄이다.
# 발언 중은 마이크가 열려 있고, 연결 끊김은 D-18 이 빨강 점멸을 요구한다.
#
# ⚠️ **이 둘은 역할을 안 본다.** 참여자 표와 진행자 표가 같은 값을 준다 (초록 점등 · 빨강
#    점멸). 그래서 설정이 깨져 역할을 못 믿는 상태에서도 그릴 수 있다 — 아래 pattern_for 가
#    Role() 로 바꿔 받기 **전에** 돌아간다. test_역할과_무관한_줄 이 그 전제를 지킨다.
_LOCAL_CANNOT_HIDE = (DeviceStatus.SPEAKING, DeviceStatus.DISCONNECTED)

# 급하지 않은 상태를 덮을 때 대신 보여 주는 것. Local.NORMAL 은 덮지 않으므로 없다.
#
# ⚠️ **if/else 로 쓰지 않는다.** 「설정 오류가 아니면 설정 화면」으로 쓰면 Local 에 값이
#    하나 늘었을 때(갱신 중 같은 것) 그게 **조용히 소등**으로 그려진다 — 소등은 대기와
#    구별이 안 돼서 아무 데도 안 걸린다. 표로 두면 빠진 값이 KeyError 로 드러나고,
#    test_덮는_값이_local_셋을_다_덮는다 가 **늘어나는 그 순간** 빨개진다.
_COVER_WITH = {
    Local.CONFIG_ERROR: Pattern(Color.RED, blink=False),
    Local.SETUP: OFF,
}

# 표가 아는 상태. show() 가 **도착할 때** 이것으로 센다.
KNOWN_STATUS = frozenset(DeviceStatus)


def pattern_for(
    status: DeviceStatus,
    *,
    role: Role,
    has_requests: bool = False,
    local: Local = Local.NORMAL,
) -> Pattern:
    """단말 상태를 패턴 하나로. 표 전체가 이 함수다.

    ⚠️ **local 을 먼저 본다.** 다만 **급한 두 줄은 아무것도 못 덮는다** — 발언 중과
    연결 끊김이다. 설정 화면이든 설정 오류든 마찬가지다.

    ## 설정 화면 × 상태 조합표 (2026-10-29 에 채웠다)

    ⚠️ **처음엔 설정 화면이 상태를 통째로 덮었다.** 표의 「설정 화면 소등」 한 줄만 보고
    그렇게 짰는데, 조합을 적어 보니 두 칸이 어긋났다.

        상태          설정 화면이 덮나   왜
        세션 대기       덮는다          어차피 소등이다
        대기           덮는다          참여자는 소등.  진행자 대기열 파랑은 급하지 않다
        요청 중         덮는다          내가 누른 것이고 화면에 보인다
        발언 중         **안 덮는다**    ⚠️ 마이크가 열려 있다.  말하는 중에 LED 가 꺼져 있으면 안 된다
        연결 끊김       **안 덮는다**    ⚠️ D-18 이 「끊긴 본인 단말은 문구 + 빨강 점멸」을 요구한다

    **설정 오류도 같은 표를 쓴다** (2026-10-29 에 바꿨다). 앞 판은 설정 오류가 상태를
    통째로 덮었다. 근거가 「설정에서 역할을 받는 A 의 상태를 못 믿는다」였는데, **A 는 깨진
    설정 파일을 무시하고 CLI 인자나 기본값으로 계속 돈다** (control/settings.py 의
    apply_config: "깨진 파일은 알리고 무시한다"). 그래서 설정 오류가 떠도 A 가 보내는
    발언권 상태는 맞다 — 못 믿을 이유가 없어졌다.

        설정 오류 중에 말하고 있으면    초록 점등.  마이크가 열린 것을 가리면 안 된다
        설정 오류 중에 끊기면          빨강 점멸.  D-18 이 요구한다
        그 밖에                      빨강 점등

    ⚠️ 설정 오류가 **안 보이는 구간이 생긴다.** 말하는 동안과 끊긴 동안이다. 설정 오류는
    고치기 전까지 안 없어지는 것이라 그 뒤에 다시 빨강 점등으로 돌아온다. 지금 급한 것을
    먼저 보여 준다.
    """
    # ⚠️ 설정 파일에서 온 **글자**가 그대로 들어올 수 있다. Role·Local 이 str Enum 이라
    #    `"moderator" == Role.MODERATOR` 는 참인데 `is` 는 거짓이다 — 아래 비교가 전부 `is` 라
    #    글자로 들어오면 **진행자가 조용히 참여자로 그려진다.** 대기열 파랑이 영영 안 켜지고
    #    세는 칸도 안 는다.
    #    여기서 바꿔 받는다. 모르는 값이면 ValueError 가 나는데, 그건 설정이 틀린 것이라
    #    부르는 쪽이 잡아 Local.CONFIG_ERROR 로 바꾼다 (infra/device-config.md 4번).
    #
    # ⚠️ **local 을 role 보다 먼저 본다.** 거꾸로 두면 「설정 오류로 바꿔서 다시 불러라」가
    #    성립하지 않는다 — 역할 오타로 ValueError 가 났는데 설정 오류로 다시 불러도 같은
    #    줄에서 또 예외가 난다. 설정 오류를 알리려고 만든 길이 정작 역할이 오타일 때만 막힌다.
    local = Local(local)

    if local is not Local.NORMAL:
        if status in _LOCAL_CANNOT_HIDE:
            # 급한 두 줄이다. 역할을 안 보고 그릴 수 있다 (위 _LOCAL_CANNOT_HIDE 주석)
            return _participant(status)
        # 급하지 않다. 덮는다
        try:
            return _COVER_WITH[local]
        except KeyError:
            # _participant·_moderator 가 DeviceStatus 에 대해 하는 것과 같은 자리다.
            # StatusLed._repick 이 이 예외를 받아 소등으로 떨어뜨린다 — 백엔드는 안 멈춘다.
            raise AssertionError(f"Local 에 없던 값이다: {local!r}") from None

    role = Role(role)

    if role is Role.MODERATOR:
        return _moderator(status, has_requests)
    return _participant(status)


def _participant(status: DeviceStatus) -> Pattern:
    """참여자 단말 다섯 줄.

    연결 끊김이 빨강 점멸인 것은 멘토링 #3 에서 D-18 로 닫혔다 — "이탈 경고는 진행자 화면과
    끊긴 본인 단말 양쪽, 본인은 문구 + 빨강 점멸". ⚠️ 그 답이 저장소에 안 들어가서 동결
    저장소(ee2224e)의 D-18 은 아직 "열림" 이다. 그게 낡은 것이지 안 정해진 것이 아니다.
    """
    match status:
        case DeviceStatus.SESSION_WAIT:
            return OFF  # 세션 시작 전. 보여 줄 것이 없다
        case DeviceStatus.IDLE:
            return OFF  # 대기. 세션 대기와 같은 소등이고, 그래도 된다 (위 머리 주석)
        case DeviceStatus.REQUESTING:
            return Pattern(Color.YELLOW, blink=True)
        case DeviceStatus.SPEAKING:
            return Pattern(Color.GREEN, blink=False)
        case DeviceStatus.DISCONNECTED:
            return Pattern(Color.RED, blink=True)
    raise AssertionError(f"DeviceStatus 에 없던 값이다: {status!r}")


def _moderator(status: DeviceStatus, has_requests: bool) -> Pattern:
    """진행자 단말 여섯 줄. D-34 다 — ⚠️ 동결 저장소에는 아직 "열림" 으로 남아 있다.

    표의 여섯 줄 중 둘이 여기서 한 줄로 합쳐진다.

        세션 중 · 발언자 없음 · 대기열 0      소등
        세션 중 · 발언자 없음 · 대기열 1 이상  파랑 점등
        참여자 발언 중                     대기열이 있으면 파랑, 없으면 소등

    진행자 단말 쪽에서 보면 "발언자 없음" 과 "참여자가 발언 중" 은 **둘 다 IDLE** 이다
    (SPEAKING 은 이 단말이 말할 때만 온다). 그리고 그 두 줄의 지시가 "대기열이 있으면 파랑" 으로
    같다. 그래서 IDLE 한 줄로 닫힌다 — 표를 줄인 것이 아니라 표가 그렇게 생겼다.
    """
    match status:
        case DeviceStatus.SESSION_WAIT:
            return OFF  # 세션 없음
        case DeviceStatus.IDLE:
            return Pattern(Color.BLUE, blink=False) if has_requests else OFF
        case DeviceStatus.SPEAKING:
            return Pattern(Color.GREEN, blink=False)  # 진행자 발언 중
        case DeviceStatus.DISCONNECTED:
            return Pattern(Color.RED, blink=True)  # 브로커 끊김
        case DeviceStatus.REQUESTING:
            # ⚠️ 표에 없는 줄이다. 진행자는 요청하지 않는다 — 승인 없이 바로 말한다.
            # 그래도 받는다: 참여자와 같은 노랑 점멸로 둔다. 진행자 표의 다른 네 줄
            # (소등 · 파랑 점등 · 초록 점등 · 빨강 점멸) 과 안 겹쳐서 F-08-R7 이 안 깨진다.
            # 조용히 넘기지는 않는다 — StatusLed.show() 가 센다.
            return Pattern(Color.YELLOW, blink=True)
    raise AssertionError(f"DeviceStatus 에 없던 값이다: {status!r}")


# =====================================================================
# 표를 줄로 늘어놓기 — main() 과 시험이 같이 쓴다
# =====================================================================


def table(role: Role) -> tuple[tuple[str, DeviceState, Local], ...]:
    """스토리의 표를 그대로 옮긴 줄들. main() 과 시험이 같이 쓴다."""
    role = Role(role)
    def make_state(s: DeviceStatus, q: bool = False) -> DeviceState:
        return DeviceState(status=s, has_requests=q, moderator=None)

    shared = (
        ("설정 화면", make_state(DeviceStatus.IDLE), Local.SETUP),
        ("설정 오류", make_state(DeviceStatus.IDLE), Local.CONFIG_ERROR),
    )
    if role is Role.MODERATOR:
        return (
            ("세션 없음", make_state(DeviceStatus.SESSION_WAIT), Local.NORMAL),
            ("세션 중 · 발언자 없음 · 대기열 0", make_state(DeviceStatus.IDLE, False), Local.NORMAL),
            ("세션 중 · 발언자 없음 · 대기열 1 이상", make_state(DeviceStatus.IDLE, True), Local.NORMAL),
            ("참여자 발언 중 · 대기열 0", make_state(DeviceStatus.IDLE, False), Local.NORMAL),
            ("참여자 발언 중 · 대기열 1 이상", make_state(DeviceStatus.IDLE, True), Local.NORMAL),
            ("진행자 발언 중", make_state(DeviceStatus.SPEAKING), Local.NORMAL),
            ("브로커 끊김", make_state(DeviceStatus.DISCONNECTED), Local.NORMAL),
        ) + shared
    return (
        ("세션 대기", make_state(DeviceStatus.SESSION_WAIT), Local.NORMAL),
        ("대기", make_state(DeviceStatus.IDLE), Local.NORMAL),
        ("요청 중", make_state(DeviceStatus.REQUESTING), Local.NORMAL),
        ("발언 중", make_state(DeviceStatus.SPEAKING), Local.NORMAL),
        ("연결 끊김", make_state(DeviceStatus.DISCONNECTED), Local.NORMAL),
    ) + shared
