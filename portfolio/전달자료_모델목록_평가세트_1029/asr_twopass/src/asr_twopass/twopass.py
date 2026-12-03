"""ASR 래퍼: Silero VAD로 구간을 나누고 SenseVoice로 인식한다.

Silero VAD가 말소리 구간 끝을 감지할 때마다 그 구간을 SenseVoice로 인식
→ 걸러내기를 통과하면 (한국어는 Kiwi 띄어쓰기 정리 후) on_utterance(Utterance) 호출 (계약의 "발화 하나 완성")

1차 스트리밍 Zipformer(말하는 동안 실시간 자막, on_partial)는 기본으로 끈다 (2026-10-22).
한국어 모델은 우리 녹음에서 빈 결과만 냈고, 영어 모델은 부정확해 최종 결과에 쓰이지 않았다.
실시간 자막이 필요해지면 streaming_model_dirs에 언어별 모델을 넣어 다시 켤 수 있다.

feed()는 큐에 넣기만 하고 바로 돌아온다 (계약: 블록하지 않음). 인식은 작업 스레드 하나가 한다.
콜백은 그 작업 스레드에서 불린다.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from .contract import Lang, NotReady, Utterance, WrapperError
from .filters import FilterConfig, crest_factor, reject_reason
from .spacing import KoSpacer

logger = logging.getLogger("asr_twopass")

SAMPLE_RATE = 16000
DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
_STOP = object()
SUPPORTED_LANGS = ("ko", "en")  # 계약의 Lang. SenseVoice 하나로 둘 다 처리한다

# 1차 실시간 자막용 스트리밍 Zipformer (기본으로 쓰지 않음). 다시 켤 때 streaming_model_dirs에 넣는다.
STREAMING_MODELS = {
    "ko": "sherpa-onnx-streaming-zipformer-korean-2024-06-16",  # 우리 녹음에서 빈 결과 → 쓰지 않음
    "en": "sherpa-onnx-streaming-zipformer-en-2023-06-26",
}


@dataclass
class TwoPassConfig:
    models_dir: Path = DEFAULT_MODELS_DIR
    # 1차 스트리밍 모델 (언어별). 비어 있으면 1차 없이 VAD + SenseVoice만 돈다 (기본).
    # 예: {"en": STREAMING_MODELS["en"]} → 영어만 실시간 자막(on_partial)
    streaming_model_dirs: dict[str, str] = field(default_factory=dict)
    sensevoice_model_dir: str = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
    vad_model: str = "silero_vad.onnx"
    num_threads: int = 2               # Gemma 번역과 CPU를 나눠 쓰므로 4코어 중 2개
    # ① VAD 게이트. 0.5에서는 작은 소리(문장 끝 등)를 놓쳐 단어가 사라졌다 (2026-10-22 평가) → 0.35
    vad_threshold: float = 0.35
    # 이만큼 조용하면 발화를 끊는다. 0.25초에서는 단어 사이 쉼에서 문장이 쪼개졌다 → 0.5초
    vad_min_silence_s: float = 0.5
    vad_min_speech_s: float = 0.25
    vad_max_speech_s: float = 8.0      # 긴 발화도 이 길이마다 끊어 바로 인식
    segment_pad_s: float = 0.2         # 2차 인식에 넣을 때 구간 앞뒤로 붙이는 여유 (첫소리·끝소리 잘림 방지)
    # 입력 음량 자동 조절 (AGC). 값(예: 0.5)을 주면 최근 최대 음량을 이 크기에 맞춘다. None이면 끔
    agc_target_peak: float | None = None
    agc_max_gain: float = 8.0
    # 한국어 결과의 띄어쓰기를 다시 정리한다 (SenseVoice는 "작업 이 끝나 는"처럼 토큰 단위로 띄움)
    ko_spacing: bool = True
    # Kiwi 언어 모델 (None이면 Kiwi 기본값). kiwipiepy_model 0.24에는 "knlm"·"sbg" 파일이 없어 쓸 수 없다
    ko_spacing_model: str | None = None
    # 오타·복합어 사전을 올리지 않는다. 띄어쓰기 결과는 같고 메모리 +505MB → +308MB (2026-10-22 PC 측정)
    ko_spacing_light: bool = True
    filters: FilterConfig = field(default_factory=FilterConfig)


def config_with_overrides(base: TwoPassConfig, items: list[str] | None) -> TwoPassConfig:
    """"키=값" 목록으로 설정을 덮어쓴다 (실험용). 예: ["vad_threshold=0.3", "agc_target_peak=none"]"""
    import dataclasses

    names = {f.name for f in dataclasses.fields(TwoPassConfig)}
    changes = {}
    for item in items or []:
        key, _, raw = item.partition("=")
        if key not in names:
            raise ValueError(f"알 수 없는 설정: {key} (가능: {', '.join(sorted(names))})")
        if raw.lower() in ("none", "null", ""):
            changes[key] = None
        else:
            try:
                changes[key] = int(raw)
            except ValueError:
                try:
                    changes[key] = float(raw)
                except ValueError:
                    changes[key] = raw
    return dataclasses.replace(base, **changes)


def _find_onnx(model_dir: Path, prefix: str, prefer_int8: bool = True) -> str:
    """int8(양자화) 모델과 일반(fp32) 모델 중 하나를 고른다. 없으면 나머지 쪽을 쓴다."""
    int8 = sorted(model_dir.glob(f"{prefix}*.int8.onnx"))
    plain = sorted(p for p in model_dir.glob(f"{prefix}*.onnx") if ".int8." not in p.name)
    ordered = (int8 + plain) if prefer_int8 else (plain + int8)
    if ordered:
        return str(ordered[0])
    raise FileNotFoundError(f"{model_dir}에 {prefix}*.onnx 파일이 없습니다 (python models/download.py)")


class TwoPassTranscriber:
    """계약의 Transcriber 구현. 사용 순서: load(lang) → start(lang, on_utterance) → feed()… → stop()."""

    def __init__(self, config: TwoPassConfig | None = None,
                 on_partial: Callable[[str], None] | None = None):
        self.config = config or TwoPassConfig()
        self.on_partial = on_partial  # 계약 밖의 확장: 실시간 자막을 화면에 띄우고 싶을 때
        self.is_ready = False
        self._models: dict[str, tuple] = {}
        self._queue: queue.Queue | None = None
        self._thread: threading.Thread | None = None
        self._error: BaseException | None = None
        self._lang: Lang | None = None
        self._on_utterance: Callable[[Utterance], None] | None = None
        self._history = np.zeros(0, dtype=np.float32)
        self._hist_start = 0
        self._spacer = KoSpacer(self.config.ko_spacing_model, self.config.ko_spacing_light)

    # ------------------------------------------------------------------ 로딩

    def load(self, lang: Lang = "ko") -> None:
        """모델을 메모리에 올린다 (블록). 부팅 때 백그라운드 스레드에서 부르면 된다."""
        if lang in self._models:
            self.is_ready = True
            return
        if lang not in SUPPORTED_LANGS:
            raise WrapperError(f"지원하지 않는 언어입니다: {lang} (가능: {', '.join(SUPPORTED_LANGS)})")
        try:
            import sherpa_onnx

            root = Path(self.config.models_dir)
            online = None  # 1차 실시간 자막 (설정했을 때만)
            if lang in self.config.streaming_model_dirs:
                d1 = root / self.config.streaming_model_dirs[lang]
                online = sherpa_onnx.OnlineRecognizer.from_transducer(
                    tokens=str(d1 / "tokens.txt"),
                    encoder=_find_onnx(d1, "encoder"),
                    # transducer의 decoder는 int8이면 결과가 비는 경우가 있어 일반 모델을 쓴다 (크기가 작다)
                    decoder=_find_onnx(d1, "decoder", prefer_int8=False),
                    joiner=_find_onnx(d1, "joiner"),
                    num_threads=self.config.num_threads,
                    sample_rate=SAMPLE_RATE,
                    feature_dim=80,
                    decoding_method="greedy_search",
                )
            d2 = root / self.config.sensevoice_model_dir
            offline = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                model=_find_onnx(d2, "model"),
                tokens=str(d2 / "tokens.txt"),
                num_threads=self.config.num_threads,
                language=lang,
                use_itn=True,
            )
            vad = sherpa_onnx.VadModelConfig()
            vad_path = root / self.config.vad_model
            if not vad_path.is_file():
                raise FileNotFoundError(f"VAD 모델이 없습니다: {vad_path} (python models/download.py)")
            vad.silero_vad.model = str(vad_path)
            vad.silero_vad.threshold = self.config.vad_threshold
            vad.silero_vad.min_silence_duration = self.config.vad_min_silence_s
            vad.silero_vad.min_speech_duration = self.config.vad_min_speech_s
            if hasattr(vad.silero_vad, "max_speech_duration"):  # 구버전 sherpa-onnx에는 없음
                vad.silero_vad.max_speech_duration = self.config.vad_max_speech_s
            vad.sample_rate = SAMPLE_RATE
        except Exception as e:
            raise WrapperError(f"ASR 모델을 불러오지 못했습니다: {e}") from e
        if lang == "ko" and self.config.ko_spacing:
            self._spacer.load()  # 첫 발화에서 로딩 시간이 생기지 않게 미리 올린다
        self._models[lang] = (online, offline, vad)
        self.is_ready = True

    # ------------------------------------------------------------------ 계약

    def start(self, lang: Lang, on_utterance: Callable[[Utterance], None]) -> None:
        if lang not in self._models:
            raise NotReady(f"{lang} 모델이 아직 로딩되지 않았습니다 (load('{lang}') 먼저)")
        if self._thread is not None:
            raise WrapperError("이미 시작된 상태입니다 (stop() 먼저)")
        self._lang, self._on_utterance = lang, on_utterance
        self._queue = queue.Queue()
        self._error = None
        self._thread = threading.Thread(target=self._run, args=self._models[lang],
                                        name="asr-twopass", daemon=True)
        self._thread.start()

    def feed(self, pcm: bytes) -> None:
        if not self.is_ready:
            raise NotReady("모델이 아직 준비되지 않았습니다")
        if self._thread is None:
            raise WrapperError("start() 전에 feed()를 불렀습니다")
        if self._error is not None:
            raise WrapperError(f"인식 작업이 실패했습니다: {self._error}") from self._error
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
            raise WrapperError(f"인식 작업이 실패했습니다: {err}") from err

    # ------------------------------------------------------------------ 작업 스레드

    def _run(self, online, offline, vad_config) -> None:
        import sherpa_onnx

        stream = online.create_stream() if online else None
        vad = sherpa_onnx.VoiceActivityDetector(vad_config, buffer_size_in_seconds=60)
        window = vad_config.silero_vad.window_size
        buf = np.zeros(0, dtype=np.float32)
        last_partial = ""
        # 구간 앞뒤 여유를 붙이려고 최근 오디오를 보관한다 (VAD에 넣은 순서와 같다)
        self._history = np.zeros(0, dtype=np.float32)
        self._hist_start = 0  # _history[0]의 절대 위치(샘플)
        peak_track = 0.0
        cfg = self.config
        try:
            while True:
                item = self._queue.get()
                if item is _STOP:
                    if len(buf):
                        vad.accept_waveform(buf)
                    vad.flush()
                    self._second_pass(vad, offline)
                    return
                samples = np.frombuffer(item, dtype="<i2").astype(np.float32) / 32768.0
                if cfg.agc_target_peak:
                    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
                    peak_track = max(peak, peak_track * 0.999)  # 30ms 블록 기준 반감기 약 20초
                    gain = min(cfg.agc_max_gain, cfg.agc_target_peak / peak_track) if peak_track > 1e-4 else 1.0
                    samples = np.clip(samples * gain, -1.0, 1.0).astype(np.float32)
                self._remember(samples)

                # 1차: 실시간 자막 (설정했을 때만)
                if stream is not None:
                    stream.accept_waveform(SAMPLE_RATE, samples)
                    while online.is_ready(stream):
                        online.decode_stream(stream)
                    partial = online.get_result(stream).strip()
                    if partial and partial != last_partial:
                        last_partial = partial
                        self._call(self.on_partial, partial)

                # VAD 창 단위로 넣고, 끝난 구간을 SenseVoice로 인식
                buf = np.concatenate([buf, samples])
                while len(buf) >= window:
                    vad.accept_waveform(buf[:window])
                    buf = buf[window:]
                if self._second_pass(vad, offline) and stream is not None:
                    stream = online.create_stream()  # 다음 발화의 실시간 자막을 새로 시작
                    last_partial = ""
        except Exception as e:  # 콜백 밖의 실패만 여기로 온다
            logger.exception("asr_worker_failed")
            self._error = e

    def _remember(self, samples: np.ndarray) -> None:
        self._history = np.concatenate([self._history, samples])
        if len(self._history) > 60 * SAMPLE_RATE:  # 최근 30초만 남긴다
            drop = len(self._history) - 30 * SAMPLE_RATE
            self._history = self._history[drop:]
            self._hist_start += drop

    def _padded(self, front) -> np.ndarray:
        """VAD 구간에 앞뒤 여유(segment_pad_s)를 붙인다. 위치 정보가 없으면 구간 그대로."""
        seg = np.asarray(front.samples, dtype=np.float32)
        start = getattr(front, "start", None)
        pad = int(self.config.segment_pad_s * SAMPLE_RATE)
        if start is None or pad <= 0:
            return seg
        a = max(int(start) - pad, self._hist_start)
        b = int(start) + len(seg) + pad
        padded = self._history[a - self._hist_start: b - self._hist_start]
        return padded if len(padded) >= len(seg) else seg

    def _second_pass(self, vad, offline) -> bool:
        """완성된 구간을 모두 인식해 내보낸다. 구간이 하나라도 있었으면 True."""
        had_segment = False
        while not vad.empty():
            speech = np.asarray(vad.front.samples, dtype=np.float32)  # 여유를 붙이기 전, VAD가 판단한 말소리
            speech_s = len(speech) / SAMPLE_RATE
            seg = self._padded(vad.front)
            vad.pop()
            had_segment = True
            t0 = time.perf_counter()
            s = offline.create_stream()
            s.accept_waveform(SAMPLE_RATE, seg)
            offline.decode_stream(s)
            text = s.result.text.strip()
            # SenseVoice는 소리 종류(event)·감정·언어도 판별한다. 환각 걸러내기에 쓸 수 있는지 확인용으로 기록
            meta = {f"sv_{k}": getattr(s.result, k, None) for k in ("event", "emotion", "lang")}
            elapsed = time.perf_counter() - t0
            reason = reject_reason(text, seg, self.config.filters, self._lang, speech=speech)
            raw_text = text
            if reason is None and self._lang == "ko" and self.config.ko_spacing:
                text = self._spacer(text)
            logger.info("asr_segment", extra={"fields": {
                "lang": self._lang, "text": text, "raw_text": raw_text,
                "duration_s": round(len(seg) / SAMPLE_RATE, 3),
                "speech_s": round(speech_s, 3), "crest": round(crest_factor(speech), 1),
                "second_pass_s": round(elapsed, 3), "rejected": reason, **meta}})
            if reason is None:
                self._call(self._on_utterance, Utterance(text, self._lang))
        return had_segment

    @staticmethod
    def _call(callback, arg) -> None:
        if callback is None:
            return
        try:
            callback(arg)
        except Exception:  # 콜백 오류로 인식 스레드가 죽지 않게 한다
            logger.exception("asr_callback_failed")
