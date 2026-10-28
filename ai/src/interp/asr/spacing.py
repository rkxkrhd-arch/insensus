"""한국어 띄어쓰기 정리 (후처리).

SenseVoice 는 한국어를 토큰 단위로 띄어 쓴다 (예: "작업 이 끝나 는 공 고를").
번역(Gemma)과 화면 자막에 그대로 넘기면 읽기 어렵고 번역 품질에도 좋지 않아,
공백을 모두 지운 뒤 Kiwi 형태소 분석기(kiwipiepy)의 띄어쓰기 교정으로 다시 띄운다.

글자는 바꾸지 않고 공백만 바꾸므로 CER 은 그대로이고 어절 WER 만 달라진다 (112.8% → 29.6%, 2026-10-22).
kiwipiepy 가 없으면 경고를 한 번 남기고 원문을 그대로 돌려준다.

Kiwi 기본 설정은 오타·복합어 사전까지 올려 메모리를 약 500MB 더 쓴다. 띄어쓰기에는 필요 없으므로
light=True 로 빼면 +308MB 다 (2026-10-22 PC 측정). Pi 에서는 Gemma 와 메모리를 나눠 쓰므로 light 가 기본이다.

user_words 에 용어집·은어집 단어를 주면 Kiwi 사용자 사전에 넣는다 (user_words.py). 현장 용어가 한 어절로 붙는다
(타워 크레인 신호 수는 → 타워크레인 신호수는). STT 시험 50문장 어절 오류율 31.6% → 29.7% (2026-10-28 PC, light).
"""
from __future__ import annotations

import logging
import threading

from ..common.logging import log_event
from .user_words import add_user_words

logger = logging.getLogger("interp.asr")


class KoSpacer:
    def __init__(self, light: bool = True, user_words: list[str] | None = None):
        self.light = light
        self.user_words = user_words or []
        self.user_words_added = 0
        self._kiwi = None
        self._unavailable = False
        self.error: str | None = None
        self._lock = threading.Lock()

    def load(self) -> bool:
        """모델을 메모리에 올린다 (처음 한 번, PC 약 2초). 쓸 수 있으면 True."""
        with self._lock:
            if self._kiwi is None and not self._unavailable:
                try:
                    from kiwipiepy import Kiwi

                    kwargs = {"num_workers": 1}  # 인식 스레드와 CPU 를 다투지 않게
                    if self.light:
                        kwargs.update(load_typo_dict=False, load_multi_dict=False)
                    kiwi = Kiwi(**kwargs)
                    self.user_words_added = add_user_words(kiwi, self.user_words)
                    # 첫 호출에만 내부 초기화로 약 1초가 걸린다 → 로딩 때 미리 한 번 돌린다
                    kiwi.space("작업이끝나면모여주세요", reset_whitespace=True)
                    self._kiwi = kiwi
                except Exception as e:  # noqa: BLE001 — 미설치·지원하지 않는 플랫폼. 띄어쓰기 없이 계속 간다
                    self._unavailable = True
                    self.error = f"{type(e).__name__}: {e}"
                    log_event(logger, "ko_spacing_unavailable", logging.WARNING, error=self.error)
            return self._kiwi is not None

    def __call__(self, text: str) -> str:
        if not text.strip() or not self.load():
            return text
        return self._kiwi.space(text, reset_whitespace=True)  # 기존 공백을 무시하고 처음부터 다시 띄운다
