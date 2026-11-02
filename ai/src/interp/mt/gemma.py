"""MT 엔진: Gemma 4 E2B (.litertlm) 를 LiteRT-LM 0.13.1 로 같은 프로세스에서 돌린다.

계약 v2 3절에서 요구하는 것
  조각 스트리밍   translate() 가 생성되는 대로 글자 조각을 낸다
  토큰 수         count_tokens() 는 대화 표식(템플릿)까지 포함해 실제로 모델에 들어가는 전부를 센다
                  (render_message_to_string 으로 템플릿을 입힌 뒤 tokenize. 2026-10-27 확인: 지시문 2줄 + 짧은 문장 = 32토큰)
  중단            cancel() 은 다른 스레드에서 불러도 되고, 부르면 0.7초 안에 생성이 멎는다
                  ⚠️ 중단한 대화를 다시 쓰면 멈춘다 (2026-10-27 확인) → 번역마다 대화를 새로 열고 끝나면 닫는다 (0.5초 안)
  LLM 이어야 함   용어집을 프롬프트에 넣으므로

조각을 그만 받기만 하면 생성이 3초쯤 더 돌아 CPU 를 쓴다 (계약 v2 측정). 그래서 소비하는 쪽이 중간에 끊어도
(GeneratorExit) 같이 cancel_process 를 부른다.

Pi 5 실측 (2026-10-27, 50+50문장): 번역 평균 2.8~3.2초, 첫 조각 1.27초, 메모리 +1.2GB. 목표 1~2초는 아직 못 미침.
엔진 옵션 (2026-10-29 Pi 20문장): max_num_tokens=512 → 첫 조각 1.37→1.24초, 전체 3.24→3.00초.
  ⚠️ 그러나 2026-11-02 2호기·3호기에서 512 는 첫 번역이 DYNAMIC_UPDATE_SLICE 로 실패해 기본값(null)으로 되돌렸다. speculative decoding 은
전체 5% 빠르지만 첫 조각이 0.26초 늦어져 쓰지 않는다. 지시문을 한 줄로 줄이면 설명문을 붙여 10초 넘게 걸린다 (두 줄 유지).
1~2초가 꼭 필요하면 미세조정 quickmt 엔진(mt.engine: quickmt, 0.4~0.55초)을 쓴다 (S15P31E111-131).
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Iterator

from ..common.config import Config
from ..common.errors import EngineError, InvalidInputError, ModelLoadError, NotReady
from ..common.logging import log_event
from ..common.types import Lang, check_lang
from .base import Translator
from .glossary import Glossary
from .prompt import PROMPT_VERSION, fit_prompt

logger = logging.getLogger("interp.mt")


class GemmaTranslator(Translator):
    name = "gemma"

    def __init__(self, config: Config, glossary: Glossary | None = None):
        super().__init__(config, glossary)
        c = config.section(self.name)
        self.model_path = config.path(f"{self.name}.model_path")
        self.max_input_tokens = int(c.get("max_input_tokens", 128))
        self.top_k = int(c.get("top_k", 1))
        self.seed = int(c.get("seed", 0))
        self.max_output_tokens = c.get("max_output_tokens")
        self.max_num_tokens = c.get("max_num_tokens")      # KV 캐시 크기 (None 이면 모델 기본값). 512 가 7% 빠름 (Pi 2026-10-29)
        self.warmup = bool(c.get("warmup", True))
        self._lib = None
        self._engine = None
        self._scratch = None          # 템플릿을 입혀 보는 용도의 대화 (메시지는 보내지 않는다)
        self._current = None          # 지금 생성 중인 대화 (cancel 이 여기에 멈추라고 한다)
        self._cancelled = False
        self._lock = threading.Lock()  # 단말은 한 번에 한 건만 번역한다

    # ------------------------------------------------------------------ 로딩

    def load(self) -> None:
        if self.is_ready:
            return
        if self.model_path is None or not self.model_path.is_file():
            raise ModelLoadError(f"Gemma 모델 파일이 없습니다: {self.model_path} (mt.gemma.model_path 설정)")
        t0 = time.perf_counter()
        try:
            import litert_lm

            self._lib = litert_lm
            engine_kwargs = {"max_num_tokens": int(self.max_num_tokens)} if self.max_num_tokens else {}
            self._engine = litert_lm.Engine(str(self.model_path), backend=litert_lm.Backend.CPU(), **engine_kwargs)
            self._scratch = self._new_conversation()
        except Exception as e:
            raise ModelLoadError(f"Gemma 모델을 불러오지 못했습니다: {e}") from e
        self.is_ready = True
        if self.warmup:  # 첫 번역만 느린 부분을 부팅 때 미리 치른다
            self.translate_text("안녕하세요.", "ko", "en")
        log_event(logger, "mt_loaded", engine=self.name, model=str(self.model_path), prompt=PROMPT_VERSION,
                  elapsed_s=round(time.perf_counter() - t0, 2))

    def close(self) -> None:
        for conv in (self._scratch, self._current):
            if conv is not None:
                conv.close()
        self._scratch = self._current = None
        if self._engine is not None and hasattr(self._engine, "close"):
            self._engine.close()
        self._engine = None
        self.is_ready = False

    def _new_conversation(self):
        kwargs = {"sampler_config": self._lib.SamplerConfig(top_k=self.top_k, seed=self.seed)}  # 같은 입력 → 같은 번역
        if self.max_output_tokens:
            kwargs["max_output_tokens"] = int(self.max_output_tokens)
        return self._engine.create_conversation(**kwargs)

    # ------------------------------------------------------------------ 토큰

    def _count(self, prompt: str) -> int:
        """대화 표식을 입힌 뒤 센다 = 모델에 실제로 들어가는 전부."""
        rendered = self._scratch.render_message_to_string(prompt)
        return len(self._engine.tokenize(rendered))

    def _prepare(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None):
        if not self.is_ready:
            raise NotReady("번역 모델이 아직 준비되지 않았습니다 (load() 먼저)")
        check_lang(src)
        check_lang(tgt)
        if not text.strip():
            raise InvalidInputError("빈 글자는 번역할 수 없습니다")
        terms = self.select_terms(text, src, tgt, glossary)
        return fit_prompt(text, src, tgt, terms, self._count, self.max_input_tokens)

    def count_tokens(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> int:
        """용어를 예산에 맞춰 줄인 뒤, 실제로 넣을 프롬프트의 토큰 수."""
        return self._prepare(text, src, tgt, glossary)[2]

    # ------------------------------------------------------------------ 번역

    def translate(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> Iterator[str]:
        prompt, terms, n_tokens = self._prepare(text, src, tgt, glossary)
        with self._lock:
            self._cancelled = False
            conv = self._current = self._new_conversation()
            t0 = time.perf_counter()
            first = None
            out = ""
            finished = False
            try:
                for chunk in conv.send_message_async(prompt):
                    if self._cancelled:
                        break
                    for item in chunk.get("content", []):
                        if item.get("type") == "text" and item.get("text"):
                            if first is None:
                                first = time.perf_counter() - t0
                            out += item["text"]
                            yield item["text"]
                finished = not self._cancelled
            except GeneratorExit:
                conv.cancel_process()  # 받는 쪽이 끊었다. 생성이 뒤에서 계속 돌지 않게 멈춘다
                raise
            except Exception as e:
                raise EngineError(f"번역 생성 실패: {e}") from e
            finally:
                self._current = None
                conv.close()  # 중단한 대화는 다시 못 쓴다. 다음 번역은 새 대화로
                log_event(logger, "mt_done", src=src, tgt=tgt, prompt=PROMPT_VERSION, input_tokens=n_tokens,
                          over_budget=n_tokens > self.max_input_tokens, terms=terms,
                          glossary_missing=Glossary.missing(out, terms) if finished else None,
                          first_piece_s=round(first, 3) if first is not None else None,
                          elapsed_s=round(time.perf_counter() - t0, 3), finished=finished, text=out.strip())

    def cancel(self) -> None:
        """하던 생성을 멈춘다. 같은 래퍼를 이어서 다시 쓸 수 있다 (다음 translate 가 새 대화를 연다)."""
        conv = self._current
        if conv is None:
            return
        self._cancelled = True
        try:
            conv.cancel_process()
        except Exception as e:  # noqa: BLE001 — 이미 끝난 대화면 무시
            log_event(logger, "mt_cancel_ignored", logging.DEBUG, error=str(e))
