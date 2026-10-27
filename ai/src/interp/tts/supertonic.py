"""TTS 엔진: Supertonic 3 int8 (sherpa-onnx). 한국어·영어를 모델 하나로 합성한다. 표본율 44100.

계약 v2 4절
  조각           Supertonic 은 소리를 끝에 한 번에 주므로(㉯), 래퍼가 글을 구로 나눠 구마다 합성해 조각으로 낸다
  중단           cancel() 을 부르면 지금 구가 끝난 뒤 다음 구부터 합성하지 않는다 (구 하나는 1~2초)
  앞 무음        Supertonic 소리는 약 0.4~0.5초 무음으로 시작한다. 잘라 내면 첫 소리가 그만큼 빨라진다 (기본 켬)
  표본율         44100. 백엔드 사운드카드가 그대로 받는지 확인이 필요하다 (계약 v2 는 24000 으로 확인했었음)

Pi 5 실측 (2026-10-27): 구 하나 합성 1~2초, 메모리 +0.2GB, 스레드 4.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Iterator

import numpy as np

from ..common.audio import float_to_pcm16, lead_silence_samples
from ..common.config import Config
from ..common.errors import EngineError, InvalidInputError, ModelLoadError, NotReady
from ..common.logging import log_event
from ..common.types import Lang, check_lang
from .base import Synthesizer
from .clauses import split_clauses

logger = logging.getLogger("interp.tts")
KEEP_LEAD_S = 0.03  # 무음을 자를 때 남겨 두는 여유 (소리 시작이 툭 끊기지 않게)

MODEL_FILES = {
    "duration_predictor": "duration_predictor.int8.onnx",
    "text_encoder": "text_encoder.int8.onnx",
    "vector_estimator": "vector_estimator.int8.onnx",
    "vocoder": "vocoder.int8.onnx",
    "tts_json": "tts.json",
    "unicode_indexer": "unicode_indexer.bin",
    "voice_style": "voice.bin",
}


class SupertonicSynthesizer(Synthesizer):
    name = "supertonic"

    def __init__(self, config: Config):
        super().__init__(config)
        c = config.section(self.name)
        self.model_dir = config.path(f"{self.name}.model_dir")
        self.threads = int(config.get("threads", 4))
        self.steps = int(c.get("steps", 8))
        self.voice = int(c.get("voice", 0))
        self.speed = float(c.get("speed", 1.0))
        self.trim_lead = bool(c.get("trim_lead_silence", True))
        self.max_clause_chars = int(c.get("max_clause_chars", 60))
        self.warmup = bool(c.get("warmup", True))
        self._lib = None
        self._tts = None
        self._cancelled = False
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ 로딩

    def load(self) -> None:
        if self.is_ready:
            return
        d = self.model_dir
        if d is None or not d.is_dir():
            raise ModelLoadError(f"Supertonic 모델 폴더가 없습니다: {d} (python models/download.py)")
        missing = [f for f in MODEL_FILES.values() if not (d / f).is_file()]
        if missing:
            raise ModelLoadError(f"Supertonic 모델 파일이 없습니다: {d} / {', '.join(missing)}")
        t0 = time.perf_counter()
        try:
            import sherpa_onnx

            cfg = sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(
                    supertonic=sherpa_onnx.OfflineTtsSupertonicModelConfig(
                        **{k: str(d / f) for k, f in MODEL_FILES.items()}),
                    num_threads=self.threads,
                    provider="cpu",
                ),
            )
            self._lib = sherpa_onnx
            self._tts = sherpa_onnx.OfflineTts(cfg)
            self.samplerate = int(self._tts.sample_rate)
        except Exception as e:
            raise ModelLoadError(f"Supertonic 모델을 불러오지 못했습니다: {e}") from e
        self.is_ready = True
        if self.warmup:
            self.synthesize_all("Hello.", "en")
        log_event(logger, "tts_loaded", engine=self.name, samplerate=self.samplerate, threads=self.threads,
                  elapsed_s=round(time.perf_counter() - t0, 2))

    # ------------------------------------------------------------------ 계약

    def synthesize(self, text: str, lang: Lang) -> Iterator[bytes]:
        if not self.is_ready:
            raise NotReady("TTS 모델이 아직 준비되지 않았습니다 (load() 먼저)")
        check_lang(lang)
        clauses = split_clauses(text, self.max_clause_chars)
        if not clauses:
            raise InvalidInputError("빈 글자는 소리로 만들 수 없습니다")
        with self._lock:
            self._cancelled = False
            t_start = time.perf_counter()
            for i, clause in enumerate(clauses):
                if self._cancelled:
                    log_event(logger, "tts_cancelled", lang=lang, done=i, total=len(clauses))
                    return
                t0 = time.perf_counter()
                samples = self._generate(clause, lang)
                trimmed = 0.0
                if self.trim_lead and len(samples):
                    start = max(0, lead_silence_samples(samples) - int(KEEP_LEAD_S * self.samplerate))
                    samples, trimmed = samples[start:], start / self.samplerate
                log_event(logger, "tts_clause", lang=lang, index=i, total=len(clauses), text=clause,
                          synth_s=round(time.perf_counter() - t0, 3), since_start_s=round(time.perf_counter() - t_start, 3),
                          audio_s=round(len(samples) / self.samplerate, 3), trimmed_lead_s=round(trimmed, 3))
                yield float_to_pcm16(samples)

    def _generate(self, clause: str, lang: Lang) -> np.ndarray:
        gen = self._lib.GenerationConfig()
        gen.sid, gen.num_steps, gen.speed = self.voice, self.steps, self.speed
        gen.extra["lang"] = lang
        try:
            # 콜백이 0 을 돌려주면 생성을 멈춘다. Supertonic 은 끝에 한 번만 부르지만, 그래도 넣어 둔다
            audio = self._tts.generate(clause, gen, callback=lambda _s, _p: 0 if self._cancelled else 1)
        except Exception as e:
            raise EngineError(f"음성 합성 실패: {e}") from e
        return np.asarray(audio.samples, dtype=np.float32)

    def cancel(self) -> None:
        """지금 구가 끝나면 멈춘다. 다음 synthesize() 는 그대로 쓸 수 있다."""
        self._cancelled = True
