# log_gate.py: 같은 장애가 이어지는 동안 로그를 누른다 (S15P31E111-143)
#
# 돌려 보기
#   cd backend && ../.venv/bin/python -m pytest device/tests/test_log_gate.py -q
#
# 왜 따로 뺐나
#   로그는 device/ 의 **네 파일**에 37곳 있는데, 그중 **눌리는 14곳이 세 파일**에 있었고
#   누르는 방식이 **다섯**이었다 (2026-10-30 기준). 다섯이 각자 제 장치를 들고 있었다.
#
#     빗장 하나로 막기          gpio_led 의 _open_failed              4곳
#     1·10·100·1000 세기       gpio_led 5곳 · gpio_in 1곳             6곳
#     값이 바뀔 때만            gpio_led 1곳 · gpio_in 1곳             2곳
#     처음 한 번만              gpio_led 의 no_pattern == 1           1곳
#     이번 개방에서 처음 한 번    audio_in 의 _error_mark               1곳
#
#   다섯이 같은 일을 하는데 고치는 자리가 다섯이라, 한쪽을 고치면 다른 쪽이 어긋났다
#   (MR !54 리뷰 2026-10-29, 김상해님: "통일을 watchdog 보다 먼저 하면 좋겠습니다").
#   ⚠️ 다섯째(audio_in)는 스토리를 쓸 때 못 봤다. 거기는 "눌러 둔 뒤 닫을 때 합계를 찍는"
#      모양이라 세는 자리로만 보였는데, 적을지 말지를 정하는 줄이 같이 들어 있다.
#
# audio_out.py 의 **세던 자리**는 안 건드린다 — 거기엔 누르는 장치가 없다
#   ⚠️ 「audio_out 은 안 건드린다」였는데 S15P31E111-147 에서 **새 자리가 하나 생겼다** —
#      장치를 이름으로 고르다 못 찾는 자리다 (DeviceSink.open). 그건 발화마다 불리는
#      진짜 누를 자리라 이 그릇을 쓴다. 아래 이야기는 **원래 있던 mark 들**에 대한 것이다.
#   audio_out 의 _underflow_mark·_warning_mark 와 audio_in 의 _overflow_mark·_warning_mark 는
#   모양이 _error_mark 와 비슷해 보이지만 **하는 일이 다르다.**
#     _error_mark       if ... == 1   → **같은 줄을 또 적을까**를 정한다 (= 누른다)
#     나머지 mark 들     if odd:       → **적을 것이 있나**를 정한다 (구간 합계가 0 이면 안 적는다)
#   뒤엣것은 한 구간에 한 번만 불리는 자리(stop·close)라 눌릴 것이 애초에 없다. 그래서
#   이 그릇으로 안 옮긴다 (코드 리뷰 2026-10-30에서 같이 보자고 짚은 자리다).
#
# 가르는 것 하나 — 「누계」와 「이번 구간」은 **다른 수**다
#   누계      몇 번 죽었나.  진단에 쓴다.  **안 되돌린다**
#   이번 구간  이번 장애에서 몇 번째냐.  누를지 말지는 이 수로 정한다
#   둘을 한 칸으로 쓰면 어느 쪽으로 고쳐도 반대쪽이 깨진다. 누계를 지키면 두 번째 장애가
#   조용해지고, 두 번째 장애를 살리려고 0 으로 되돌리면 로그가 다시 초당 쌓인다.
#
# ⚠️ 구간의 끝은 「복구했다」가 아니라 「복구하고 한동안 멀쩡했다」다
#   핀이 죽어도 gpiozero 의 RGBLED() 생성은 되고 blink() 는 스레드를 띄우고 바로 돌아온다.
#   그래서 1초 watchdog 이 돌면 **매 tick 이 한 번씩 「복구」로 보인다.** 한 번의 성공으로
#   구간을 닫으면 장애-복구-장애-복구로 번갈아 돌면서 tick 마다 두 줄이 적힌다.
#   ok() 가 「언제부터 이어서 멀쩡한가」를 보는 이유다.
#
#   ⚠️ 그 settle_s=10초 는 **짐작이다.** 요구사항에도 실측에도 근거가 없다. 1초 watchdog 을
#      전제로 "10초쯤 멀쩡하면 복구로 친다" 로 고른 값이다. 설정으로 빼지 않았다 —
#      뺄 근거(어느 값이 맞는지 아는 사람·실측)가 아직 없어서, 부르는 쪽에서 숫자로 준다.
#
#   ⚠️ **횟수가 아니라 시계로 잰다.** 처음엔 「연속 성공 N번」으로 셌는데, 그러면 답이
#      **ok() 를 몇 번 부르느냐**에 딸려 간다 — 같은 1초 안에 두 군데서 부르면 N 이 반으로
#      줄고, 한 군데서도 안 부르면 구간이 영영 안 닫힌다. gpio_led 에서 두 가지가 다 났고
#      (코드 리뷰 2026-10-30), 세 번째는 **파이 실측**이 찾았다 — 코드 리뷰와
#      시험 775개가 못 본 것을 기기가 찾았다. 시계로 재면 여러 번 불러도 무해하다.
#      gpio_in 의 _PressGate 가 같은 이유로 시계를 본다 (now 를 주입받아 가짜 시계로 시험한다).
#
# 스레드
#   이 그릇은 락을 든다. gpio_in 의 소비자 예외 자리는 버튼 스레드와 다이얼 스레드가
#   같이 부르고, audio_in 은 소리를 읽는 스레드가 부른다 — 한 스레드라고 둘 수 없다.
#   (_PressGate 가 같은 이유로 락을 든다.)

