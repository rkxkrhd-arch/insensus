# gpio_in.py: 다이얼과 버튼에서 올라오는 것을 사건으로 바꾼다 (S15P31E111-116)
#
# 돌려 보기 (핀이 없어도 된다 — mock 핀으로 돈다)
#   cd backend && ../.venv/bin/python -m device.gpio_in --mock
#   cd backend && ../.venv/bin/python -m device.gpio_in --seconds 10   # 실제 핀. 파이에서만
#
# ⚠️ `python backend/device/gpio_in.py` 로는 **안 돈다** (S15P31E111-143 부터 바뀌었다).
#    이 파일이 device.log_gate 를 import 하는데, 파일을 바로 주면 sys.path 머리가
#    backend/device/ 라 device 가 안 보인다. `cd backend && python -m ...` 는 저장소가 정한
#    실행 모양이다 (contract/events.py 머리 "패키지 배치와 실행" 절: `cd backend && python -m main`).
#
# 세 가지를 낸다. **둘이 서로 다른 데로 간다.**
#   on_press    버튼(아케이드 버튼)이 눌렸다   → 백엔드 A (발언권 요청·취소·반납)
#   on_rotate   다이얼이 한 칸 돌았다 (+1/-1)  → 화면 (메뉴 이동)
#   on_select   다이얼이 눌렸다               → 화면 (확인)
#
# ⚠️ 발언권을 건드리는 것은 버튼뿐이다. 다이얼 누름은 발언권과 무관하다
#    (멘토링 #3 의 D-97, 2026-10-28). 저장소의 「버튼 1개와 RGB LED 1개」는 그보다 앞선 줄이다.
#
# 여기서 안 하는 것
#   사건을 무슨 뜻으로 읽는가   이 층은 「눌렸다 / 한 칸 돌았다」까지다. 요청인지 취소인지는 A 가 읽는다
#   contract/ 의 Event 이름    단말 뼈대(S15P31E111-99) 몫. 그때까지는 콜백으로 둔다
#   LED 출력                  따로 티켓이다 (S15P31E111-117)
#
# 핀 번호 — 설정값이고, 여기 기본값은 **W-01 배선 청사진(2026-11-11 r3)의 번호**다 (S15P31E111-223)
#   바꾸려면 코드가 아니라 GpioPins 로 넣는다.
#   표기: GPIO5 는 BCM 번호(코드 · gpiozero · pinctrl 이 쓰는 번호), 물리 29번 은 헤더에서 센 핀 자리다.
#
#     부품          BCM       물리 핀      모듈 핀 이름
#     버튼          GPIO5     물리 29번    (GND 는 물리 30번)
#     다이얼 A 상   GPIO27    물리 13번    S2
#     다이얼 B 상   GPIO17    물리 11번    S1
#     다이얼 누름   GPIO22    물리 15번    KEY   (모듈의 「5V」 핀은 3V3 인 물리 17번에 단다)
#
#   비워 두는 핀: 화면 터치 SPI GPIO7·8·9·10·11 과 IRQ GPIO25 · UPS HAT(Geekworm X1200)의 GPIO2·3·6·16.
#   gpio_led.py 의 LedPins 가 GPIO18·23·24 를 쓴다.
#   ⚠️ 앞판(S15P31E111-154)은 「화면 커넥터가 헤더 물리 1~26번 핀을 덮는다」는 전제로 물리 27~40번
#      핀에서만 골랐다(GPIO21·26·5·20). 화면을 점퍼선으로 이으면서 그 전제가 없어졌다.
#
#   ⚠️ **dial_a 가 모듈의 S2 다.** 코드는 dial_a = 27(S2) · dial_b = 17(S1) 로 **맞바꿔 받는다.**
#      gpiozero 는 스텝이 느는 쪽을 시계방향으로 보는데, 앞판 배선에서 실크스크린대로 A=S1 로 두면
#      시계방향이 음수로 나왔다 (-11). 맞바꾸니 바로 섰다 (+17). **배선을 고치지 말고 이 줄을 보라.**
#      새 배선(GPIO17·27)에서도 같다 — 2026-11-11 ssafy-03 에서 시계방향만 돌려 +324 · 반시계 0 이 나왔고,
#      백엔드로 띄워 시계·반시계를 다 돌렸을 때 화면 WS 에 step +1 이 54번 · -1 이 63번 왔다.
#
#   ⚠️ **핀 번호가 틀려도 open() 은 True 를 답한다.** 이 파일은 핀을 쥐는 데 성공하면 열렸다고
#      본다 — 어디에 꽂혀 있는지는 안 본다. 앞판 배선(S1 = GPIO5)에서 S1 을 **물리 핀 한 자리 옆에**
#      꽂았을 때(GPIO5 의 물리 29번 자리에 GPIO6 의 물리 31번 — 지금 GPIO5 는 버튼이다) 로그는 `열림=True · 못 연 것=()` 인데
#      다이얼은 통째로 안 돌았다. 「안 돈다」만 보이고 **왜 안 도는지는 안 보인다** — 번호를
#      의심하기 전에 꽂은 자리를 센다 (S15P31E111-154 에서 겪었다. 고치지는 않았다).
#
#   ⚠️ infra/device-config.md 의 "gpio" 칸은 BCM 번호로 button 17 이고 다이얼 칸이 아예 없다.
#      청사진에서 GPIO17 은 다이얼 B 상이다. infra/os-install.md 235행의 「27~40번 핀에서 고른다」
#      (물리 핀 번호)도 앞판 전제다. 두 파일은 인프라가 고친다 — 여기서 맞추지 않는다.
#
# 디바운스(접점이 튀는 것을 무시하는 시간) — 버튼과 다이얼에 **다른 값**을 준다
#   버튼은 길게 잡을수록 안전하고(한 번 누른 것이 두 번이 되지 않는다), 다이얼 회전은 길게
#   잡으면 **칸을 놓친다**. 그래서 회전은 기본이 None(안 건다)이다.
#   값 자체(50ms)는 D-58 의 시작값이고 실물에서 잰 값이 아니다 ⚠️ — mock 핀에는 접점 튐이
#   없어서 2026-10-28 의 mock 핀 시험으로는 못 잡는다. 부품이 오면 거기서 정한다.
#
# 스레드 계약 — 이 파일에 락이 없는 이유
#   콜백(on_press·on_rotate·on_select)은 **gpiozero 의 제 스레드**에서 불린다. 이벤트 루프가
#   아니다. 받는 쪽에서 loop.call_soon_threadsafe 로 루프에 넘긴다
#   (backend/control/node.py 21행이 "나중에 버튼(GPIO) 스레드도 같은 자리에 붙는다" 로 적어 둔 자리다).
#   open() 과 close() 는 **한 스레드에서만** 부른다 (그 루프). audio_in.MicInput 과 같은 규칙이다.
#   빠진 핀을 다시 열어 보는 watchdog 도 제 스레드에서 open() 을 부르지 않고 루프에 넘긴다 —
#   루프가 닫는 사이 다른 스레드가 열면 닫힌 객체에 핀을 쥔 장치가 남는다.
#
#   그 콜백 안에서 close() 를 부르면 안 된다 — GpioContractError 로 알려 준다. 닫고 싶으면
#   루프에 넘겨서 루프가 close() 를 부른다. audio_in.MicInput 과 같은 규칙이다.
#   ⚠️ 파이에서 실제로 어떻게 틀어지는지는 확인하지 않았다 (짐작). 확인한 것은 gpiozero 의
#      GPIOThread.stop() 이 join(10) 이라는 것뿐이다(gpiozero/threads.py 44행) — 제 스레드에서
#      부르면 멈추거나 RuntimeError 다. 어느 쪽이든 거기서 닫을 일이 아니라서 막아 둔다.

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from device.log_gate import LogGate

