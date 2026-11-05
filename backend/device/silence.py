# silence.py: 무음이 한도에 닿았는지 재는 자리 (S15P31E111-161)
#
# 무음 = 지금 − 마지막으로 글자가 나온 시각 (2026-10-25 결정, AI 트랙 확인 10/26).
# 글자가 아직 없으면 마이크를 연 시각부터 잰다 (contract/events.py SilenceReached).
# 한도 값은 MicOpen.silence_limit_s 가 준다. 여기에 10 을 박지 않는다 (D-30).
#
# ---- ⚠️ 왜 **소리 콜백 밖**에서 재나 ----
#
# 같은 규칙을 두 자리에 두고 네 회차를 돌렸다 (2026-11-04 노트북 WSL, sensevoice,
# 노트 실측/결과_T2_무음을_어디서_재나와_긴_말_반납.md).
#
#   회차                            소리 콜백 안   제 스레드
#   1 대조군 - 쉼 1초로 말한다          신호 없음     27.2초 (말 끝난 뒤)
#   2 이어 말한다 (WAV 세 개)          신호 없음     25.2초 (말 끝난 뒤)
#   3 말 끝나고 무음이 이어진다          14.5초       14.5초
#   4 ⚠️ 블록이 끊긴다 (마이크가 죽음)   **신호 없음**  14.5초
#
# 회차 1·2 가 대조군이다 - **말하는 동안에는 둘 다 신호를 안 보냈다.** 그래야 3·4 의 「보냈다」가
# 셀 수 있는 값이 된다. 회차 3 에서는 정상이라 둘이 같다.
# 가르는 것은 속도가 아니라 **블록이 안 올 때도 도는가**다.
# 마이크는 뽑혀도 예외가 발생하지 않고 플래그도 안 선다(device/audio_in.py). 소리 콜백
# 안에서 재면 그 회차에서 신호가 영영 안 나가 발언권이 안 풀린다.
#
# ---- 개방 한 번에 한 번만 알린다 ----
#
# 두 번 보내면 A 가 두 번 반납한다 (contract/events.py SilenceReached). 한 번 보낸 뒤에는
# 다음 open() 까지 아무 일도 안 한다 - mark() 도 close() 도 조용히 지나간다.
#
# ---- 깨어나는 자리를 세어 둔다 ----
#
# 스레드는 **남은 시간만큼** 기다린다. 깨우는 것은 open · mark · close · stop 뿐이다.
# 0.1초마다 깨서 보는 식으로 짜면 발언 하나에 백 번 넘게 깨는데, 그 백 번이 보는 것은
# 이 객체의 필드 둘뿐이다.
#
# ---- ⚠️ 규칙과 현실이 부딪히는 자리 (이 모듈이 못 푸는 것) ----
#
# 안 쉬고 10초 넘게 말하면 **말하는 중에 반납된다.** 글자는 쉬어야 나오는데(2026-11-04
# 실측: 쉬지 않는 26.8초 발언에서 첫 글자가 17.47초, 그다음이 +10.50초), 무음은 그 글자
# 시각으로 재기 때문이다.
#
# ⚠️ **쉬면서 말해도 생각만큼 여유롭지 않다.** 같은 날 교육장 파이에서 1초씩 쉬며 25.2초를
#    말했더니 글자 사이 간격이 **3.16 ~ 5.28초**였다 (여섯 문장). 한도 10초의 절반이 넘는다.
#    한도를 8초로 주면 신호가 안 가고 3초로 주면 첫 글자(3.31초) 전에 간다 - 대조군 둘 다 섰다.
#
# ⚠️ **코드 결함이 아니라** D-03(한도 10초)과 VAD 끊는 길이(15초)가 부딪히는 자리다.
#    고치는 길 넷 중 둘은 내 바깥이다. 정해지면 이 주석도 같이 고친다.

import logging
import threading
import time

_log = logging.getLogger(__name__)

# 재는 스레드가 끝나기를 기다리는 시간. 이 스레드는 늘 Event 앞에 서 있어서 바로 끝난다.
_JOIN_S = 1.0


