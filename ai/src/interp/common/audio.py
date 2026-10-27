"""소리 형식 도우미.

래퍼 안팎의 소리는 계약 2·4절의 모양이다: int16 리틀엔디언 바이트, 모노.
  ASR 입력  16kHz (SAMPLE_RATE)
  TTS 출력  래퍼의 samplerate (Supertonic 3 은 44100)
엔진 안에서는 float32(-1~1)로 계산하므로 두 모양을 오가는 함수를 여기 둔다.
"""
from __future__ import annotations

import io
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from .errors import InvalidInputError
from .types import BLOCK_BYTES, SAMPLE_RATE


def pcm16_to_float(pcm: bytes) -> np.ndarray:
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0


def float_to_pcm16(samples: np.ndarray) -> bytes:
    return (np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0) * 32767).astype("<i2").tobytes()


def resample(samples: np.ndarray, sr_from: int, sr_to: int) -> np.ndarray:
    """선형 보간 리샘플. 평가·도구용이다 (단말에서는 마이크가 16kHz 로 바로 연다)."""
    samples = np.asarray(samples, dtype=np.float32)
    if sr_from == sr_to or len(samples) == 0:
        return samples
    if sr_from > sr_to:
        k = round(sr_from / sr_to)
        if k > 1:  # 내려 잡기 전에 이동 평균으로 높은 소리를 눌러 둔다
            samples = np.convolve(samples, np.ones(k) / k, mode="same")
    n = round(len(samples) * sr_to / sr_from)
    return np.interp(np.linspace(0, len(samples) - 1, n), np.arange(len(samples)), samples).astype(np.float32)


def read_pcm16(path: str | Path | bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    """wav 파일(경로나 바이트)을 16kHz·모노·int16 바이트로 읽는다."""
    import soundfile as sf

    try:
        src = io.BytesIO(path) if isinstance(path, (bytes, bytearray)) else str(path)
        audio, sr = sf.read(src, dtype="float32", always_2d=True)
    except Exception as e:
        raise InvalidInputError(f"소리 파일을 읽을 수 없습니다: {e}") from e
    return float_to_pcm16(resample(audio.mean(axis=1), sr, sample_rate))


def write_wav(path: str | Path, pcm: bytes, sample_rate: int) -> None:
    import soundfile as sf

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.frombuffer(pcm, dtype="<i2"), sample_rate, subtype="PCM_16")


def iter_blocks(pcm: bytes, block_bytes: int = BLOCK_BYTES) -> Iterator[bytes]:
    """백엔드 마이크처럼 20ms 블록으로 자른다 (도구·테스트용)."""
    for i in range(0, len(pcm), block_bytes):
        yield pcm[i:i + block_bytes]


def lead_silence_samples(samples: np.ndarray, threshold_db: float = -40.0) -> int:
    """앞쪽 무음 길이 (샘플 수). 이 값보다 큰 첫 샘플을 '첫 소리'로 본다."""
    loud = np.flatnonzero(np.abs(samples) > 10 ** (threshold_db / 20))
    return int(loud[0]) if len(loud) else len(samples)
