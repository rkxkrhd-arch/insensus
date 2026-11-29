"""ASR 엔진: Silero VAD → SenseVoice (sherpa-onnx, int8) → 걸러내기 → 한국어 Kiwi 띄어쓰기 → 겹친 어미 줄이기.

Silero VAD 가 말소리 구간의 끝(0.5초 조용)을 잡을 때마다 그 구간(앞뒤 여유 0.2초)을 SenseVoice 로 인식하고,
걸러내기를 통과하면 on_utterance(Utterance) 를 부른다. 구간이 8초를 넘으면 거기서 끊어 바로 인식한다.

feed() 는 큐에 넣기만 하고 바로 돌아온다 (계약: 기다리지 않는다). 인식은 작업 스레드 하나가 한다.
성능(PC, 화자 1명·50문장): 한국어 CER 8.9%, 영어 WER 18.6%, 무음·잡음 환각 0건. Pi 5: 말 끝 → 확정 0.25~0.4초.
실시간 자막용 스트리밍 Zipformer 는 한국어 결과가 비어 2026-10-22 에 뺐다 (stt_eval 보고서).
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from pathlib import Path

import numpy as np

from ..common.config import AI_ROOT, Config
from ..common.errors import EngineError, ModelLoadError, NotReady, WrapperError
from ..common.logging import log_event
from ..common.types import LANGS, SAMPLE_RATE, Lang, Utterance, check_lang
from .base import OnUtterance, Transcriber
from .filters import FilterConfig, crest_factor, reject_reason
from .spacing import KoSpacer
from .user_words import load_user_words

logger = logging.getLogger("interp.asr")
_STOP = object()


def _find_onnx(model_dir: Path, prefix: str) -> str:
    """int8(양자화) 모델이 있으면 그것을, 없으면 일반 모델을 쓴다."""
    for pattern in (f"{prefix}*.int8.onnx", f"{prefix}*.onnx"):
        found = sorted(model_dir.glob(pattern))
        if found:
            return str(found[0])
    raise ModelLoadError(f"{model_dir} 에 {prefix}*.onnx 가 없습니다 (python models/download.py)")


class SenseVoiceTranscriber(Transcriber):
    name = "sensevoice"

    def __init__(self, config: Config):
        super().__init__(config)
        c = config.section(self.name)
        self.model_dir = config.path(f"{self.name}.model_dir")
        self.vad_model = config.path(f"{self.name}.vad_model")
        self.langs: tuple[str, ...] = tuple(config.get("langs") or LANGS)
        self.threads = int(config.get("threads", 2))
        self.vad_threshold = float(c.get("vad_threshold", 0.35))
        self.vad_min_silence_s = float(c.get("vad_min_silence_s", 0.5))
        self.vad_min_speech_s = float(c.get("vad_min_speech_s", 0.25))
        self.vad_max_speech_s = float(c.get("vad_max_speech_s", 8.0))
        self.segment_pad_s = float(c.get("segment_pad_s", 0.2))
        self.ko_spacing = bool(c.get("ko_spacing", True))
        # 어절 끝 겹친 종결 어미를 줄일 때 볼 어미들 (S15P31E111-232, spacing.collapse_doubled_endings). 비면 안 줄인다
        self.ko_dedupe_endings: tuple[str, ...] = tuple(c.get("ko_dedupe_endings") or ())
        self.filters = FilterConfig.from_config(config.section("filters"))
        user_word_files = [Path(p).expanduser() for p in c.get("ko_user_words") or []]
        self._spacer = KoSpacer(light=bool(c.get("ko_spacing_light", True)),
                                user_words=load_user_words(p if p.is_absolute() else AI_ROOT / p
                                                           for p in user_word_files))
        self._recognizers: dict[str, object] = {}
        self._vad_config = None
        self._queue: queue.Queue | None = None
        self._thread: threading.Thread | None = None
        self._error: BaseException | None = None
        self._lang: Lang | None = None
        self._on_utterance: OnUtterance | None = None
        self._history = np.zeros(0, dtype=np.float32)
        self._hist_start = 0

    # ------------------------------------------------------------------ 로딩

    def load(self) -> None:
        if self.is_ready:
            return
        for lang in self.langs:
            check_lang(lang)
        if self.model_dir is None or not self.model_dir.is_dir():
            raise ModelLoadError(f"SenseVoice 모델 폴더가 없습니다: {self.model_dir} (python models/download.py)")
        if self.vad_model is None or not self.vad_model.is_file():
            raise ModelLoadError(f"VAD 모델이 없습니다: {self.vad_model} (python models/download.py)")
        t0 = time.perf_counter()
        try:
            import sherpa_onnx

            for lang in self.langs:  # SenseVoice 하나가 두 언어를 다 하지만, 언어 힌트를 주면 더 정확하다
                self._recognizers[lang] = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                    model=_find_onnx(self.model_dir, "model"),
                    tokens=str(self.model_dir / "tokens.txt"),
                    num_threads=self.threads,
                    language=lang,
                    use_itn=True,
                )
            vad = sherpa_onnx.VadModelConfig()
            vad.silero_vad.model = str(self.vad_model)
            vad.silero_vad.threshold = self.vad_threshold
            vad.silero_vad.min_silence_duration = self.vad_min_silence_s
            vad.silero_vad.min_speech_duration = self.vad_min_speech_s
            if hasattr(vad.silero_vad, "max_speech_duration"):  # 구버전 sherpa-onnx 에는 없음
                vad.silero_vad.max_speech_duration = self.vad_max_speech_s
            vad.sample_rate = SAMPLE_RATE
            self._vad_config = vad
        except ModelLoadError:
            raise
        except Exception as e:
            raise ModelLoadError(f"ASR 모델을 불러오지 못했습니다: {e}") from e
        if "ko" in self.langs and self.ko_spacing:
            self._spacer.load()  # 첫 발화에서 로딩 시간이 생기지 않게 미리 올린다
        self.is_ready = True
        log_event(logger, "asr_loaded", engine=self.name, langs=list(self.langs), threads=self.threads,
                  elapsed_s=round(time.perf_counter() - t0, 2), ko_spacing=self._spacer.error is None,
                  ko_user_words=self._spacer.user_words_added)

    # ------------------------------------------------------------------ 계약

    def start(self, lang: Lang, on_utterance: OnUtterance) -> None:
        if not self.is_ready:
            raise NotReady("ASR 모델이 아직 준비되지 않았습니다 (load() 먼저)")
        check_lang(lang)
        if lang not in self._recognizers:
            raise WrapperError(f"{lang} 는 load() 때 올리지 않은 언어입니다 (asr.langs 설정: {self.langs})")
        if self._thread is not None:
            raise WrapperError("이미 시작된 상태입니다 (stop() 먼저)")
        self._lang, self._on_utterance = lang, on_utterance
        self.voice_at = None  # 지난 발언의 말소리 시각을 남기지 않는다
        self._queue = queue.Queue()
        self._error = None
        self._thread = threading.Thread(target=self._run, args=(self._recognizers[lang],),
                                        name="interp-asr", daemon=True)
        self._thread.start()

    def feed(self, pcm: bytes) -> None:
        if not self.is_ready:
            raise NotReady("ASR 모델이 아직 준비되지 않았습니다")
        if self._thread is None:
            raise WrapperError("start() 전에 feed() 를 불렀습니다")
        if self._error is not None:
            raise EngineError(f"인식 작업이 실패했습니다: {self._error}") from self._error
        self._queue.put(pcm)

    def stop(self) -> None:
        """남은 구간을 확정해 내보낸 뒤 끝낸다 (블록)."""
        if self._thread is None:
            return
        self._queue.put(_STOP)
        self._thread.join()
        self._thread = None
        if self._error is not None:
            err, self._error = self._error, None
            raise EngineError(f"인식 작업이 실패했습니다: {err}") from err

    # ------------------------------------------------------------------ 작업 스레드

    def _run(self, recognizer) -> None:
        import sherpa_onnx

        vad = sherpa_onnx.VoiceActivityDetector(self._vad_config, buffer_size_in_seconds=60)
        speech_detected = getattr(vad, "is_speech_detected", None)  # 없는 판이면 voice_at 을 안 채운다
        window = self._vad_config.silero_vad.window_size
        buf = np.zeros(0, dtype=np.float32)
        self._history = np.zeros(0, dtype=np.float32)  # 구간 앞뒤 여유를 붙이려고 최근 소리를 보관
        self._hist_start = 0
        try:
            while True:
                item = self._queue.get()
                if item is _STOP:
                    if len(buf):
                        vad.accept_waveform(buf)
                    vad.flush()
                    self._recognize_ready(vad, recognizer)
                    return
                samples = np.frombuffer(item, dtype="<i2").astype(np.float32) / 32768.0
                self._remember(samples)
                buf = np.concatenate([buf, samples])
                while len(buf) >= window:  # VAD 는 창 크기 단위로 받는다
                    vad.accept_waveform(buf[:window])
                    buf = buf[window:]
                if speech_detected is not None and speech_detected():  # 말소리 구간 안이다 (base.py voice_at)
                    self.voice_at = time.monotonic()
                self._recognize_ready(vad, recognizer)
        except Exception as e:  # noqa: BLE001 — 콜백 밖의 실패만 여기로 온다. 스레드를 죽이지 않고 feed·stop 에서 알린다
            self._error = e
            log_event(logger, "asr_worker_failed", logging.ERROR, error=str(e))

    def _remember(self, samples: np.ndarray) -> None:
        self._history = np.concatenate([self._history, samples])
        if len(self._history) > 60 * SAMPLE_RATE:  # 최근 30초만 남긴다
            drop = len(self._history) - 30 * SAMPLE_RATE
            self._history = self._history[drop:]
            self._hist_start += drop

    def _padded(self, front) -> np.ndarray:
        """VAD 구간에 앞뒤 여유(segment_pad_s)를 붙인다. 첫소리·끝소리 잘림을 줄인다."""
        seg = np.asarray(front.samples, dtype=np.float32)
        start = getattr(front, "start", None)
        pad = int(self.segment_pad_s * SAMPLE_RATE)
        if start is None or pad <= 0:
            return seg
        a = max(int(start) - pad, self._hist_start)
        b = int(start) + len(seg) + pad
        padded = self._history[a - self._hist_start: b - self._hist_start]
        return padded if len(padded) >= len(seg) else seg

    def _recognize_ready(self, vad, recognizer) -> None:
        """끝난 구간을 모두 인식해 걸러내고 내보낸다."""
        while not vad.empty():
            speech = np.asarray(vad.front.samples, dtype=np.float32)  # 여유를 붙이기 전, VAD 가 본 말소리
            start = getattr(vad.front, "start", None)  # 구버전 sherpa-onnx 에는 없다 (_padded 와 같다)
            end_s = None if start is None else (int(start) + len(speech)) / SAMPLE_RATE
            seg = self._padded(vad.front)
            vad.pop()
            t0 = time.perf_counter()
            s = recognizer.create_stream()
            s.accept_waveform(SAMPLE_RATE, seg)
            recognizer.decode_stream(s)
            raw = s.result.text.strip()
            reason = reject_reason(raw, seg, self.filters, self._lang, speech=speech)
            text = raw
            deduped = ""
            if reason is None and self._lang == "ko" and self.ko_spacing:
                # 띄어쓰기 → 겹친 어미 줄이기. 줄이기는 Kiwi 가 띄운 어절과 품사를 보므로 띄어쓰기를 끈 회차에는 안 건다
                text, deduped = self._spacer.dedupe(self._spacer(raw), self.ko_dedupe_endings)
            # ⚠️ 로그에는 **지운 글자만** 남긴다 (deduped_tail="요"). 줄이기 전 문장을 실으면 사람이 한 말이 단말 저널과
            #    EC2 로그로 나간다 - 백엔드가 가리는 칸은 text · raw_text 둘뿐이다 (backend/main.py HIDDEN, !144 리뷰)
            log_event(logger, "asr_segment", lang=self._lang, text=text, raw_text=raw, deduped_tail=deduped or None,
                      speech_s=round(len(speech) / SAMPLE_RATE, 3), crest=round(crest_factor(speech), 1),
                      decode_s=round(time.perf_counter() - t0, 3), rejected=reason,
                      detected_lang=getattr(s.result, "lang", None))
            if reason is None:
                try:
                    self._on_utterance(Utterance(text, self._lang, end_s))
                except Exception:  # 콜백 오류로 인식 스레드가 죽지 않게 한다
                    logger.exception("asr_callback_failed")
