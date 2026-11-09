# silence.py: 무음이 한도에 닿았는지 재는 자리 (S15P31E111-161 · -197)
#
# 무음 = 지금 − 마지막으로 **들은** 시각. 들은 시각은 둘 중 늦은 것이다.
#   글자     마지막으로 문장이 나온 시각 (2026-10-25 결정, AI 트랙 확인 10/26). 없으면 마이크를 연 시각
#   말소리   VAD 가 말로 보고 1초 크기가 문턱 이상인 마지막 시각 (-197). 부르는 쪽이 voice_at 으로 준다
# 한도 값은 MicOpen.silence_limit_s 가 준다. 여기에 10 을 박지 않는다 (D-30).
#
# ---- 말소리로도 다시 세는 이유 (-197) ----
#
# 글자는 쉬어야 나오고 걸러지기도 한다. 11/09 발언 16 에서 마지막 문장 뒤 20초 동안 문장이 없어
# 말하는 중에 반납됐다. 노트북 재현(진짜 SenseVoice, 실시간): 쉬지 않는 말의 첫 문장이 18.5초,
# 5초 쉬고 이어 말하면 23.2초에 나왔다. 작은 말(-53 dBFS)은 VAD 가 말로 보는데 low_energy 로 버려져
# 문장이 끝까지 안 나왔다.
#
# ---- ⚠️ 말소리만으로 늘리는 한계 (VOICE_GRACE_S) ----
#
# 옆 단말 스피커 소리(메아리, 11/09 발언 1 #4)와 근처 사람 말도 VAD 에는 말소리다. 그래서 말소리만으로는
# **마지막 글자(없으면 연 때) + 한도 + 20초**를 넘겨 늘리지 않는다. 20초 = VAD 최대 구간 15초
# (ai/config/default.yaml vad_max_speech_s) + 확정 2.5초 + 여유 2.5초. 쉬지 않고 말해도 그 안에 문장이
# 하나는 나온다 (말소리가 한도 안에 시작했다면). 그 안에 문장이 없으면 걸러지는 소리로 보고 반납한다.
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
# 말소리(-197)는 깨우지 않는다. 시한에 깨어 말소리 시각을 읽고, 시한이 밀렸으면 그만큼 다시 잔다.
# 말소리는 시한을 **늦추기만** 하므로 미리 깰 까닭이 없다.
#
# ---- 말소리를 모르는 회차 ----
#
# voice_at 을 안 주거나 None 을 돌려주면 글자만 본다 (고치기 전과 같다). VAD 를 안 돌리는 엔진(mock),
# 받아 적는 쪽이 꺼진 회차가 그렇다. 그 회차에는 2026-11-04 실측대로 안 쉬고 길게 말하면 말하는 중에
# 반납된다 (쉬지 않는 26.8초 발언에서 첫 글자 17.47초).

import logging
import threading
import time

from device.log_gate import LogGate

_log = logging.getLogger(__name__)

# 재는 스레드가 끝나기를 기다리는 시간. 이 스레드는 늘 Event 앞에 서 있어서 바로 끝난다.
_JOIN_S = 1.0

# 말소리만으로 늘리는 한계: 마지막 글자(없으면 연 때) + 한도 + 이 값 (머리 「말소리만으로 늘리는 한계」)
VOICE_GRACE_S = 20.0


def deadline(heard_at, limit_s, voice_at=None, grace_s=VOICE_GRACE_S):
    """무음 시한. heard_at 은 연 시각과 마지막 글자 시각 중 늦은 것이다.

    voice_at(말소리 마지막 시각)이 heard_at 뒤면 voice_at + limit_s 까지 늘린다. 단
    heard_at + limit_s + grace_s 를 넘기지 않는다. heard_at 이전의 말소리(지난 발언에서 남은 값)는 안 본다.
    """
    end = heard_at + limit_s
    if voice_at is not None and voice_at > heard_at:
        end = max(end, min(voice_at + limit_s, heard_at + limit_s + grace_s))
    return end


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

    voice_at 은 「말소리 마지막 시각(time.monotonic)」을 돌려주는 함수다. 모르면 None 을 돌려준다.
    ⚠️ 말소리로는 **깨우지 않는다.** 시한에 깨어났을 때 읽어서 늘어났으면 다시 잔다. 말하는 동안에도
       깨는 횟수는 한도마다 한 번쯤이다 (아래 「깨어나는 자리를 세어 둔다」).
    """

    def __init__(self, on_reached, voice_at=None, voice_grace_s=VOICE_GRACE_S):
        self._on_reached = on_reached
        self._voice_at = voice_at
        self._grace_s = float(voice_grace_s)
        self._voice_gate = LogGate()  # 「말소리를 읽다 예외가 발생했다」를 누른다. 시한마다 쌓이지 않게
        self._lock = threading.Lock()
        self._wake = threading.Event()  # 재는 스레드를 깨운다. 기다릴 시간이 바뀌었다는 뜻
        self._stopping = threading.Event()
        self._thread = None
        # --- 아래 셋은 _lock 안에서만 만진다 ---
        self._turn = None  # 재고 있는 개방의 발언 번호. 안 재고 있으면 None
        self._limit_s = 0.0
        self._heard_at = 0.0  # 연 시각 또는 마지막 글자 시각. time.monotonic() 기준

    def _voice(self):
        """말소리 마지막 시각. 모르거나 읽다 예외가 발생하면 None - 그때는 글자만 본다."""
        if self._voice_at is None:
            return None
        try:
            return self._voice_at()
        except Exception:
            # 여기서 올려 보내면 재는 스레드가 죽어 **반납이 영영 안 간다.** 말소리를 못 읽는 것은
            # 고치기 전으로 돌아가는 것뿐이다
            if self._voice_gate.fail():
                _log.exception("말소리 시각을 읽다 예외가 발생했다. 글자만 보고 잰다")
            return None

    def _deadline_locked(self):
        return deadline(self._heard_at, self._limit_s, self._voice(), self._grace_s)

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
        ℹ️ 반납과 **같은 시한**에서 잰다 (-197). 말하는 동안에는 0 근처에 머물고, 말소리만으로 늘리는
           한계에 가까워지면 다시 오른다.
        """
        with self._lock:
            if self._turn is None:
                return None
            return max(0.0, self._limit_s - (self._deadline_locked() - time.monotonic()))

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
            self._heard_at = time.monotonic()
        self._wake.set()

    def mark(self):
        """글자가 나왔다. 처음부터 다시 잰다. 재고 있지 않으면 아무 일도 없다."""
        with self._lock:
            if self._turn is None:
                return
            self._heard_at = time.monotonic()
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
                turn = self._turn
                end = self._deadline_locked() if turn is not None else 0.0
            if turn is None:
                self._wake.wait()  # 열릴 때까지. stop() 도 이 자리를 깨운다
                continue
            left = end - time.monotonic()
            if left > 0:
                self._wake.wait(left)
                continue
            with self._lock:
                # 기다리는 사이에 글자나 말소리가 있었거나(시한이 밀렸다) 닫혔으면 안 보낸다
                if self._turn != turn or time.monotonic() < self._deadline_locked():
                    continue
                self._turn = None  # 개방 한 번에 한 번. 다음 open() 까지 안 보낸다
            try:
                self._on_reached(turn)
            except Exception:
                # 여기서 올려 보내면 스레드가 죽어 **다음 발언부터 신호가 영영 안 나간다**.
                # 한 발언을 잃는 것과 기능이 통째로 없어지는 것은 다르다
                _log.exception("무음 한도를 알리다 예외가 발생했다 (발언 %s)", turn)
