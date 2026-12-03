"""한국어 띄어쓰기 정리 (후처리).

SenseVoice는 한국어를 토큰 단위로 띄어 쓴다 (예: "작업 이 끝나 는 공 고를").
번역(Gemma)과 화면 자막에 그대로 넘기면 읽기 어렵고 번역 품질에도 좋지 않아,
공백을 모두 지운 뒤 Kiwi 형태소 분석기(kiwipiepy)의 띄어쓰기 교정으로 다시 띄운다.

글자는 바꾸지 않고 공백만 바꾸므로 CER(글자 오류율)은 그대로이고 WER(어절 오류율)만 달라진다.
kiwipiepy가 설치되어 있지 않으면 경고를 한 번 남기고 원문을 그대로 돌려준다.

Kiwi 기본 설정은 큰 언어 모델과 오타·복합어 사전까지 올려 메모리를 약 500MB 더 썼다
(2026-10-22 PC 측정). Pi에서는 Gemma와 메모리를 나눠 써야 하므로 model_type·사전을 고를 수 있게 한다.
"""
from __future__ import annotations

import logging
import threading

logger = logging.getLogger("asr_twopass")


class KoSpacer:
    def __init__(self, model_type: str | None = None, light: bool = False):
        """model_type: Kiwi 언어 모델 ("knlm" 작고 빠름, "sbg", "cong" 등). None이면 Kiwi 기본값.
        light: True면 띄어쓰기에 필요 없는 오타·복합어 사전을 올리지 않는다."""
        self.model_type = model_type
        self.light = light
        self._kiwi = None
        self._unavailable = False
        self.error: str | None = None
        self._lock = threading.Lock()

    def load(self) -> bool:
        """모델을 메모리에 올린다 (처음 한 번, PC에서 약 2초). 쓸 수 있으면 True."""
        with self._lock:
            if self._kiwi is None and not self._unavailable:
                try:
                    from kiwipiepy import Kiwi

                    kwargs = {"num_workers": 1}  # 인식 스레드와 CPU를 다투지 않게 스레드를 늘리지 않는다
                    if self.model_type:
                        kwargs["model_type"] = self.model_type
                    if self.light:
                        kwargs.update(load_typo_dict=False, load_multi_dict=False)
                    kiwi = Kiwi(**kwargs)
                    # 첫 호출에만 내부 초기화로 약 1초가 걸린다 (2026-10-22 측정) → 로딩 때 미리 한 번 돌린다
                    kiwi.space("작업이끝나면모여주세요", reset_whitespace=True)
                    self._kiwi = kiwi
                except Exception as e:  # 미설치·지원하지 않는 플랫폼
                    self._unavailable = True
                    self.error = f"{type(e).__name__}: {e}"
                    logger.warning("ko_spacing_unavailable", extra={"fields": {"error": str(e)}})
            return self._kiwi is not None

    def __call__(self, text: str) -> str:
        if not text.strip() or not self.load():
            return text
        # reset_whitespace=True: 기존 공백을 무시하고 처음부터 다시 띄운다
        return self._kiwi.space(text, reset_whitespace=True)
