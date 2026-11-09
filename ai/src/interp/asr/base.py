"""ASR 래퍼 인터페이스 (계약 v2 2절). 말 → 글자.

백엔드가 부르는 순서
    asr.load()                       부팅 때 한 번. 모델을 올린다 (블록, 수 초)
    asr.start("ko", on_utterance)    발언권을 받으면
    asr.feed(pcm)  …                 20~30ms 블록. 기다리지 않고 바로 돌아온다
    asr.stop()                       발언권을 놓으면. 하던 문장을 마저 확정해 한 번 더 내고 끝난다 (블록)

문장을 자르는 것도, 빈 결과·헛소리·소음이 만든 한 글자를 거르는 것도 래퍼가 한다.
on_utterance 는 인식 작업 스레드에서 불린다. asyncio 루프로 넘길 때는 loop.call_soon_threadsafe 를 쓴다.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable

from ..common.audio import iter_blocks
from ..common.config import Config
from ..common.types import Lang, Utterance

OnUtterance = Callable[[Utterance], None]


class Transcriber(ABC):
    name = "base"
    # 선택 칸: VAD 가 마지막으로 말소리를 본 시각 (time.monotonic). VAD 를 돌리는 엔진만 갱신한다.
    # 백엔드가 무음 시계를 다시 세는 데 읽기만 한다 (S15P31E111-197). 계약 v2 의 네 메서드는 그대로다.
    voice_at: float | None = None

    def __init__(self, config: Config):
        """config 는 설정의 asr 섹션이다. 엔진별 값은 config.get(f"{name}.키") 로 읽는다."""
        self.config = config
        self.is_ready = False

    @abstractmethod
    def load(self) -> None:
        """모델을 메모리에 올린다. 끝나면 is_ready 가 참이 된다."""

    @abstractmethod
    def start(self, lang: Lang, on_utterance: OnUtterance) -> None: ...

    @abstractmethod
    def feed(self, pcm: bytes) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    # ------------------------------------------------------------------ 편의 (평가·도구용)

    def transcribe(self, pcm: bytes, lang: Lang) -> str:
        """녹음 하나를 통째로 인식한다 (블록). 문장이 여럿이면 공백으로 잇는다."""
        texts: list[str] = []
        self.start(lang, lambda u: texts.append(u.text))
        try:
            for block in iter_blocks(pcm):
                self.feed(block)
        finally:
            self.stop()
        return " ".join(t for t in texts if t).strip()
