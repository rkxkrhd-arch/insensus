# mic_meter.py: 발언 중 마이크 소리를 1초 단위로 센다. 크기(dBFS)와 말소리 여부 (S15P31E111-197)
#
# 두 군데에 쓴다.
#   무음 시계의 문턱   1초 크기가 문턱 이상인 마지막 시각(loud_at). device_b 가 VAD 말소리 시각과 겹쳐 본다
#   발언 요약 한 줄    마이크를 닫을 때 「왜 문장이 안 나왔나」를 가르는 값 (summary)
#
# ---- 크기는 직류를 뺀 RMS ----
#
# 파이의 USB 카드는 모든 샘플이 +163 쯤에 얹혀 온다 (audio_in.py _levels, 실측 2026-10-27 ssafy-03:
# 조용한 방 평균 +163.3 · 표준편차 4.4). 그대로 재면 조용한 방이 -46 dBFS 로 문턱을 넘어, 무음 시계의
# 「VAD 그리고 크기」가 사실상 VAD 하나가 되고 요약의 크기도 30 dB 높게 찍힌다 (!100 리뷰, 이정범님).
# 그래서 1초마다 합과 제곱합을 같이 모아 제곱합/n − (합/n)² 로 잰다. 같은 방이 -77 dBFS 다.
# _levels 를 그대로 부르지 않는 까닭: 그쪽은 넘겨받은 바이트 한 덩어리의 직류를 빼고 표본마다 파이썬
# 목록을 만든다. 여기는 블록 50개에 걸쳐 쌓아 1초에 한 번 빼야 하고, 소스 스레드라 싸야 한다. 셈은 같다.
#
# ---- 문턱 -50 dBFS ----
#
# 받아 적는 쪽이 구간을 버리는 크기에 맞췄다 (ai/config/default.yaml asr.filters.min_rms 0.003 = -50.5 dBFS).
# 그보다 작은 말은 low_energy 로 버려져 문장이 안 되므로, 그 소리로 발언을 이어 줄 까닭이 없다.
# 노트북 재현(2026-11-09, 진짜 SenseVoice): 1초 크기 중앙 -52.7 dBFS 인 말은 VAD 가 33.7초 내내 말로
# 봤는데 구간 둘이 다 low_energy 로 버려졌다. 직류를 뺀 조용한 방(-77)과는 27 dB 떨어져 있다.
# ⚠️ 받아 적는 쪽 min_rms 는 직류를 **안 뺀다** (ai/src/interp/asr/filters.py reject_reason 의 RMS,
#    sensevoice.py 는 int16 을 32768 로 나누기만 한다). 직류가 +98 (0.003 × 32768) 이상이면 그것만으로
#    0.003 을 넘는다. +163 이면 파이에서 low_energy 가 안 걸린다. 이 문턱은 직류 없는 소리에서 0.003 과
#    같은 자리다. 그래서 직류가 있으면 이쪽이 더 엄격하다 - -50 밑 작은 말은 문장이 나와야만 시계를 민다.
#    받아 적는 쪽이 직류를 빼면 다시 같은 자리다 (ai 영역, 이 스토리에서 안 고친다).
# ⚠️ 옆 단말 스피커 소리(메아리)는 이 문턱으로 다 못 거른다 - 가까우면 문턱을 넘는다. 그쪽은
#    silence.py 의 「말소리만으로 늘리는 한계」가 막는다.
# ⚠️ 1초 크기와 구간 크기는 같은 값이 아니다. 1초 안의 쉼이 크기를 낮춘다. Pi 에서 기록을 본 뒤 다시 본다.
#
# ---- 값 ----
#
# feed 는 소스 스레드에서 블록마다 불린다. 블록 예산은 20 ms 이고 넘기면 블록을 **잃는다**
# (device_b.py _deliver). 블록 하나에 노트북 11 µs (예산의 0.06%, 2026-11-09 timeit 중앙 10.8~11.7).
# 직류를 빼기 전 같은 재기로 8 µs 였다 - 합을 더하는 몫이 3 µs 다. 파이에서는 안 쟀다.
# 1초에 한 번 값을 닫을 때만 락을 잡는다.

import array
import math
import statistics
import sys
import threading
import time

from device.audio_in import SAMPLE_RATE

LOUD_DBFS = -50.0  # 1초 크기 문턱 (머리 「문턱 -50 dBFS」)
_FULL = 32768.0


def dbfs(sum_squares, count, total=0):
    """제곱합·합·표본 수로 직류를 뺀 RMS 크기(dBFS). 흔들림이 없으면 -inf (머리 「크기는 직류를 뺀 RMS」).

    분산 제곱합/n − (합/n)² 를 정수 n·제곱합 − 합² 로 센다. 실수로 빼면 직류가 클 때 자릿수를 잃는다.
    """
    if count == 0:
        return -math.inf
    spread = count * sum_squares - total * total
    if spread <= 0:
        return -math.inf
    return 10.0 * math.log10(spread / (count * count * _FULL * _FULL))


def _fmt(level):
    return "-∞" if level == -math.inf else f"{level:.1f}"