_log = logging.getLogger(__name__)

OnPress = Callable[[], None]
OnRotate = Callable[[int], None]  # 오른쪽 한 칸 +1 · 왼쪽 한 칸 -1
OnSelect = Callable[[], None]


@dataclass(frozen=True)
class GpioPins:
    """BCM 번호. W-01 배선 청사진(2026-11-11 r3)의 번호다 — 위 주석."""

    button: int = 5  # 버튼(24mm 아케이드 버튼). 물리 29번
    dial_a: int = 27  # 다이얼 A 상 — ⚠️ **모듈의 S2** 다. 맞바꾼 이유는 위 주석. 물리 13번
    dial_b: int = 17  # 다이얼 B 상 — 모듈의 S1. 물리 11번
    dial_switch: int = 22  # 다이얼 누름 — 모듈의 KEY. 물리 15번


@dataclass(frozen=True)
class GpioTiming:
    """시간 값. 전부 D-58 의 시작값이고 실물에서 잰 값이 아니다 ⚠️."""

    button_bounce_s: float = 0.05
    switch_bounce_s: float = 0.05
    rotate_bounce_s: float | None = None  # 회전에는 안 건다 — 걸면 칸을 놓친다
    settle_s: float = 0.3  # 상태가 바뀐 직후 이만큼 버튼을 안 받는다 (F-08-R8)


PARTS = ("버튼", "다이얼", "다이얼 누름")


