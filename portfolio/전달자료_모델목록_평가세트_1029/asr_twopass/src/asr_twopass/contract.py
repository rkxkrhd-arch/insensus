"""백엔드 ↔ ASR 래퍼 계약 (model-wrapper.md v1 제안, Jira S15P31E111-29 · 2·3절).

- 입력: 16kHz · 모노 · int16 리틀엔디언 PCM 바이트, 20~30ms 블록으로 계속 들어온다. feed는 블록하지 않는다.
- 발화 분절과 걸러내기(빈 결과·환각)는 래퍼가 한다. 발화 하나가 완성될 때마다 on_utterance가 불린다.
- stop은 진행 중이던 발화를 확정해 한 번 더 낸 뒤 끝낸다.
- is_ready가 거짓일 때 부르면 NotReady, 처리 실패는 WrapperError.
"""
from __future__ import annotations

from typing import Callable, Literal, NamedTuple, Protocol, runtime_checkable

Lang = Literal["ko", "en"]


class Utterance(NamedTuple):
    text: str
    lang: Lang


class NotReady(Exception):
    """모델이 아직 준비되지 않음. 백엔드는 기다리고 화면에 "준비 중"을 띄운다."""


class WrapperError(Exception):
    """처리 실패. 백엔드는 그 발화를 버리고 로그에 남긴다."""


@runtime_checkable
class Transcriber(Protocol):
    is_ready: bool

    def start(self, lang: Lang, on_utterance: Callable[[Utterance], None]) -> None: ...

    def feed(self, pcm: bytes) -> None: ...

    def stop(self) -> None: ...
