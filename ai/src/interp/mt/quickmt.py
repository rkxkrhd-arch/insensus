"""MT 엔진: quickmt (CTranslate2 int8). 우리 분야(현장·안전·관광 안내)로 미세조정한 185M 번역기.

왜 두 번째 엔진인가 (S15P31E111-129·131, 2026-10-29)
  Gemma 4 E2B 는 Pi 5 에서 문장당 2.8~3.2초라 번역 목표 1~2초를 못 맞춘다. quickmt 는 0.36~0.55초(p90 1.1초).
  품질(녹음 100문장 chrF): 한→영 64.8 (Gemma 69.8), 영→한 51.2 (Gemma 44.1). 현장 용어 오역이 남아 용어집으로 보강한다.

계약 v2 3절에서 요구하는 것
  조각 스트리밍   generate_tokens() 로 토큰이 나올 때마다 글자 조각을 낸다 (beam_size 1 일 때. 2 이상은 통째로 한 번에)
  토큰 수         count_tokens() 는 SentencePiece 토큰 수. 지시문이 없으니 원문(용어 치환 뒤)만 센다
  중단            cancel() 은 다른 스레드에서 불러도 되고, 다음 토큰에서 멈춘다
  용어집          프롬프트가 없는 모델이라 두 가지로 대신한다 (glossary_mode, 방향마다)
                    replace: 원문의 용어를 번역어로 바꿔 넣는다. 한→영만 쓴다 — 영어 원문에 한글을 넣으면
                             영어 쪽 사전에 없어 <unk> 가 돼 번역이 깨진다 (2026-10-29 실측: 영→한 chrF 51→44)
                    check:   번역 뒤 지시한 번역어가 빠졌는지 로그만 남긴다
                  한→영 replace 실측: 용어 누락 7→2건, 핵심어 재현 52→54/70, chrF 64.8→63.1

모델 폴더: <model_dir>/ko-en, <model_dir>/en-ko — 각각 CTranslate2 모델(model.bin·config.json·*_vocabulary.json)과
          src.spm.model·tgt.spm.model. 단말은 보통 한 방향(듣는 쪽 언어로)만 쓰므로 preload 로 올릴 방향을 고른다.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from ..common.config import Config
from ..common.errors import EngineError, InvalidInputError, ModelLoadError, NotReady
from ..common.logging import log_event
from ..common.types import Lang, check_lang
from .base import Translator
from .glossary import Glossary

logger = logging.getLogger("interp.mt")

DIRECTIONS = ("ko-en", "en-ko")
SPECIAL = {"<s>", "</s>", "<blank>", "<pad>"}


def substitute_terms(text: str, terms: list[tuple[str, str]], src: Lang) -> str:
    """원문에 나온 용어를 번역어로 바꿔 넣는다. 긴 용어부터 (부분 겹침 방지). 영어 원문은 대소문자 무시."""
    for term, target in sorted(terms, key=lambda p: len(p[0]), reverse=True):
        if src == "ko":
            text = text.replace(term, target)
        else:
            text = re.sub(re.escape(term), target, text, flags=re.IGNORECASE)
    return text


class StreamDetokenizer:
    """SentencePiece 조각을 하나씩 받아, 지금까지 풀어 쓴 글자에서 새로 늘어난 부분만 돌려준다."""

    def __init__(self, sp):
        self._sp = sp
        self._pieces: list[str] = []
        self.text = ""

    def push(self, piece: str) -> str:
        if piece in SPECIAL:
            return ""
        self._pieces.append(piece)
        decoded = self._sp.decode(self._pieces)
        delta = decoded.removeprefix(self.text)
        self.text = decoded
        return delta


class QuickMTTranslator(Translator):
    name = "quickmt"

    def __init__(self, config: Config, glossary: Glossary | None = None):
        super().__init__(config, glossary)
        c = config.section(self.name)
        self.model_dir = config.path(f"{self.name}.model_dir")
        self.threads = int(c.get("threads", 4))
        self.beam_size = int(c.get("beam_size", 1))
        self.max_input_tokens = int(c.get("max_input_tokens", 128))
        self.max_output_tokens = int(c.get("max_output_tokens", 256))
        self.preload = [str(d) for d in (c.get("preload") or list(DIRECTIONS))]
        self.glossary_mode = {"ko-en": "replace", "en-ko": "check"} | dict(c.get("glossary_mode") or {})
        self.warmup = bool(c.get("warmup", True))
        self._engines: dict[str, tuple] = {}   # 방향 → (ctranslate2.Translator, src spm, tgt spm)
        self._cancelled = False
        self._lock = threading.Lock()          # 단말은 한 번에 한 건만 번역한다

    # ------------------------------------------------------------------ 로딩

    def _dir_path(self, direction: str) -> Path:
        if self.model_dir is None:
            raise ModelLoadError("quickmt 모델 폴더가 설정되지 않았습니다 (mt.quickmt.model_dir)")
        return self.model_dir / direction

    def _load_direction(self, direction: str) -> tuple:
        if direction in self._engines:
            return self._engines[direction]
        if direction not in DIRECTIONS:
            raise InvalidInputError(f"지원하지 않는 번역 방향: {direction}")
        path = self._dir_path(direction)
        for name in ("model.bin", "src.spm.model", "tgt.spm.model"):
            if not (path / name).is_file():
                raise ModelLoadError(f"quickmt 모델 파일이 없습니다: {path / name} (models/models.yaml 의 quickmt-e111-v1 참고)")
        t0 = time.perf_counter()
        try:
            import ctranslate2
            import sentencepiece as spm

            engine = ctranslate2.Translator(str(path), device="cpu", compute_type="int8",
                                            inter_threads=1, intra_threads=self.threads)
            sp_src = spm.SentencePieceProcessor(model_file=str(path / "src.spm.model"))
            sp_tgt = spm.SentencePieceProcessor(model_file=str(path / "tgt.spm.model"))
        except Exception as e:
            raise ModelLoadError(f"quickmt 모델을 불러오지 못했습니다 ({direction}): {e}") from e
        self._engines[direction] = (engine, sp_src, sp_tgt)
        log_event(logger, "mt_loaded", engine=self.name, model=str(path), direction=direction,
                  elapsed_s=round(time.perf_counter() - t0, 2))
        return self._engines[direction]

    def load(self) -> None:
        if self.is_ready:
            return
        for direction in self.preload:
            self._load_direction(direction)
        self.is_ready = True
        if self.warmup:  # 첫 번역만 느린 부분(스레드 풀·캐시)을 부팅 때 미리 치른다
            for direction in self.preload:
                src, tgt = direction.split("-")
                self.translate_text("안녕하세요." if src == "ko" else "Hello.", src, tgt)

    def close(self) -> None:
        self._engines.clear()
        self.is_ready = False

    # ------------------------------------------------------------------ 준비·토큰

    def _prepare(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None):
        if not self.is_ready:
            raise NotReady("번역 모델이 아직 준비되지 않았습니다 (load() 먼저)")
        check_lang(src)
        check_lang(tgt)
        if not text.strip():
            raise InvalidInputError("빈 글자는 번역할 수 없습니다")
        direction = f"{src}-{tgt}"
        engine, sp_src, sp_tgt = self._load_direction(direction)
        terms = self.select_terms(text, src, tgt, glossary)
        mode = self.glossary_mode.get(direction, "check")
        source = substitute_terms(text, terms, src) if mode == "replace" and terms else text
        tokens = sp_src.encode(source.strip(), out_type=str)
        return direction, engine, sp_tgt, tokens, terms, mode

    def count_tokens(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> int:
        """실제로 모델에 들어가는 SentencePiece 토큰 수 (용어 치환 뒤)."""
        return len(self._prepare(text, src, tgt, glossary)[3])

    # ------------------------------------------------------------------ 번역

    def translate(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> Iterator[str]:
        _direction, engine, sp_tgt, tokens, terms, mode = self._prepare(text, src, tgt, glossary)
        with self._lock:
            self._cancelled = False
            t0 = time.perf_counter()
            first = None
            detok = StreamDetokenizer(sp_tgt)
            finished = False
            try:
                if self.beam_size > 1:   # beam 은 통째로 한 번에 (스트리밍 안 됨)
                    result = engine.translate_batch([tokens], beam_size=self.beam_size,
                                                    max_decoding_length=self.max_output_tokens, disable_unk=True)
                    pieces = result[0].hypotheses[0]
                else:
                    pieces = (step.token for step in engine.generate_tokens(
                        tokens, max_decoding_length=self.max_output_tokens, sampling_topk=1, disable_unk=True))
                for piece in pieces:
                    if self._cancelled:
                        break
                    delta = detok.push(piece)
                    if delta:
                        if first is None:
                            first = time.perf_counter() - t0
                        yield delta
                finished = not self._cancelled
            except GeneratorExit:
                raise   # 받는 쪽이 끊었다. generate_tokens 는 생성기가 닫히면 멈춘다
            except Exception as e:
                raise EngineError(f"번역 생성 실패: {e}") from e
            finally:
                log_event(logger, "mt_done", src=src, tgt=tgt, engine=self.name, input_tokens=len(tokens),
                          over_budget=len(tokens) > self.max_input_tokens, terms=terms, glossary_mode=mode,
                          glossary_missing=Glossary.missing(detok.text, terms) if finished else None,
                          first_piece_s=round(first, 3) if first is not None else None,
                          elapsed_s=round(time.perf_counter() - t0, 3), finished=finished, text=detok.text.strip())

    def cancel(self) -> None:
        """하던 생성을 멈춘다. 다음 토큰에서 멈추고, 같은 래퍼를 이어서 쓸 수 있다."""
        self._cancelled = True