from __future__ import annotations

import threading
import time
from collections.abc import Callable

DEFAULT_STEPS = (1, 10, 100)
DEFAULT_EVERY = 1000
DEFAULT_SETTLE_S = 10.0  # 1초 watchdog 이면 열 tick 쯤. ⚠️ 짐작이다 — 머리 주석


class LogGate:
    """로그를 적을지 말지를 **제 안에서** 정한다. 세는 칸도 제가 든다.

    gpio_in 의 _PressGate 와 같은 모양이다 — 부르는 쪽은 참/거짓만 보고 줄을 쓴다.

        if gate.fail():
            _log.error("핀을 못 열었다 (%d번째)", gate.total)

    자리마다 다른 것은 **얼마나 벌려서 적느냐**뿐이고, 그것은 생성자 인자다.

        steps·every  이번 구간에서 몇 번째를 적나.  기본은 1·10·100 과 그 뒤 1000 마다
                     처음 한 번만 적을 자리는 steps=(1,) · every=0 으로 준다
        settle_s     몇 초를 이어서 멀쩡해야 구간이 닫히나 (ok() 가 참이 되나)

    ⚠️ **처음 한 번만**은 기본값이 아니다. 그렇게 두면 한 번 터진 뒤로 그 자리가 아예
    고장 나도 로그가 통째로 조용하다 (코드 리뷰 2026-10-28 gpio_in 의 소비자 예외).
    1·10·100 으로 벌려야 "계속 터지고 있다"가 보인다. 추적(traceback)이 붙거나 실시간
    콜백 안이라 I/O 가 비싼 자리에서만 steps=(1,) 로 좁힌다.
    """

    def __init__(
        self,
        *,
        steps: tuple[int, ...] = DEFAULT_STEPS,
        every: int = DEFAULT_EVERY,
        settle_s: float = DEFAULT_SETTLE_S,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        # ⚠️ **쓸 수 없는 값은 조용히 고치지 않고 터뜨린다** (CLAUDE.md 9절).
        #    settle_s 가 0 이면 ok() 가 한 번의 성공으로 구간을 닫는다 — 이 파일이 막으려고
        #    만들어진 바로 그 모양인데, 고쳐 주면 "눌리고 있다"고 믿는 채로 틀린다.
        #    적을 자리가 하나도 없는 조합(steps 가 비었고 every 가 0)도 같다. 그 그릇은
        #    영영 조용한데 suppressed 만 늘어서, 로그가 없는 것이 평온으로 읽힌다.
        #    부르는 쪽이 전부 이 저장소 안의 숫자라, 틀리면 시험이 바로 빨개진다.
        if not settle_s > 0:
            raise ValueError(f"settle_s 는 0 보다 커야 한다 (받은 값 {settle_s!r})")
        if not steps and not every:
            raise ValueError("steps 와 every 가 둘 다 비었다 - 아무것도 안 적는 그릇이다")
        # _run 은 1 부터 센다. 0 이하는 **영영 안 맞아서** 조용한 그릇이 되고,
        # every 가 음수면 _run % every 가 매번 0 이라 **아무것도 안 눌린다.** 둘 다 터뜨린다.
        if any(n < 1 for n in steps):
            raise ValueError(f"steps 는 1 이상이어야 한다 (받은 값 {steps!r})")
        if every < 0:
            raise ValueError(f"every 는 0 이상이어야 한다 (받은 값 {every!r})")
        self._steps = frozenset(steps)
        self._every = every
        self._settle_s = settle_s
        self._now = now
        self._lock = threading.Lock()
        self._run = 0  # 이번 구간에서 몇 번째 장애인가. 0 이면 구간이 안 열려 있다
        self._healthy_since: float | None = None  # 이 시각부터 **이어서** 멀쩡하다
        self._key: object = None  # 「값이 바뀔 때만」을 쓰는 자리에서 지난번 값
        self.total = 0  # 누계. **안 되돌린다** — 진단에 쓰는 값이다
        self.suppressed = 0  # 안 적은 횟수. 0 이 "장애가 없었다" 인지 "안 눌렀다" 인지 구별하려고 센다
        self.runs = 0  # 닫힌 구간 수 (= 복구한 횟수)

    @property
    def failing(self) -> bool:
        """지금 장애 구간 안인가. **구간이 열려 있나만 말한다.**

        ⚠️ **로그를 누르는 데 쓰지 않는다.** 앞에는 뒤따라 터지는 것(끄기·닫기)을 이 칸으로
        눌렀는데, 부르는 쪽이 놓기 **바로 앞에서** 구간을 열어서 그 조건이 늘 거짓이었다 —
        「핀을 놓았다」가 거짓인 채 로그가 통째로 조용했다 (gpio_in S15P31E111-149 ·
        gpio_led S15P31E111-152). 줄마다 **제 그릇**을 주는 쪽으로 바꿨다.
        그래서 지금 저장소 코드에서 이 칸을 읽는 곳은 없다 (시험만 본다).
        """
        return self._run > 0

    @property
    def run(self) -> int:
        """이번 구간에서 몇 번째인가. 구간이 닫혀 있으면 0 이다."""
        return self._run

    def fail(self, key: object = None) -> bool:
        """장애가 났다. **적을 때면 참.**

        key 를 주면 그 값이 바뀔 때 구간을 새로 연다 (= 「값이 바뀔 때만 적는다」).
        빠진 부품 목록처럼 **무엇이 빠졌나가 바뀌면 다시 알려야 하는** 자리에 쓴다.
        """
        with self._lock:
            self.total += 1
            self._healthy_since = None  # 장애가 났으니 "이어서 멀쩡했다"를 처음부터 다시 잰다
            if key != self._key:
                self._key = key
                self._run = 0  # 다른 장애다. 구간을 새로 연다 (복구가 아니라 runs 는 그대로)
            self._run += 1
            if self._run in self._steps or (self._every and self._run % self._every == 0):
                return True
            self.suppressed += 1
            return False

    def mark(self) -> None:
        """장애가 났다고 **표시만** 한다. 적을지는 묻지 않는다.

        같은 장애를 **다른 그릇이 적을 때** 쓴다. 뒷정리(끄기·닫기)를 누르려면 구간이 열려
        있어야 하는데, 그렇다고 이 그릇이 그 줄까지 맡으면 **다른 그릇의 첫 줄을 삼킨다** —
        먼저 난 열기 실패가 「점멸이 멈춰 있다」의 첫 번째를 먹었다
        (코드 리뷰 2026-10-30, gpio_led.check()).
        """
        with self._lock:
            self.total += 1
            self.suppressed += 1  # 이 그릇으로는 안 적었다
            self._healthy_since = None
            self._run += 1

    def ok(self) -> bool:
        """한 번 멀쩡했다. 구간이 **닫히면** 참 — 「복구했다」를 적을 때다.

        ⚠️ 한 번의 성공으로는 안 닫는다. settle_s 동안 **이어서** 멀쩡해야 닫는다 (머리 주석).

        **여러 번 불러도 된다.** 답은 몇 번 불렀느냐가 아니라 **언제부터 멀쩡했느냐**로 난다 —
        한 tick 에 두 군데서 불러도 구간이 빨리 안 닫히고, 한 군데서만 불러도 닫힌다.
        """
        with self._lock:
            if self._run == 0:
                return False  # 열린 구간이 없다. 알릴 복구도 없다
            now = self._now()
            if self._healthy_since is None:
                self._healthy_since = now  # 방금 멀쩡해졌다. 아직 "한동안" 이 아니다
                return False
            if now - self._healthy_since < self._settle_s:
                return False
            return self._close()

    def clear(self) -> bool:
        """확실히 멀쩡하다 — 구간을 **지금** 닫는다. 닫았으면 참.

        한 번의 성공이 결론인 자리에만 쓴다. gpio_in 의 버튼·다이얼은 장치를 만들고 붙이면
        그걸로 끝이라(뒤에서 조용히 죽는 스레드가 없다) 여기에 해당하고, 일부러 close() 한
        뒤처럼 **다음 장애를 처음부터 세야 하는** 자리도 여기다.

        ⚠️ gpio_led 의 핀은 여기에 **해당하지 않는다.** 점멸 스레드가 뒤에서 죽는다.
        """
        with self._lock:
            if self._run == 0:
                self._key = None
                return False
            return self._close()

    def _close(self) -> bool:
        self._run = 0
        self._healthy_since = None
        self._key = None
        self.runs += 1
        return True
