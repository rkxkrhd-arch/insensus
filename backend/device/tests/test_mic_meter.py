# test_mic_meter.py: 발언 중 소리를 1초 단위로 센다 (S15P31E111-197)
#
# 시험 이름은 영어로 쓴다 (2026-11-03 결정). 주석은 한국어다.

import array
import math
import random
import time

import pytest

from device.audio_in import BLOCK_BYTES, BLOCK_FRAMES, SAMPLE_RATE
from device.mic_meter import LOUD_DBFS, MicMeter, dbfs

BLOCKS_PER_SECOND = SAMPLE_RATE // BLOCK_FRAMES  # 50


def square(amplitude):
    """±amplitude 를 번갈아 내는 블록. RMS 가 amplitude 그대로라 크기를 셈 없이 안다."""
    return array.array("h", [amplitude, -amplitude] * (BLOCK_FRAMES // 2)).tobytes()


def level_of(amplitude):
    return 20 * math.log10(amplitude / 32768)


def one_second(meter, block):
    for _ in range(BLOCKS_PER_SECOND):
        meter.feed(block)


def test_a_square_wave_reads_its_own_level():
    meter = MicMeter()
    one_second(meter, square(3000))

    [(_, level, _)] = meter.seconds()
    assert level == pytest.approx(level_of(3000), abs=0.01)  # -20.8 dBFS


def test_silence_reads_minus_infinity():
    assert dbfs(0, 320) == -math.inf
    assert dbfs(0, 0) == -math.inf


def test_a_second_closes_only_when_it_is_full():
    meter = MicMeter()
    for _ in range(BLOCKS_PER_SECOND - 1):
        meter.feed(square(3000))
    assert meter.seconds() == []
    assert meter.loud_at is None

    meter.feed(square(3000))
    assert len(meter.seconds()) == 1


@pytest.mark.parametrize("amplitude, loud", [(104, True), (103, False)])
def test_the_loud_threshold_is_minus_fifty_dbfs(amplitude, loud):
    """경계: ±104 = -49.97 dBFS 는 넘고 ±103 = -50.06 dBFS 는 못 넘는다."""
    assert LOUD_DBFS == -50.0
    meter = MicMeter()
    one_second(meter, square(amplitude))

    assert (meter.loud_at is not None) is loud, f"{level_of(amplitude):.2f} dBFS"


# ---- 직류 오프셋 (!100 리뷰) ----
#
# 파이 USB 카드는 샘플이 +163 쯤에 얹혀 온다. 조용한 방 평균 +163.3 · 표준편차 4.4 (2026-10-27 ssafy-03).
PI_DC = 163.3
PI_QUIET_SD = 4.4


def pi_quiet_room(seed=197):
    """파이 조용한 방 1초를 블록으로. 직류를 빼면 RMS 는 표준편차쯤이다."""
    rng = random.Random(seed)
    for _ in range(BLOCKS_PER_SECOND):
        yield array.array("h", [round(rng.gauss(PI_DC, PI_QUIET_SD)) for _ in range(BLOCK_FRAMES)]).tobytes()


def with_dc(block, dc):
    samples = array.array("h")
    samples.frombytes(block)
    return array.array("h", [v + dc for v in samples]).tobytes()


def test_a_quiet_room_on_the_pi_card_stays_under_the_threshold():
    """직류를 안 빼면 -46.0 dBFS 로 문턱을 넘는다. 빼면 표준편차 4.4 의 크기 -77.4 다."""
    meter = MicMeter()
    for block in pi_quiet_room():
        meter.feed(block)

    [(_, level, _)] = meter.seconds()
    assert level == pytest.approx(level_of(PI_QUIET_SD), abs=0.3), f"{level:.1f} dBFS"
    assert meter.loud_at is None


@pytest.mark.parametrize("amplitude, loud", [(104, True), (103, False)])
def test_the_threshold_boundary_holds_on_top_of_the_pi_offset(amplitude, loud):
    """같은 경계(±104 넘고 ±103 못 넘음)가 직류 +163 위에서도 그대로다. 안 빼면 둘 다 -44.6 이라 넘는다."""
    meter = MicMeter()
    one_second(meter, with_dc(square(amplitude), 163))

    assert (meter.loud_at is not None) is loud


def test_a_stuck_value_has_no_level():
    """모든 표본이 +163 이면 흔들림이 0 이다. 소리가 아니다."""
    assert dbfs(163 * 163 * BLOCK_FRAMES, BLOCK_FRAMES, 163 * BLOCK_FRAMES) == -math.inf


def test_a_quiet_second_does_not_move_loud_at_back():
    """loud_at 은 「마지막으로 컸던 1초」다. 조용한 1초가 지워서는 안 된다."""
    meter = MicMeter()
    one_second(meter, square(3000))
    loud = meter.loud_at
    one_second(meter, square(10))

    assert meter.loud_at == loud


def test_each_second_says_whether_the_vad_heard_speech():
    heard = {"at": None}
    meter = MicMeter(voice_at=lambda: heard["at"])

    one_second(meter, square(3000))  # 이번 발언에서 아직 못 들었다 (sensevoice 는 None 으로 시작한다)
    heard["at"] = time.monotonic()
    one_second(meter, square(3000))  # 이 1초 안에 들었다
    one_second(meter, square(3000))  # 그 뒤 1초는 못 들었다

    assert [voiced for _, _, voiced in meter.seconds()] == [None, True, False]


def test_an_engine_without_vad_leaves_speech_unknown():
    meter = MicMeter(voice_at=lambda: None)
    one_second(meter, square(3000))

    assert [voiced for _, _, voiced in meter.seconds()] == [None]


def test_a_failing_voice_reader_does_not_raise_in_the_source_thread():
    """소스 스레드에서 예외가 발생하면 그 블록을 잃는다 (device_b.py _deliver)."""

    def boom():
        raise RuntimeError("못 읽는다")

    meter = MicMeter(voice_at=boom)
    one_second(meter, square(3000))

    assert [voiced for _, _, voiced in meter.seconds()] == [None]


def test_reset_forgets_the_last_opening():
    meter = MicMeter()
    one_second(meter, square(3000))
    for _ in range(10):
        meter.feed(square(3000))  # 덜 찬 1초

    meter.reset()

    assert meter.seconds() == []
    assert meter.loud_at is None
    for _ in range(BLOCKS_PER_SECOND - 1):
        meter.feed(square(3000))
    assert meter.seconds() == [], "지난 개방의 덜 찬 1초가 이번 1초를 채웠다"


def test_an_odd_byte_does_not_break_the_meter():
    meter = MicMeter()
    meter.feed(b"\x01")
    meter.feed(square(3000) + b"\x01")


# ---- 소리 요약 ----


def rows(meter, spec):
    """spec = [(닫은 시각, dBFS, 말소리)] 를 그대로 넣는다. 요약 셈만 본다."""
    meter._seconds = list(spec)
    return meter


def test_the_summary_points_at_the_longest_stretch_without_a_sentence():
    """발언 16 모양: 문장 다섯 뒤 20초 동안 문장이 없다. 그 구간의 말소리와 크기를 따로 낸다."""
    meter = MicMeter()
    spec = [(float(t), -30.0, True) for t in range(1, 29)]  # 문장이 나오던 동안: 크고 말소리
    spec += [(float(t), -55.0, True) for t in range(29, 49)]  # 그 뒤 20초: 말소리인데 작다
    rows(meter, spec)

    line = meter.summary(0.0, 48.1, [5.3, 13.4, 17.9, 21.0, 28.1])

    assert "문장 5개" in line
    assert "문장 없던 가장 긴 구간 20.0초 (말소리 20/20초 · 크기 중앙 -55.0 dBFS)" in line
    assert "문턱(-50) 넘은 1초 28/48" in line
    assert "말소리 48/48초" in line


def test_the_summary_without_vad_says_unknown():
    meter = rows(MicMeter(), [(1.0, -30.0, None), (2.0, -30.0, None)])

    line = meter.summary(0.0, 2.0, [])

    assert "말소리 없음·모름" in line
    assert "문장 0개" in line
    assert "가장 긴 구간 2.0초" in line


def test_a_sentence_after_the_mic_closed_is_not_in_the_gap():
    """마이크를 닫은 뒤 확정된 문장(D-32)은 열린 동안의 구간을 나누지 않는다."""
    meter = rows(MicMeter(), [(float(t), -30.0, True) for t in range(1, 11)])

    line = meter.summary(0.0, 10.0, [10.4])

    assert "문장 0개" in line
    assert "가장 긴 구간 10.0초" in line


def test_a_short_opening_says_there_is_no_level_yet():
    assert MicMeter().summary(0.0, 0.5, []) == "1초가 안 차서 크기 값이 없다"


def test_the_block_size_matches_the_mic():
    assert len(square(1)) == BLOCK_BYTES