class MicMeter:
    """발언 한 번의 소리를 1초 단위로 모은다.

    voice_at 은 받아 적는 쪽 VAD 가 마지막으로 말소리를 본 시각(time.monotonic)을 돌려주는 함수다.
    None 을 돌려주면 1초 값의 말소리 칸도 None 이다 (못 들었거나 모른다 - _voiced).

    스레드
      reset    작업 스레드. 마이크를 열기 **전에** 부른다 - 그때는 소스 스레드가 안 돈다
      feed     소스 스레드
      loud_at · seconds · summary   어느 스레드에서 읽어도 된다
    """

    def __init__(self, voice_at=None, *, loud_dbfs=LOUD_DBFS, window_samples=SAMPLE_RATE):
        self._voice_at = voice_at
        self.loud_dbfs = loud_dbfs
        self._window = window_samples
        self._lock = threading.Lock()
        self._seconds = []  # (닫은 시각, dBFS, 말소리 True·False·None). _lock 안에서만
        self._loud_at = None  # _lock 안에서만
        # --- 아래는 소스 스레드만 만진다 (reset 은 소스가 안 돌 때) ---
        self._total = 0  # 표본의 합 (직류)
        self._sum = 0  # 제곱합
        self._count = 0
        self._window_started = time.monotonic()

    def reset(self):
        with self._lock:
            self._seconds = []
            self._loud_at = None
        self._total = 0
        self._sum = 0
        self._count = 0
        self._window_started = time.monotonic()

    def feed(self, pcm):
        """블록 하나 (int16 리틀엔디언). 1초가 차면 값 하나를 닫는다."""
        samples = array.array("h")
        samples.frombytes(pcm[: len(pcm) - len(pcm) % 2])
        if sys.byteorder == "big":
            samples.byteswap()
        self._total += sum(samples)
        self._sum += math.sumprod(samples, samples)
        self._count += len(samples)
        if self._count >= self._window:
            self._close_window()

    def _close_window(self):
        now = time.monotonic()
        level = dbfs(self._sum, self._count, self._total)
        voice = self._read_voice()
        voiced = None if voice is None else voice > self._window_started
        with self._lock:
            self._seconds.append((now, level, voiced))
            if level >= self.loud_dbfs:
                self._loud_at = now
        self._total = 0
        self._sum = 0
        self._count = 0
        self._window_started = now

    def _read_voice(self):
        if self._voice_at is None:
            return None
        try:
            return self._voice_at()
        except Exception:
            return None  # 소스 스레드에서 올려 보내면 이 블록을 잃는다. 요약의 말소리 칸이 「모름」이 될 뿐이다

    @property
    def loud_at(self):
        """1초 크기가 문턱 이상이었던 마지막 1초를 닫은 시각. 없으면 None."""
        with self._lock:
            return self._loud_at

    def seconds(self):
        """닫힌 1초 값들의 복사본 [(닫은 시각, dBFS, 말소리)]."""
        with self._lock:
            return list(self._seconds)

    def summary(self, opened_at, closed_at, said_at):
        """발언 한 번의 요약 한 줄. said_at 은 문장이 나온 시각들이다.

        「문장 없던 가장 긴 구간」에서 말소리와 크기를 같이 보면 문장이 안 나온 이유가 갈린다.
          말소리 많음 · 크기 문턱 아래   소리가 작다 (받아 적는 쪽이 low_energy 로 버린다. 파이는 머리 ⚠️)
          말소리 많음 · 크기 문턱 이상   구간이 길거나 다른 사유로 걸렀다 (interp.asr 의 asr_segment rejected)
          말소리 없음 · 크기 문턱 이상   말이 아닌 소리 (잡음)
          말소리 없음 · 크기 문턱 아래   조용했다
        """
        rows = self.seconds()
        if not rows:
            return "1초가 안 차서 크기 값이 없다"
        levels = [level for _, level, _ in rows]
        loud = sum(level >= self.loud_dbfs for level in levels)
        said = sorted(t for t in said_at if opened_at <= t <= closed_at)
        marks = [opened_at, *said, closed_at]
        gap_from, gap_to = max(zip(marks, marks[1:]), key=lambda pair: pair[1] - pair[0])
        in_gap = [row for row in rows if gap_from < row[0] <= gap_to]
        parts = [
            f"크기 중앙 {_fmt(statistics.median(levels))} · 최대 {_fmt(max(levels))} dBFS",
            f"문턱({self.loud_dbfs:.0f}) 넘은 1초 {loud}/{len(rows)}",
            f"말소리 {self._voiced(rows)}",
            f"문장 {len(said)}개",
            f"문장 없던 가장 긴 구간 {gap_to - gap_from:.1f}초 (말소리 {self._voiced(in_gap)}"
            + (f" · 크기 중앙 {_fmt(statistics.median(l for _, l, _ in in_gap))} dBFS)" if in_gap else ")"),
        ]
        return " · ".join(parts)

    @staticmethod
    def _voiced(rows):
        """말소리였던 1초 수. ⚠️ None 은 「VAD 를 안 돌리는 엔진」과 「이번 발언에서 아직 못 들었다」 둘 다다
        (sensevoice 는 발언마다 None 으로 비운다). 그래서 다 None 이면 「없음·모름」이라고 쓴다."""
        known = [voiced for _, _, voiced in rows if voiced is not None]
        if not known:
            return "없음·모름"
        return f"{sum(known)}/{len(rows)}초"
