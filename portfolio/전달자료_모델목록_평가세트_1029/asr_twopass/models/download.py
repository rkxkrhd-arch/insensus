#!/usr/bin/env python3
"""ASR에 필요한 모델을 이 폴더(models/)에 받는다. int8 모델만 받는다.

    python models/download.py                    # SenseVoice + Silero VAD (기본 구성)
    python models/download.py --streaming        # 실시간 자막용 스트리밍 Zipformer(한국어·영어)도 받기 (선택)
    python models/download.py ko --streaming     # 한국어 스트리밍 모델만 추가
    python models/download.py ko --streaming --fp32  # 한국어 스트리밍 모델의 일반(fp32) encoder·joiner도 (진단용)
"""
import os
import sys
import urllib.request
from pathlib import Path

# 교육장 네트워크에서 hf-xet 전송이 멈추는 문제 회피
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

from huggingface_hub import snapshot_download  # noqa: E402

MODELS_DIR = Path(__file__).resolve().parent
COMMON = ["tokens.txt", "README*", "LICENSE*", "test_wavs/*"]
# 이름: (저장소, 받을 모델 파일 패턴, 필요한 언어)
HF_MODELS = {
    # 스트리밍 모델: encoder·joiner는 int8, decoder는 일반(fp32) 모델도 받는다 (int8 decoder는 결과가 빌 수 있음)
    "sherpa-onnx-streaming-zipformer-korean-2024-06-16": (
        "k2-fsa/sherpa-onnx-streaming-zipformer-korean-2024-06-16",
        ["*.int8.onnx", "decoder-epoch-99-avg-1.onnx"], {"ko"}),
    # 영어 스트리밍 모델은 좌측 문맥 128/64 두 벌이 있다. 128 한 벌만 받는다.
    "sherpa-onnx-streaming-zipformer-en-2023-06-26": (
        "csukuangfj/sherpa-onnx-streaming-zipformer-en-2023-06-26",
        ["*chunk-16-left-128.int8.onnx", "decoder-epoch-99-avg-1-chunk-16-left-128.onnx"], {"en"}),
    "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17": (
        "csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17", ["*.int8.onnx"], {"ko", "en"}),
}
VAD_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx"


def main() -> None:
    fp32 = "--fp32" in sys.argv
    streaming = "--streaming" in sys.argv  # 스트리밍 Zipformer는 기본 구성에서 쓰지 않는다 (2026-10-22)
    langs = {a for a in sys.argv[1:] if not a.startswith("--")} or {"ko", "en"}
    for name, (repo, patterns, needed_by) in HF_MODELS.items():
        if not needed_by & langs:
            continue
        if "streaming" in name and not streaming:
            continue
        if fp32 and "korean" in name:
            patterns = [*patterns, "*.onnx"]
        print(f"[다운로드] {repo}")
        snapshot_download(repo_id=repo, local_dir=MODELS_DIR / name, allow_patterns=[*patterns, *COMMON])
    vad = MODELS_DIR / "silero_vad.onnx"
    if not vad.is_file():
        print(f"[다운로드] {VAD_URL}")
        tmp = vad.with_suffix(".onnx.part")
        urllib.request.urlretrieve(VAD_URL, tmp)
        tmp.replace(vad)
    print("완료")


if __name__ == "__main__":
    main()