class SilenceWatch:
    """무음이 한도에 닿으면 on_reached(turn) 를 **한 번** 부른다.

    on_reached 는 **이 객체의 스레드**에서 불린다. 거기서 A 를 바로 부르면 안 된다 -
    loop.call_soon_threadsafe 로 넘기는 일은 부르는 쪽(device/device_b.py)이 한다
    (contract/events.py "스레드").

    부르는 순서
        start()                 처음 한 번. 스레드를 띄운다
        open(turn, limit_s)     마이크를 열 때. 이 순간부터 잰다
        mark()                  글자가 나왔을 때. 처음부터 다시 잰다
        close()                 마이크를 닫을 때. 신호 없이 끝난다
        stop()                  끝낼 때 한 번

    open · mark · close 는 어느 스레드에서 불러도 된다. mark() 는 받아 적는 쪽의 작업
    스레드에서, open · close 는 device_b 의 작업 스레드에서 온다.
    """

    def __init__(self, on_reached):
        self._on_reached = on_reached
        self._lock = threading.Lock()
        self._wake = threading.Event()  # 재는 스레드를 깨운다. 기다릴 시간이 바뀌었다는 뜻
        self._stopping = threading.Event()
        self._thread = None
        # --- 아래 셋은 _lock 안에서만 만진다 ---
        self._turn = None  # 재고 있는 개방의 발언 번호. 안 재고 있으면 None
        self._limit_s = 0.0
        self._deadline = 0.0  # time.monotonic() 기준

    @property
    def is_watching(self):
        """지금 재고 있나. 신호를 보낸 뒤에는 거짓이다."""
        with self._lock:
            return self._turn is not None

    @property
    def elapsed_s(self):
        """지금 개방에서 무음이 몇 초 흘렀나. 재고 있지 않으면 None.

        화면에 "무음 n/10초" 를 보이는 데 쓴다 (device/screen_ws.py, 계약 §5-2 silenceSec).
        **읽기만 한다** - 재는 스레드를 깨우지 않고 시한도 안 민다.

        ⚠️ 한도에 닿아 신호를 보낸 뒤에는 None 이다. 개방 한 번에 한 번만 알리느라 그때
           _turn 을 비우기 때문이다 (위 "개방 한 번에 한 번만 알린다"). 그 직후 A 가 마이크를
           닫으므로 화면도 곧 발언 중이 아니게 된다 - 둘 사이의 짧은 구간에서는 칸이 빈다.
        """
        with self._lock:
            if self._turn is None:
                return None
            return max(0.0, self._limit_s - (self._deadline - time.monotonic()))

    def start(self):
        if self._thread is not None:
            return  # 두 번 불러도 스레드는 하나다
        self._thread = threading.Thread(target=self._run, name="silence-watch", daemon=True)
        self._thread.start()

    def open(self, turn, limit_s):
        """이 순간부터 limit_s 초를 잰다. 신호를 보낸 개방을 다시 열어도 된다."""
        with self._lock:
            self._turn = turn
            self._limit_s = float(limit_s)
            self._deadline = time.monotonic() + self._limit_s
        self._wake.set()

    def mark(self):
        """글자가 나왔다. 처음부터 다시 잰다. 재고 있지 않으면 아무 일도 없다."""
        with self._lock:
            if self._turn is None:
                return
            self._deadline = time.monotonic() + self._limit_s
        self._wake.set()

    def close(self):
        """이 개방은 끝났다. 신호를 안 보낸다."""
        with self._lock:
            self._turn = None
        self._wake.set()

    def stop(self, timeout=_JOIN_S):
        """끝낼 때 한 번. 스레드를 세운다.

        timeout 을 부르는 쪽이 준다. 단말은 **다 합쳐** 5초 안에 끝나야 하는데 세우는 스레드가
        여럿이라, 각자 제 시한을 쓰면 합이 예산에 닿는다 (device/device_b.py close).
        """
        thread, self._thread = self._thread, None
        if thread is None:
            return  # start() 전이거나 이미 세웠다
        self._stopping.set()
        self._wake.set()
        thread.join(timeout=max(0.0, timeout))
        if thread.is_alive():
            # 조용히 지나가면 끝낸 뒤에 무음 신호가 한 번 더 나가는 것을 아무도 모른다
            _log.error("무음을 재는 스레드가 %.1f초 안에 안 끝났다", timeout)

    # ---- 재는 스레드 ----

    def _run(self):
        while not self._stopping.is_set():
            # ⚠️ 읽기 **전에** 지운다. 읽은 뒤에 지우면 그 사이에 들어온 mark() 를 흘린다.
            self._wake.clear()
            # ⚠️ 그런데 _stopping 은 위 while 에서 **지우기보다 먼저** 읽었다. 그 사이에 stop()
            #    이 들어왔으면 방금 지우기가 그 신호를 지웠고, 아래 시한 없는 wait() 에 걸려
            #    영영 안 깬다. stop() 이 _stopping 을 _wake 보다 **먼저** 세우므로, 지운 뒤에
            #    한 번 더 보면 닫힌다
            if self._stopping.is_set():
                return
            with self._lock:
                turn, deadline = self._turn, self._deadline
            if turn is None:
                self._wake.wait()  # 열릴 때까지. stop() 도 이 자리를 깨운다
                continue
            left = deadline - time.monotonic()
            if left > 0:
                self._wake.wait(left)
                continue
            with self._lock:
                # 기다리는 사이에 글자가 나왔거나(deadline 이 밀렸다) 닫혔으면 안 보낸다
                if self._turn != turn or time.monotonic() < self._deadline:
                    continue
                self._turn = None  # 개방 한 번에 한 번. 다음 open() 까지 안 보낸다
            try:
                self._on_reached(turn)
            except Exception:
                # 여기서 올려 보내면 스레드가 죽어 **다음 발언부터 신호가 영영 안 나간다**.
                # 한 발언을 잃는 것과 기능이 통째로 없어지는 것은 다르다
                _log.exception("무음 한도를 알리다 예외가 발생했다 (발언 %s)", turn)
