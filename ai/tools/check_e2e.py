#!/usr/bin/env python3
"""세 래퍼를 백엔드가 부르는 순서 그대로 이어 돌려 본다 (참고 구현 + 동작·시간 확인).

    INTERP_PROFILE=pc python tools/check_e2e.py --wav ../stt_eval/data/ko/spkA/ko01.wav --lang ko
    INTERP_PROFILE=pi python tools/check_e2e.py --text "안전모를 꼭 착용하세요." --lang ko
    INTERP_PROFILE=mock python tools/check_e2e.py --text "hello there, friend." --lang en   # 모델 없이

흐름 (계약 v2 0절)
  말하는 단말  wav 를 20ms 블록으로 ASR 래퍼에 넣는다 → 문장이 확정될 때마다 on_utterance
  듣는 단말    글자를 받아 (언어가 다르면) MT 래퍼로 조각을 받고, 구로 끊어 TTS 래퍼에 넘긴다 → int16 조각
             조각을 모아 logs/e2e/<이름>.wav 로 저장한다 (실제 단말에서는 백엔드가 이어폰으로 낸다)

시간은 실행한 기기 기준이다. 공식 수치는 Pi 5 에서 잰 값만 쓴다.
"""
from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

from interp import Glossary, create_all, load_config, other
from interp.common.audio import iter_blocks, read_pcm16, write_wav
from interp.common.config import AI_ROOT
from interp.common.logging import setup_logging
from interp.tts import split_clauses


def speak(asr, pcm: bytes, lang: str) -> list[str]:
    """말하는 단말: 블록을 넣고 확정 문장을 모은다."""
    texts: list[str] = []
    t0 = time.perf_counter()
    asr.start(lang, lambda u: (texts.append(u.text), print(f"  [ASR {time.perf_counter() - t0:5.2f}s] {u.text}")))
    for block in iter_blocks(pcm):
        asr.feed(block)
    t_end = time.perf_counter()
    asr.stop()
    print(f"  말 끝 → 마지막 확정: {time.perf_counter() - t_end:.2f}s")
    return texts


def listen(mt, tts, text: str, src: str, dst: str, glossary: Glossary) -> bytes:
    """듣는 단말: 번역 조각을 모아 구로 끊고, 구마다 소리를 만든다 (백엔드가 할 일의 참고 구현)."""
    t0 = time.perf_counter()
    audio = b""
    first_sound = None
    if src != dst:  # 같은 말이면 번역하지 않는다 (계약 3절: 백엔드가 가린다)
        print(f"  입력 토큰 {mt.count_tokens(text, src, dst, glossary)} / 한도 {mt.max_input_tokens}")
        buf, out = "", ""
        for piece in mt.translate(text, src, dst, glossary):
            if not out:
                print(f"  [MT  {time.perf_counter() - t0:5.2f}s] 첫 조각")
            out += piece
            buf += piece
            clauses = split_clauses(buf)
            while len(clauses) > 1:  # 마지막 구는 아직 자라는 중일 수 있으니 남긴다
                clause = clauses.pop(0)
                buf = buf[buf.index(clause) + len(clause):]
                for pcm in tts.synthesize(clause, dst):
                    first_sound = first_sound or time.perf_counter() - t0
                    audio += pcm
                print(f"  [TTS {time.perf_counter() - t0:5.2f}s] {clause}")
        print(f"  [MT  {time.perf_counter() - t0:5.2f}s] 번역 끝: {out.strip()}")
        text = buf
    for pcm in tts.synthesize(text, dst) if text.strip() else []:
        first_sound = first_sound or time.perf_counter() - t0
        audio += pcm
    print(f"  [TTS {time.perf_counter() - t0:5.2f}s] 소리 끝 · 첫 소리 준비 {first_sound or 0:.2f}s · "
          f"길이 {len(audio) / 2 / tts.samplerate:.2f}s")
    return audio


def main() -> None:
    ap = argparse.ArgumentParser(description="ASR → MT → TTS 이어 돌리기")
    ap.add_argument("--wav", help="말하는 단말 입력 (없으면 --text 를 바로 듣는 단말에 넣는다)")
    ap.add_argument("--text", help="wav 대신 글자로 시작")
    ap.add_argument("--lang", default="ko", choices=["ko", "en"], help="말한 언어")
    ap.add_argument("--out", default=str(AI_ROOT / "logs" / "e2e"))
    args = ap.parse_args()
    if not (args.wav or args.text):
        ap.error("--wav 나 --text 가 필요합니다")

    config = load_config()
    setup_logging(config.get("logging.level", "INFO"), config.path("logging.file"))
    logging.getLogger("interp").setLevel("WARNING")  # 화면에는 이 도구의 출력만
    asr, mt, tts = create_all(config)
    print(f"엔진: ASR {asr.name} · MT {mt.name} · TTS {tts.name}")
    t0 = time.perf_counter()
    for w in (asr, mt, tts):
        w.load()
    print(f"로딩 {time.perf_counter() - t0:.1f}s · TTS 표본율 {tts.samplerate}")
    glossary = Glossary.load(config.path("mt.glossary"))

    texts = speak(asr, read_pcm16(args.wav), args.lang) if args.wav else [args.text]
    out_dir = Path(args.out)
    for i, text in enumerate(texts):
        print(f"\n문장 {i + 1}: {text}")
        audio = listen(mt, tts, text, args.lang, other(args.lang), glossary)
        path = out_dir / f"{Path(args.wav).stem if args.wav else 'text'}_{i + 1}_{other(args.lang)}.wav"
        write_wav(path, audio, tts.samplerate)
        print(f"  저장: {path}")


if __name__ == "__main__":
    main()
