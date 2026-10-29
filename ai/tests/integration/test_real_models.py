"""실제 모델로 세 래퍼를 끝까지 돌린다. 모델이 있는 PC(프로필 pc)나 Pi(프로필 pi)에서:

    INTERP_PROFILE=pc pytest -m integration -s

녹음 파일은 stt_eval/data/ko/spkA/ko01.wav 를 쓴다 (ai_dev 안에 있을 때). 없으면 합성 소리로 대신한다.
"""
import os
from pathlib import Path

import numpy as np
import pytest

from interp import create_all, create_translator, load_config
from interp.common.audio import float_to_pcm16, read_pcm16

pytestmark = pytest.mark.integration
AI_DEV = Path(__file__).resolve().parents[3]
KO01 = AI_DEV / "stt_eval" / "data" / "ko" / "spkA" / "ko01.wav"


@pytest.fixture(scope="module")
def wrappers():
    config = load_config(*(os.environ.get("INTERP_PROFILE") or "pc").split(","))
    asr, mt, tts = create_all(config)
    for w in (asr, mt, tts):
        w.load()
    return asr, mt, tts


def test_asr_transcribes_recording(wrappers):
    asr, _, _ = wrappers
    if not KO01.is_file():
        pytest.skip(f"녹음이 없습니다: {KO01}")
    text = asr.transcribe(read_pcm16(KO01), "ko")
    print("\nASR:", text)

    assert "멈춰" in text


def test_asr_rejects_silence_and_click(wrappers):
    asr, _, _ = wrappers
    silence = b"\x00\x00" * 16_000 * 2
    click = np.zeros(16_000 * 2, dtype=np.float32)
    click[16_000] = 0.9

    assert asr.transcribe(silence, "ko") == ""
    assert asr.transcribe(float_to_pcm16(click), "en") == ""


def test_mt_streams_counts_and_cancels(wrappers):
    _, mt, _ = wrappers
    pieces = list(mt.translate("안전모를 꼭 착용하세요.", "ko", "en"))
    text = "".join(pieces).strip()
    print("\nMT:", text, "| pieces", len(pieces), "| tokens", mt.count_tokens("안전모를 꼭 착용하세요.", "ko", "en"))

    assert len(pieces) > 1 and ("helmet" in text.lower() or "hard hat" in text.lower())
    assert 0 < mt.count_tokens("안전모를 꼭 착용하세요.", "ko", "en") <= mt.max_input_tokens

    gen = mt.translate("오늘 작업은 오전 아홉 시에 시작해서 오후 다섯 시에 끝납니다. " * 3, "ko", "en")
    next(gen)
    mt.cancel()
    rest = list(gen)
    assert len(rest) < 20                                      # 바로 멎는다
    assert mt.translate_text("잠깐 멈춰 주세요.", "ko", "en")     # 이어서 다시 쓸 수 있다


def test_tts_streams_int16_clauses(wrappers):
    _, _, tts = wrappers
    chunks = list(tts.synthesize("Please stop for a moment, the crane is moving.", "en"))
    seconds = sum(len(c) // 2 for c in chunks) / tts.samplerate
    print("\nTTS:", tts.samplerate, "Hz |", len(chunks), "chunks |", round(seconds, 2), "s")

    assert tts.samplerate == 44_100 and len(chunks) == 2 and 1.0 < seconds < 6.0
    ko = tts.synthesize_all("잠깐 멈춰 주세요.", "ko")
    assert len(ko) // 2 / tts.samplerate > 0.5


@pytest.mark.integration
def test_quickmt_engine_streams_and_respects_glossary():
    """미세조정 quickmt: 모델 폴더가 있을 때만. 조각 스트리밍·토큰 수·중단·용어 치환."""
    from interp import Glossary, load_config
    from interp.common.config import AI_ROOT

    if not (AI_ROOT / "models/quickmt-e111-v1/ko-en/model.bin").is_file():
        pytest.skip("models/quickmt-e111-v1 없음")
    config = load_config("mock").with_overrides({"mt": {"engine": "quickmt"}})
    mt = create_translator(config)
    mt.load()
    pieces = list(mt.translate("안전모를 꼭 착용하세요.", "ko", "en"))
    text = "".join(pieces).strip()
    print("\nquickmt:", text, "| pieces", len(pieces))
    assert len(pieces) > 1 and text and 0 < mt.count_tokens("안전모를 꼭 착용하세요.", "ko", "en") <= mt.max_input_tokens
    assert "hard hat" in mt.translate_text("안전모를 꼭 착용하세요.", "ko", "en", Glossary.load(AI_ROOT / "glossary/glossary.yaml")).lower()
    assert mt.translate_text("Put on your gloves.", "en", "ko")
    gen = mt.translate("오늘 작업은 오전 아홉 시에 시작해서 오후 다섯 시에 끝납니다. " * 3, "ko", "en")
    next(gen)
    mt.cancel()
    assert len(list(gen)) < 50
    assert mt.translate_text("잠깐 멈춰 주세요.", "ko", "en")
