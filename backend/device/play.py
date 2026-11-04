# play.py: 재생 지시 하나를 구 단위로 옮기고 합성해 이어폰에 흘린다 (S15P31E111-162)
#
# 스레드가 없다. 돌리는 것은 device_b.py 의 재생 작업 스레드이고, 여기는 **한 발화를 어떤 순서로
# 만들어 넣나**만 있다. 그래서 가짜 번역기·가짜 합성기·가짜 시계로 시험한다 (tests/test_play.py).
#
# 둘로 나뉜다
#   stream_clauses   옮긴 조각을 모아 **구가 둘 이상 되면 앞 구를 바로 낸다.** 마지막 구는 남긴다 —
#                    아직 자라는 중일 수 있다. 다 옮기기를 기다리지 않으므로 첫 소리가 빨리 난다.
#                    backend/tools/e2e_demo/listener.py 의 translate() 가 돌려 본 모양 그대로다.
#   Speaking         구 하나하나를 합성해 이어폰에 넣는다. **언제 첫 소리를 내기 시작하나**가 여기 있다.
#
# ---- ⚠️ 구 나누기는 공백을 한 칸으로 줄인다 ----
#
# split_clauses 가 돌려준 구는 공백이 한 칸으로 줄어 있다. 모아 둔 글에서 그 구를 찾아 떼어 내려면
# 모아 둔 글도 **같게 줄여야** 한다. 줄바꿈·겹공백에서 한 번 걸렸다 (listener.py, 2026-10-29).
# 끝 공백은 따로 살린다 — "Hello, wor" 뒤에 "ld" 가 오면 "world" 여야 하고, "Hello, world " 뒤에
# "is" 가 오면 "world is" 여야 한다. 끝 공백을 버리면 뒤의 것이 "worldis" 가 된다.
#
# ---- 시작 규칙: 쌓인 소리가 모자라면 하나 더 만들고 시작한다 (Jira 3-3 의 ②) ----
#
# 흘려 보내면 첫 소리는 0.89초인데 **구 1 과 구 2 사이가 1.3초 빈다.** 2026-11-04 교육장 파이 실측
# (한국어 네 구, 소리 10.8초): 구 1 이 1.11초치인데 구 2 는 3.28초에야 나온다. 짧은 구는 실시간보다
# 느리게 만들어진다(고정 비용) — 소리 1.1초짜리 구 하나를 만드는 데 1.2초다.
#
#   첫 구 소리 2.6초 위    틈 0 (여섯 건 다)
#   1.4~1.7초            경계
#   1.3초 아래            전부 틈
#
# 그래서 **다음 구를 만드는 동안 재생할 소리가 있나**를 보고 시작한다.
#
#   다음 구 만들 시간 = (지금까지 글자당 걸린 시간) × (다음 구 글자 수)
#   그것이 쌓아 둔 소리보다 길면   하나 더 만들어 쌓는다
#   짧거나 같으면                쌓아 둔 것을 넣기 시작하고, 다음 구부터는 만드는 대로 넣는다
#
# ⚠️ 상수가 없다. 글자당 시간을 이 발화에서 재므로 기기가 느려져도 저절로 맞는다.
# ⚠️ 처음 쓴 규칙은 틀렸다 — 「첫 구의 rtf ≥ 1 이면 기다린다」. 첫 구 rtf 가 0.81 이라 바로 시작해
#    놓고 65회 끊겼다. 가르는 것은 첫 구가 얼마나 빨리 만들어졌나가 아니라 **다음 구를 만드는 동안
#    재생할 소리가 있나**다.
#
# 파이 실측 (2026-11-04, 같은 날)
#   첫 구가 짧은 글    흘려 보내기 첫 소리 0.89초·끊김 65회·틈 1300ms  →  이 규칙 3.29초·0회·0ms
#   첫 구가 긴 글      흘려 보내기 3.11초·0회                        →  이 규칙 3.11초·0회 (손해 0)
#
# ⚠️ ②냐 ③(그냥 흘려 보낸다. 틈이 구 경계에 떨어져 쉼으로 들린다)이냐는 **사람이 정한다**고 Jira 에
#    적혀 있고 아직 안 정해졌다. 둘 다 같은 자리라 fill_first 하나로 바꾼다. 기본은 ② 다 —
#    긴 첫 구에는 손해가 0 이고 짧을 때만 2.4초를 더 써서 1.3초 틈을 없앤다. 정해지면 이 줄을 고친다.
#
# ⚠️ 번역까지 넣고는 안 쟀다. CPU 가 더 붐비면 글자당 시간이 는다 — 그래서 상수가 아니라 재는 값이다.

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator

