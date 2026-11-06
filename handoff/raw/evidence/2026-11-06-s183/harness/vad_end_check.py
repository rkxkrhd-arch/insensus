#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""S15P31E111-183: 진짜 Silero VAD 의 front.start + len(samples) 가 말 끝을 가리키나.

sensevoice.py 와 같은 설정·같은 창으로 WAV 를 넣고, 에너지로 찾은 말 끝(tools/e2e_demo/audio_span.py)과 견준다.
쓰기: vad_end_check.py <silero_vad.onnx> <백엔드 폴더> <결과 json> <wav …>
"""
import json
import statistics
import sys
import wave

import numpy as np
import sherpa_onnx

model, backend, out, *wavs = sys.argv[1:]
sys.path.insert(0, backend)
from tools.e2e_demo import audio_span  # noqa: E402

RATE = 16_000
cfg = sherpa_onnx.VadModelConfig()
cfg.silero_vad.model = model
cfg.silero_vad.threshold = 0.35
cfg.silero_vad.min_silence_duration = 0.5
cfg.silero_vad.min_speech_duration = 0.25
cfg.silero_vad.max_speech_duration = 15.0
cfg.sample_rate = RATE
window = cfg.silero_vad.window_size

rows = []
for path in wavs:
    with wave.open(path) as w:
        assert w.getframerate() == RATE and w.getnchannels() == 1
        pcm = w.readframes(w.getnframes())
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
    samples = np.concatenate([samples, np.zeros(RATE * 2, dtype=np.float32)])  # 뒤 무음 2초. 마이크가 계속 도는 모양
    vad = sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=60)
    ends, detected_at = [], []
    fed = 0
    for at in range(0, len(samples) - window + 1, window):
        vad.accept_waveform(samples[at:at + window])
        fed += window
        while not vad.empty():
            front = vad.front
            ends.append((int(front.start) + len(front.samples)) / RATE)
            detected_at.append(fed / RATE)
            vad.pop()
    frames = audio_span.voiced_frames(pcm, RATE)
    energy_end = (frames[-1] + 1) * audio_span.FRAME_MS / 1000
    if ends:
        rows.append({"wav": path.split("/")[-1], "segments": len(ends), "vad_end_s": round(ends[-1], 3), "energy_end_s": energy_end,
                     "diff_ms": round((ends[-1] - energy_end) * 1000), "detect_after_end_ms": round((detected_at[-1] - ends[-1]) * 1000)})
diffs = [r["diff_ms"] for r in rows]
delays = [r["detect_after_end_ms"] for r in rows]
result = {"n": len(rows), "wavs_given": len(wavs), "diff_ms": {"p50": statistics.median(diffs), "min": min(diffs), "max": max(diffs)},
          "detect_after_end_ms": {"p50": statistics.median(delays), "min": min(delays), "max": max(delays)}, "sherpa": sherpa_onnx.__version__, "rows": rows}
open(out, "w", encoding="utf-8").write(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
print({k: result[k] for k in ("n", "wavs_given", "diff_ms", "detect_after_end_ms")})