class GpioContractError(RuntimeError):
    """GpioInput 을 쓰는 쪽이 스레드 계약을 어겼다.

    소비자 콜백에서 난 예외와 구분하려고 따로 둔다. 소비자 예외는 사건 하나를 버리고 넘어가지만,
    이것은 부르는 쪽을 고쳐야 하는 일이라 삼키지 않고 그대로 올린다.
    """


class _PressGate:
    """버튼 한 번 누름이 사건 하나가 되게 거르는 자리 (F-08-R8).

    ⚠️ 디바운스와 **다른 것**이다. 디바운스는 gpiozero 가 핀 층에서 하고(bounce_time), 이것은
    그 위에서 「상태가 바뀐 직후 0.3초」를 막는다. 둘 다 있어야 한다 — 디바운스는 접점이 튀는
    ms 단위를, 이 창은 사람이 연달아 누르는 100ms 단위를 막는다.

    핀을 안 본다. 시계만 본다 — 그래서 기기 없이 시험이 닫힌다.

    ⚠️ 이 파일에서 **두 스레드가 같이 만지는 유일한 자리**다. 그래서 여기에만 락이 있다.
    allow() 는 핀 콜백 스레드가, shut() 은 이벤트 루프 스레드가 부른다. 락이 없으면 겹칠 때
    콜백 쪽이 shut() 직전 값을 읽어 통과시키고 창을 제 값으로 덮어쓴다 — 상태가 바뀌는 바로
    그 순간이 F-08-R8 이 막으라는 순간인데 거기서 새는 것이다.
    """

    def __init__(self, settle_s: float, now: Callable[[], float] = time.monotonic) -> None:
        self._settle_s = settle_s
        self._now = now
        self._until: float | None = None  # 이 시각까지 막는다
        self._lock = threading.Lock()
        self.passed = 0
        self.blocked = 0  # 막은 횟수. 0 이 "안 들어왔다" 인지 "안 막았다" 인지 구별하려고 센다

    def allow(self) -> bool:
        with self._lock:
            now = self._now()
            if self._until is not None and now < self._until:
                self.blocked += 1
                return False
            self.passed += 1
            self._until = now + self._settle_s  # 내보낸 것도 창을 연다 (연타가 둘이 되지 않게)
            return True

    def shut(self) -> None:
        """상태가 바뀌었다 — 지금부터 settle_s 동안 버튼을 안 받는다."""
        with self._lock:
            self._until = self._now() + self._settle_s