SAMPLE_WIDTH = 2  # int16 모노. audio_out.py 와 같다


def stream_clauses(pieces: Iterable[str], split: Callable[[str], list[str]]) -> Iterator[str]:
    """옮긴 조각을 모아 구가 둘 이상 되면 앞 구를 낸다. 조각이 다 오면 남은 것도 구로 나눠 낸다.

    옮기지 않는 발화는 조각 하나짜리(pieces=[text])로 넣으면 된다. 결과는 split(text) 와 같다.
    """
    buf = ""
    for piece in pieces:
        buf += piece
        clauses = split(buf)
        while len(clauses) > 1:  # 마지막 구는 아직 자라는 중일 수 있어 남긴다
            clause = clauses.pop(0)
            norm = " ".join(buf.split()) + (" " if buf[-1:].isspace() else "")
            at = norm.find(clause)
            if at < 0:
                # 구 나누기가 글자를 바꿨다(지금은 그런 일이 없다). 그래도 멈추지 않고 남은 구를 그대로 쓴다
                buf = " ".join(clauses)
            else:
                buf = norm[at + len(clause):]
            yield clause
    yield from split(buf)


class Speaking:
    """한 발화를 구 단위로 합성해 이어폰에 넣는다. 첫 소리를 **언제** 내기 시작하나가 여기 있다.

    say(구) 를 구가 생기는 대로 부르고, 끝나면 end() 를 부른다. 중간에 그만두면 end() 를 부르지 않는다.

    synthesize   구 하나를 소리 조각(bytes)으로 흘려 주는 함수
    write        조각 하나를 이어폰에 넣는 함수. 기다리지 않는다 (EarOutput.write 에 발화 번호를 묶은 것)
    samplerate   쌓아 둔 바이트를 초로 바꾸는 데 쓴다. 합성기가 정한 값이다
    fill_first   참이면 위 시작 규칙(②), 거짓이면 그냥 흘려 보낸다(③)
    now          시계. 시험에서 가짜를 준다
    """

    def __init__(
        self,
        synthesize: Callable[[str], Iterable[bytes]],
        write: Callable[[bytes], None],
        samplerate: int,
        *,
        fill_first: bool = True,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._synthesize = synthesize
        self._write = write
        self._samplerate = samplerate
        self._fill_first = fill_first
        self._now = now
        self._held: list[bytes] = []  # 아직 이어폰에 안 넣고 쌓아 둔 조각
        self._held_bytes = 0
        self._synth_s = 0.0  # 지금까지 합성에 쓴 시간
        self._chars = 0  # 지금까지 합성한 글자 수
        self.started = False  # 이어폰에 넣기 시작했나
        self.started_at: float | None = None  # 처음 이어폰에 넣은 시각 (now 기준)
        self.clauses = 0
        self.audio_bytes = 0  # 합성된 소리 전부 (쌓아 둔 것 포함)
        self.held_before_start = 0  # 시작 전에 쌓아 둔 구 수. ② 가 몇 구를 기다렸나

    @property
    def held_seconds(self) -> float:
        return self._held_bytes / SAMPLE_WIDTH / self._samplerate

    def estimate(self, clause: str) -> float:
        """이 구를 만드는 데 걸릴 시간(초). 지금까지 글자당 걸린 시간으로 짐작한다. 잰 것이 없으면 0."""
        if not self._chars:
            return 0.0
        return self._synth_s / self._chars * len(clause)

    def say(self, clause: str) -> None:
        if self._fill_first and not self.started and self._held and self.estimate(clause) <= self.held_seconds:
            # 쌓아 둔 소리가 이 구를 만드는 동안 버틸 만큼 된다. 지금 시작하고 이 구는 만드는 대로 넣는다
            self._start()
        self.clauses += 1
        if not self._fill_first and not self.started:
            self._start()  # ③: 첫 조각부터 바로 넣는다
        started = self._now()
        for pcm in self._synthesize(clause):
            self.audio_bytes += len(pcm)
            if self.started:
                self._write(pcm)
            else:
                self._held.append(pcm)
                self._held_bytes += len(pcm)
        self._synth_s += self._now() - started
        self._chars += len(clause)
        if not self.started:
            self.held_before_start = self.clauses

    def end(self) -> None:
        """구는 여기까지다. 아직 시작 전이면(구 하나짜리 발화, 또는 끝까지 모자랐다) 지금 넣는다."""
        if not self.started:
            self._start()

    def _start(self) -> None:
        self.started = True
        self.started_at = self._now()
        for pcm in self._held:
            self._write(pcm)
        self._held.clear()
        self._held_bytes = 0
