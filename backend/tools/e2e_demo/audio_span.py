# audio_span.py: int16 모노 소리에서 말소리가 있는 10ms 창을 찾는다. 표준 라이브러리만 쓴다 (CI 에 numpy 가 없다)
#
# 기준: 10ms 창의 RMS 가 가장 큰 창보다 30dB 넘게 작지 않으면 말소리다. 10/29 Pi 데모에서 TTS 소리를 잴 때 쓴 기준과 같다.
#   말하는 쪽  WAV 에서 말이 끝나는 창을 찾는다. 그 창이 든 20ms 블록을 STT 에 넣은 순간이 speech_end 다
#   듣는 쪽    TTS 소리 중 말소리 길이를 잰다. Supertonic 은 구마다 뒤 무음 0.5~0.65초를 남긴다(AI 래퍼가 앞만 자름)

import math
import sys
from array import array

FRAME_MS = 10
DROP_DB = 30.0


def frame_db(pcm, samplerate):
    """10ms 창마다 RMS(dBFS). 끝에 남는 10ms 미만은 버린다."""
    samples = array("h")
    samples.frombytes(pcm[: len(pcm) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    hop = samplerate * FRAME_MS // 1000
    out = []
    for start in range(0, len(samples) - hop + 1, hop):
        frame = samples[start:start + hop]
        rms = math.sqrt(math.sumprod(frame, frame) / hop) / 32768
        out.append(20 * math.log10(rms + 1e-9))
    return out


def voiced_frames(pcm, samplerate, drop_db=DROP_DB):
    """말소리 창 번호 목록. 소리가 없으면 []."""
    db = frame_db(pcm, samplerate)
    if not db or max(db) < -120:  # 전부 0 이다
        return []
    floor = max(db) - drop_db
    return [i for i, v in enumerate(db) if v > floor]


def voice_blocks(pcm, samplerate, block_ms):
    """(첫 말소리가 든 블록 번호, 마지막 말소리가 든 블록 번호). 말소리가 없으면 None. block_ms 는 FRAME_MS 의 배수."""
    frames = voiced_frames(pcm, samplerate)
    if not frames:
        return None
    per_block = block_ms // FRAME_MS
    return frames[0] // per_block, frames[-1] // per_block


def summary(pcm, samplerate):
    """{"audio_s", "voiced_s", "lead_s", "tail_s"}. lead·tail 은 첫 말소리 앞, 마지막 말소리 뒤 길이."""
    audio_s = len(pcm) / 2 / samplerate
    frames = voiced_frames(pcm, samplerate)
    if not frames:
        return {"audio_s": round(audio_s, 3), "voiced_s": 0.0, "lead_s": None, "tail_s": None}
    step = FRAME_MS / 1000
    return {
        "audio_s": round(audio_s, 3),
        "voiced_s": round(len(frames) * step, 3),
        "lead_s": round(frames[0] * step, 3),
        "tail_s": round(audio_s - (frames[-1] + 1) * step, 3),
    }