class GpioInput:
    """핀에서 올라오는 것을 콜백으로 바꾼다.

    핀을 못 열어도 예외가 나지 않는다 (F-08-R12). 배선이 없거나 핀이 이미 잡혀 있으면 그 부품만
    빠지고 나머지는 돈다. 무엇이 빠졌는지는 missing 에 남는다 — 조용히 0 건을 내보내는 쪽으로
    두지 않는다.
    """

    def __init__(
        self,
        *,
        on_press: OnPress | None = None,
        on_rotate: OnRotate | None = None,
        on_select: OnSelect | None = None,
        pins: GpioPins = GpioPins(),
        timing: GpioTiming = GpioTiming(),
        pin_factory=None,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self.pins = pins
        self.timing = timing
        self._on_press = on_press
        self._on_rotate = on_rotate
        self._on_select = on_select
        self._pin_factory = pin_factory
        self._gate = _PressGate(timing.settle_s, now)
        # 로그를 누르는 LogGate (device/log_gate.py). _PressGate 와 모양은 같고 거르는 것이
        # 다르다 — 저쪽은 사건을, 이쪽은 로그를 거른다.
        #
        # ⚠️ 부품마다 따로 든다. 버튼만 빠졌는데 다이얼까지 눌리면 안 된다.
        #    추적(traceback)이 붙는 자리라 구간에 한 번으로 좁힌다.
        self._part_gates = {name: LogGate(steps=(1,), every=0) for name in PARTS}
        # ⚠️ 닫다 예외가 난 줄은 **제 LogGate** 를 쓴다. 위 LogGate 를 같이 쓰면 붙이기 실패가 이미
        #    열어 둬서 첫 줄까지 눌린다 — 「핀을 해제했다」가 거짓인 채로 끝나고, 다음 기동이
        #    GPIOPinInUse 로 죽는데 로그가 조용하다. 줄마다 제 LogGate 를 두는 것이 규칙이다.
        # ⚠️ **여기만 꼬리를 남긴다** (every=1000). 위 _part_gates 가
        #    every=0 이어도 되는 것은 _missing_gate 가 「못 연 것: …」을 1·10·100·1000 으로
        #    계속 적어 주기 때문인데, 그 줄이 말하는 것은 **부품이 빠졌다**이고 이 줄이
        #    말하는 것은 **핀을 못 해제했다**다. 요약 줄이 이 자리를 안 덮는다 — 붙이기도
        #    닫기도 계속 예외가 나면 1001 tick 에 「닫다 예외가 났다」가 **한 줄**이고 그 뒤로 영영
        #    조용했다. gpio_led 의 _off_gate · _close_gate 와 같은 값으로 맞춘다.
        self._close_gates = {name: LogGate(steps=(1,), every=1000) for name in PARTS}
        self._missing_gate = LogGate()  # 요약 줄. **무엇이 빠졌나가 바뀌면** 다시 적는다
        # 받는 쪽에서 예외가 나는 것은 구간을 닫아 줄 성공이 없다. 1·10·100·1000 으로 벌어진 채
        # 누계만 는다 — 처음 한 번만 적으면 받는 쪽이 아예 고장 나도 로그가 통째로 조용하다.
        self._consumer_gate = LogGate()
        self._devices: dict[str, object] = {}
        self._missing: tuple[str, ...] = ()
        self._in_callback: dict[int, int] = {}  # 스레드마다 몇 겹으로 들어와 있나
        self.steps = 0  # 내보낸 회전의 합. 오른쪽 3칸이면 +3
        self.presses = 0  # 내보낸 버튼 사건 수 (막힌 것은 _PressGate.blocked)
        self.selects = 0

    @property
    def is_open(self) -> bool:
        return bool(self._devices)

    @property
    def missing(self) -> tuple[str, ...]:
        """열지 못한 부품. 열기 전에는 비어 있지 않고 PARTS 전부다."""
        return self._missing if self._devices or self._missing else PARTS

    @property
    def blocked(self) -> int:
        return self._gate.blocked

    @property
    def consumer_errors(self) -> int:
        """받는 쪽(콜백)에서 예외가 난 횟수. 누계다 — LogGate 가 든다."""
        return self._consumer_gate.total

    def open(self) -> bool:
        """핀을 잡는다. 전부 열렸으면 참. **못 열어도 예외를 올리지 않는다** (F-08-R12).

        못 연 부품이 남아 있으면 **다시 불러서 그것만 또 열어 볼 수 있다.** 이미 잡은 것은
        그대로 두고 빠진 것만 다시 본다 — 핀을 잠깐 다른 것이 쥐고 있던 경우에 되살아난다.

        ⚠️ open() 도 close() 와 같은 스레드에서만 부른다 (이벤트 루프). watchdog 이 제 스레드에서
        부르면, 루프가 close() 로 _devices 를 비우는 사이 watchdog 이 새 장치를 그 자리에 넣어
        **닫힌 GpioInput 에 핀을 쥔 장치가 남는다.** 다시 열어 보는 것도 루프에 넘긴다.

        로그는 **빠진 목록이 바뀔 때** 적고, 안 바뀌어도 1·10·100·1000 번째에 한 번씩 적는다
        (device/log_gate.py). 1초 watchdog 을 전제로 한 길이라 부를 때마다 적으면
        그 I/O 가 입력을 흘리고, 그렇다고 아주 조용하면 **계속 빠져 있는 것**이 안 보인다.
        """
        if self._devices and not self._missing:
            return True
        try:
            import gpiozero
        except ImportError:
            # 단말이 아닌 데서 백엔드를 띄우는 경우다. 입력 없이 계속 간다.
            # ⚠️ warning 이 아니라 error 다. 세 부품이 **전부** 없는 길이라 아래 "하나도 못
            #    열었다" 와 무게가 같다.
            self._report_missing(PARTS, "gpiozero 가 없다. 다이얼·버튼 입력이 없는 채로 돈다")
            self._missing = PARTS
            return False

        t = self.timing
        p = self.pins

        def make_button():
            return gpiozero.Button(
                p.button,
                pull_up=True,  # 버튼은 GPIO 와 GND 사이에 단다. 내부 풀업으로 받는다
                bounce_time=t.button_bounce_s,
                pin_factory=self._pin_factory,
            )

        def make_dial():
            return gpiozero.RotaryEncoder(
                p.dial_a,
                p.dial_b,
                max_steps=0,  # 0 이면 한도 없이 센다. 메뉴 길이는 화면이 안다
                pin_factory=self._pin_factory,
            )

        def make_dial_switch():
            return gpiozero.Button(
                p.dial_switch,
                pull_up=True,
                bounce_time=t.switch_bounce_s,
                pin_factory=self._pin_factory,
            )

        def attach_button(button) -> None:
            button.when_pressed = self._on_button_pressed

        def attach_dial(dial) -> None:
            # ⚠️ RotaryEncoder(bounce_time=...) 로는 핀에 안 닿는다. gpiozero 2.0.1.post3 의
            #    input_devices.py 1149행이 pin.bounce_time 에 적는데, Pin 이 가진 property 는
            #    bounce 다(pins/__init__.py 398행). 그래서 값이 엉뚱한 이름에 얹히고 끝난다
            #    — 설정값을 넣어도 아무 일이 안 일어난다. Button 쪽은 165행에서 pin.bounce 로
            #    제대로 적어서 멀쩡하다. 그래서 회전만 여기서 직접 적는다.
            #    라이브러리가 고쳐지면 이 두 줄이 빠진다.
            #
            # ⚠️ 차례가 Button 과 **반대**다. 앞 회차에 여기 "Button 과 같게 둔다" 고 적었던 것은
            #    틀렸다.
            #      Button           pin.bounce(165행) → when_changed(167행)   디바운스가 먼저다
            #      RotaryEncoder    when_changed 를 **생성자 안에서** 단다(1153행).
            #                       그래서 아래 두 줄은 사건 감지가 켜진 **뒤**에 적힌다
            #    lgpio 가 사건 감지를 켤 때(gpio_claim_alert) 앞서 넣은 디바운스를 지우는지는
            #    확인하지 않았다. 지운다면 지워지는 쪽은 **버튼**이고 다이얼은 살아남는다 —
            #    앞 회차 주석은 이걸 거꾸로 적었다. mock 핀으로는 못 가른다(MockPin 은 값을
            #    저장만 한다, pins/mock.py 117행 "XXX Need to implement this").
            #    부품이 오는 날 **버튼 쪽** 디바운스가 실제로 먹는지부터 잰다.
            dial.a.pin.bounce = t.rotate_bounce_s
            dial.b.pin.bounce = t.rotate_bounce_s
            dial.when_rotated_clockwise = self._on_clockwise
            dial.when_rotated_counter_clockwise = self._on_counter_clockwise

        def attach_dial_switch(switch) -> None:
            switch.when_pressed = self._on_dial_pressed

        parts = (
            ("버튼", make_button, attach_button),
            ("다이얼", make_dial, attach_dial),
            ("다이얼 누름", make_dial_switch, attach_dial_switch),
        )
        missing: list[str] = []
        for name, make, attach in parts:
            if name in self._devices:
                continue  # 이미 잡혀 있다. 다시 열지 않는다
            self._open_device(missing, name, make, attach)
        missing_parts = tuple(missing)
        self._report_missing(missing_parts)
        self._missing = missing_parts
        return not missing

    def _report_missing(self, missing_parts: tuple[str, ...], note: str = "") -> None:
        """빠진 목록이 **바뀔 때** 적는다. 안 바뀌어도 1·10·100·1000 번째는 적는다.

        ⚠️ 추적만 지워서는 줄이 그대로 남는다. 1초 watchdog 이면 호출마다 네 줄이라 하루
        34만 줄이다. 그래서 「무엇이 빠졌나」가 바뀌는 순간에 적는다 — 처음 빠질 때,
        더 빠질 때, 되살아날 때.

        LogGate 의 key 가 그 「무엇이 빠졌나」다. 값이 바뀌면 구간을 새로 열어 다시 적는다.
        값이 안 바뀌어도 **아주 조용해지지는 않는다** — 1·10·100 그 뒤 1000 마다 한 줄이다.
        처음 한 번만 적으면 부품이 하루 종일 빠져 있어도 로그에서 사라진다. 1초 watchdog 이면
        하루에 90줄쯤이고, 추적이 안 붙는 요약 줄이라 싸다.

        ⚠️ **여기는 settle 이 아니라 clear() 다.** 한 번 다 열리면 그것으로 결론이라서다 —
        열린 부품은 _devices 에 들어가고 open() 이 그 뒤로 **다시 열어 보지 않는다**(318행).
        그래서 gpio_led 의 핀과 달리 열렸다 빠졌다를 번갈아 하는 모양이 **이 층에서는 못
        생긴다.** (gpio_led 는 죽은 핀도 RGBLED() 생성이 되어서 매 tick 이 복구로 보인다.)
        """
        if not missing_parts:
            if self._missing_gate.clear():
                _log.info("빠졌던 것을 다시 열었다: %s", " · ".join(self._missing))
            return
        if not self._missing_gate.fail(missing_parts):
            return
        if len(missing_parts) == len(PARTS):
            # 하나도 못 연 것과 하나만 못 연 것은 무게가 다르다. 전자는 입력이 통째로 없다
            _log.error(note or f"핀을 하나도 못 열었다. 다이얼·버튼 입력이 없는 채로 돈다: {' · '.join(missing_parts)}")
        else:
            _log.warning("못 연 것: %s. 나머지는 그대로 돈다", " · ".join(missing_parts))

    def _open_device(self, missing: list[str], name: str, make, attach):
        gate = self._part_gates[name]
        try:
            device = make()
        except Exception:
            # ⚠️ Exception 으로 넓게 받는다. 배선이 없으면 OSError, 핀이 이미 잡혀 있으면
            # gpiozero 의 GPIOPinInUse, 핀 공장이 없으면 BadPinFactory 가 온다. 셋을 따로
            # 적어도 하는 일이 같고, 빠뜨린 넷째 때문에 백엔드가 멈추는 쪽이 더 나쁘다.
            #
            # 추적(traceback)은 이 부품의 LogGate 가 누른다. 다시 열어 보는 길이 열려 있어서,
            # watchdog 이 1초마다 부르면 그냥 두면 추적이 초당 셋씩 쌓인다.
            # 또 못 연 것은 아무 줄도 안 남긴다 —
            # 목록이 그대로면 _report_missing 도 조용하다.
            if gate.fail():
                _log.exception("%s 핀을 못 열었다. 이 부품 없이 계속 간다", name)
            missing.append(name)
            return None
        try:
            attach(device)
        except Exception:
            # ⚠️ 만들어는 졌는데 붙이다 예외가 난 경우다. 그냥 두면 그 장치가 **핀을 쥔 채** 남아서,
            # 다시 열어 보는 길(위 for 문)이 영영 GPIOPinInUse 로 막힌다. 해제하고 나간다.
            # ⚠️ 여기도 같은 LogGate 다. 만들기와 붙이기는 **이 부품이 안 열린다**는 한 가지
            #    장애의 두 얼굴이라, 따로 들면 번갈아 터질 때 둘 다 초당 하나씩 쌓인다.
            if gate.fail():
                _log.exception("%s 를 붙이다 예외가 났다. 핀을 해제하고 이 부품 없이 계속 간다", name)
            self._close_device(name, device)
            missing.append(name)
            return None
        self._devices[name] = device
        gate.clear()  # 열렸다. 다음에 빠지면 **처음부터** 적는다
        self._close_gates[name].clear()  # 닫기 쪽도 같다 — 열린 부품이 닫다 예외가 나면 소식이다
        return device

    def _close_device(self, name: str, device) -> None:
        try:
            device.close()
        except Exception:
            # 하나가 안 닫혀도 나머지는 닫는다. 남으면 다음 기동이 점유 오류로 죽는다.
            # ⚠️ **제 LogGate 로 센다** (_close_gates). 붙이기 실패가 쓰는 _part_gates 를
            #    같이 보면, 붙이다 예외가 난 뒤의 닫기 실패는 **첫 줄까지 눌린다** — 바로 위
            #    「핀을 해제하고 계속 간다」가 거짓이 되는데 바로잡을 줄이 사라진다.
            #    닫기가 이어서 예외를 내는 것은 그 LogGate 가 누른다 (구간에 한 번).
            if self._close_gates[name].fail():
                _log.exception("%s 를 닫다 예외가 났다", name)

    def close(self) -> None:
        """핀을 해제한다. 다시 open() 하면 점유 오류 없이 다시 잡힌다 (F-08-R11)."""
        if threading.get_ident() in self._in_callback:
            raise GpioContractError(
                "콜백 안에서 close() 를 부르면 안 된다 - 닫는 일이 바로 그 콜백 스레드를 "
                "멈추는 일과 겹친다(gpiozero 의 GPIOThread.stop 이 join 한다). 닫으라는 지시를 "
                "이벤트 루프로 넘기고 루프에서 close() 를 불러라 "
                "(backend/control/node.py 의 call_soon_threadsafe)."
            )
        devices, self._devices = self._devices, {}
        # ⚠️ **해제하기 전에 닫는다** (gpio_led.close() 와 같은 차례). 일부러 닫는 자리라, 여기서
        #    닫다가 나는 예외는 「이미 적은 장애의 뒷정리」가 아니라 **소식**이다. 뒤에서 닫으면
        #    _close_device 가 아직 열린 구간을 보고 그 줄을 눌러 버린다 — 다음 기동이
        #    GPIOPinInUse 로 죽는데 로그가 조용하다.
        #    지금은 열린 부품의 LogGate 가 늘 닫혀 있어 티가 안 나지만, 차례로 막아 둔다.
        self._missing_gate.clear()
        for gate in self._part_gates.values():
            gate.clear()
        # 닫기 LogGate 도 같이 연다. 일부러 닫는 자리라 여기서 나는 예외는 **처음부터** 적는다.
        for gate in self._close_gates.values():
            gate.clear()
        for name, device in devices.items():
            self._close_device(name, device)
        # ⚠️ **해제한 뒤에 한 번 더 비운다** (gpio_led.close() 와 같은 자리, S15P31E111-152).
        #    위에서 비운 LogGate 에 방금 _close_device 의 실패가 run=1 로 들어앉는다. 그대로 두면
        #    **다음 진짜 장애의 첫 줄이 2번째가 되어 눌린다** — 붙이다 예외가 난 뒤의 닫기 실패가
        #    그렇다. 「핀을 해제하고 이 부품 없이 계속 간다」가 거짓인데 바로잡을 줄이 사라진다.
        #    ⚠️ 이 LogGate 는 every=0 이라 **꼬리도 없다.** 그 부품이 다시 열려 _open_device 가
        #    비워 줄 때까지 영영 조용하다 — gpio_led 쪽(1000마다 한 줄)보다 나쁘다.
        for gate in self._close_gates.values():
            gate.clear()
        self._missing = ()

    def state_changed(self) -> None:
        """단말 상태가 바뀌었다. 지금부터 settle_s 동안 버튼 입력을 안 받는다 (F-08-R8).

        상태를 아는 것은 이 층이 아니라 백엔드 A 다. 그래서 「언제 바뀌었나」를 밖에서 받는다.
        다이얼은 안 막는다 — 메뉴 이동은 발언권 상태와 상관이 없다.
        """
        self._gate.shut()

    def __enter__(self) -> GpioInput:
        self.open()
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    @contextmanager
    def _callback_scope(self) -> Iterator[None]:
        """지금 이 스레드가 사건을 내보내는 중이라고 적어 둔다. close() 가 이것을 본다.

        ⚠️ 겹친 횟수를 센다. 「들어와 있다/아니다」 한 칸으로 두면, 콜백 안에서 또 사건이
        나는 경우(mock 핀에서는 그럴 수 있다) 안쪽이 끝나면서 바깥쪽 자국까지 지운다 —
        그러면 바깥 콜백 안에서 close() 가 그냥 통과한다.

        ⚠️ 「마지막으로 콜백을 돈 스레드」로 적으면 안 된다. mock 핀에서는 콜백이 **민 쪽의
        스레드**에서 불려서, 그렇게 적으면 그 뒤로 그 스레드의 close() 가 전부 막힌다
        (2026-10-28 --mock 을 돌려 보고 잡았다).
        """
        me = threading.get_ident()
        self._in_callback[me] = self._in_callback.get(me, 0) + 1
        try:
            yield
        finally:
            depth_left = self._in_callback[me] - 1
            if depth_left:
                self._in_callback[me] = depth_left
            else:
                del self._in_callback[me]

    def _on_button_pressed(self) -> None:
        with self._callback_scope():
            if not self._gate.allow():
                return
            self.presses += 1
            self._emit(self._on_press)

    def _on_dial_pressed(self) -> None:
        with self._callback_scope():
            self.selects += 1
            self._emit(self._on_select)

    def _on_clockwise(self) -> None:
        self._step(+1)

    def _on_counter_clockwise(self) -> None:
        self._step(-1)

    def _step(self, direction: int) -> None:
        with self._callback_scope():
            self.steps += direction
            self._emit(self._on_rotate, direction)

    def _emit(self, callback, *args) -> None:
        if callback is None:
            return
        try:
            callback(*args)
        except GpioContractError:
            # 계약 위반은 삼키지 않는다. 부르는 쪽을 고쳐야 하는 일이고, 아래에서 같이 받으면
            # "사건 하나 버렸다" 로 묻힌다.
            #
            # ⚠️ 다만 **올려 보내기 전에 적는다.** 이 예외는 gpiozero 의 핀 스레드로 올라가는데
            #    그 스레드는 받아 주는 데가 없어서 그대로 죽는다 — 그러면 그 부품이 로그 한 줄
            #    없이 조용히 먹통이 된다. mock 핀에서는 민 쪽 스레드로 올라와서 이게 안 보인다.
            _log.exception("계약 위반이다. 이 핀의 사건 스레드가 여기서 죽는다")
            raise
        except Exception:
            # ⚠️ 받는 쪽이 터져도 핀은 계속 돈다. 예외를 gpiozero 스레드로 올려 보내면 그
            # 장치의 이벤트 스레드가 죽고, 그 뒤로는 **눌러도 아무 일이 안 일어난다** —
            # 못 세는 쪽으로 조용히 틀리는 모양이다.
            # 매번 쓰면 그 I/O 가 다시 입력을 흘린다. 그렇다고 **처음 한 번만** 쓰면, 시작할 때
            # 한 번 예외가 난 뒤로 받는 쪽이 아예 고장 나도 로그가 통째로 조용하다 — 그 자리를
            # 1·10·100… 으로 벌려 둔다. LogGate 의 기본값이 그것이다.
            if self._consumer_gate.fail():
                _log.exception(
                    "사건을 넘기다 예외가 났다 (%d번째). 이 사건은 버리고 계속한다", self.consumer_errors
                )


class MockDial:
    """mock 핀으로 다이얼을 돌린다. 시험과 `--mock` 용이고 단말에서는 안 쓰인다.

    규칙 둘이 들어 있다 (2026-10-28 실측 「엔코더 흉내가 첫 칸을 먹던 것」).
      ① 판마다 핀 공장을 새로 만든다. close() 가 핀 상태를 지우지 않아서, 같은 공장을 계속
         쓰면 앞 판의 끝 상태가 다음 판의 출발 상태가 된다.
      ② RotaryEncoder 는 핀을 **풀업**으로 연다. drive_low() 가 코드에 1 로 보인다. 그래서
         뒤집어서 민다. 이걸 안 뒤집으면 출발 위상이 어긋나 **첫 칸을 먹는다** — 라이브러리가
         방향 전환에서 한 칸 먹는 것처럼 보여서, 없는 결함에 보정을 넣을 뻔했다.
    """

    # 코드가 보아야 하는 값의 차례 (gpiozero 주석: 오른쪽 0,2,3,1 / 왼쪽 0,1,3,2)
    CLOCKWISE = ((0, 0), (1, 0), (1, 1), (0, 1))
    COUNTER_CLOCKWISE = ((0, 0), (0, 1), (1, 1), (1, 0))

    def __init__(self, pins: GpioPins = GpioPins(), factory=None) -> None:
        from gpiozero.pins.mock import MockFactory

        self.factory = factory or MockFactory()
        self.pins = pins
        self._a = self.factory.pin(pins.dial_a)
        self._b = self.factory.pin(pins.dial_b)
        self._drive(0, 0)  # 출발 상태를 코드가 보는 (0,0) 으로

    def _drive(self, a: int, b: int) -> None:
        (self._a.drive_low if a else self._a.drive_high)()  # ⚠️ 풀업이라 뒤집는다
        (self._b.drive_low if b else self._b.drive_high)()

    def turn(self, steps: int) -> None:
        """오른쪽이면 양수, 왼쪽이면 음수."""
        sequence = self.CLOCKWISE if steps >= 0 else self.COUNTER_CLOCKWISE
        for _ in range(abs(steps)):
            for a, b in sequence[1:] + sequence[:1]:  # (0,0) 에서 한 바퀴 돌아 제자리
                self._drive(a, b)

    def press(self, pin_number: int) -> None:
        """버튼·다이얼 누름. Button 도 풀업이라 눌림이 drive_low 다."""
        pin = self.factory.pin(pin_number)
        pin.drive_low()
        pin.drive_high()


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="다이얼·버튼 어댑터를 눈으로 확인한다")
    parser.add_argument("--mock", action="store_true", help="mock 핀으로 돈다 (기기 없이)")
    parser.add_argument("--seconds", type=float, default=10.0, help="실제 핀일 때 받는 시간")
    args = parser.parse_args()

    pins = GpioPins()
    factory = None
    dial = None
    if args.mock:
        dial = MockDial(pins)
        factory = dial.factory

    gpio = GpioInput(
        pins=pins,
        pin_factory=factory,
        on_press=lambda: print("버튼"),
        on_rotate=lambda step: print(f"다이얼 {step:+d}"),
        on_select=lambda: print("다이얼 누름"),
    )
    opened = gpio.open()
    print(f"핀 {pins} · 전부 열림: {opened}" + (f" · 못 연 것 {gpio.missing}" if not opened else ""))
    if args.mock and dial is not None:
        dial.turn(+3)
        dial.turn(-1)
        dial.press(pins.button)
        # ⚠️ 창을 먼저 닫고 간다. 앞 누름이 이미 창을 열어 둬서, 그냥 이어서 누르면
        #    state_changed() 를 빼도 똑같이 막힌다 — 막은 주체가 틀린 채로 통과한다.
        time.sleep(gpio.timing.settle_s + 0.02)
        gpio.state_changed()
        dial.press(pins.button)  # 상태가 막 바뀌었다 — 이것은 막힌다
        dial.press(pins.dial_switch)
    else:
        print(f"{args.seconds}초 동안 받는다. 눌러 보고 돌려 봐라")
        time.sleep(args.seconds)
    print(f"회전 합계 {gpio.steps:+d} · 버튼 {gpio.presses}회(막은 것 {gpio.blocked}회) · 다이얼 누름 {gpio.selects}회")
    gpio.close()
    print(f"닫힘: {not gpio.is_open}")


if __name__ == "__main__":
    main()
