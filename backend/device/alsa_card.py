# alsa_card.py: PortAudio 를 부르기 전에 그 장치의 ALSA 카드가 아직 꽂혀 있는지 본다 (S15P31E111-200)
#
# 돌려 보기
#   cd backend && ../.venv/bin/python -m pytest device/tests/test_alsa_card.py -q
#
# 왜 있나 — 카드가 빠진 채로 열면 프로세스가 죽는다
#   2026-11-09 14:56 ssafy-01. USB 카드(card 2)가 빠진 뒤 발언권이 와서 마이크를 열었다.
#   PortAudio 안에서 C assert 가 실패해 SIGABRT 로 죽었다. 파이썬 예외가 아니라 try 로 못 잡는다.
#     ALSA lib confmisc.c:165:(snd_config_get_card) Cannot get card index for 2
#     pa_linux_alsa.c:2178: PaAlsaStream_Initialize: Assertion `self->capture.nfds || ...' failed.
#   PortAudio 는 장치 목록을 Pa_Initialize 때 한 번 읽는다(`import sounddevice`). 그래서 카드가
#   빠져도 목록에는 'USB Audio Device: - (hw:2,0)' 이 남고, 이름으로 고르기(-147)가 그 자리를 집는다.
#   그 자리를 열면 PortAudio 가 ALSA 에 "hw:2,0" 을 연다 — 위 첫 줄이 그 흔적이다.
#   그래서 **PortAudio 밖에서**(/proc/asound/cards) 먼저 보고, 없으면 파이썬 예외로 끝낸다.
#
# 무엇을 보나
#   PortAudio 의 ALSA 장치 이름은 「카드 이름: PCM 이름 (hw:카드,장치)」 꼴이다.
#   /proc/asound/cards 의 첫 줄은 「번호 [id]: 드라이버 - 카드 이름」 꼴이다. 카드 이름이 같은 값이다
#   (둘 다 커널의 card->shortname).
#     있음      그 번호가 있고 이름이 맞다
#     없음      그 번호가 없다. 같은 이름의 카드가 다른 번호에 있으면 그 번호도 알려 준다
#     딴 카드   그 번호에 이름이 다른 카드가 있다. 열면 엉뚱한 카드다 — 없음과 같이 막는다
#     모름      hw 이름이 아니다(default·sysdefault) · /proc/asound 가 없다(윈도·WSL).
#               이때는 막지 않는다. 지금까지와 똑같이 연다
#   ⚠️ 카드 이름은 이름 **앞머리**로 견준다(startswith). PortAudio 이름을 「: 」로 잘라서 견주면
#      카드 이름에 「: 」가 든 카드에서 멀쩡한 카드를 「딴 카드」로 막는다 — 마이크가 안 열린다.
#
# ⚠️ 막지 못하는 것 — 본 뒤에 빠지면 그대로 죽는다
#   이 확인과 PortAudio 의 snd_pcm_open 사이에 카드가 빠지면 막을 길이 없다. 그 틈은 마이크에서
#   확인 → RawInputStream 사이다. 처음 여는 회차에는 표본율 고르기(파이 62ms, audio_in.py)가
#   끼므로 audio_in 은 스트림을 만들기 직전에 한 번 더 본다. 틈을 0 으로 만드는 방법은 없다.
#
# 값 — 안 쟀다 (파이)
#   /proc/asound/cards 를 한 번 읽고 줄 몇 개를 맞춰 본다. 노트북 tmpfs 에서는 수십 µs 다
#   (RESULT.md). 파이의 procfs 에서는 안 쟀다. 마이크는 발화마다 여는데 여는 데 38ms 가 든다.
#
# 다시 꽂으면 — PortAudio 를 다시 읽지 않는다 (sounddevice._terminate/_initialize 를 안 쓴다)
#   ⚠️ Pa_Terminate 는 **프로세스 안의 열린 스트림을 전부 닫는다.** 이어폰은 회의 내내 열어 둔다
#      (device_b._ear_work 가 띄울 때 연다 · F-03-R4. 죽었을 때만 다시 연다 · -204). 그 스트림의 콜백 스레드가 도는 중에
#      다른 스레드(작업 스레드)가 terminate 하면, DeviceSink 가 쥔 스트림 포인터가 풀린 메모리를
#      가리킨다. 그 뒤 close() 가 그 포인터로 Pa_StopStream 을 부른다. 또 하나의 C 쪽 사고 자리다.
#   그래서 이렇게 둔다.
#     같은 번호로 돌아오면   PortAudio 목록의 "hw:2,0" 이 그대로 맞는다. 다음 열기에서 그냥 열린다
#     다른 번호로 돌아오면   목록이 그 카드를 모른다. 「다시 켜야 잡는다」를 한 줄 적고 막는다
#   어느 번호로 돌아오는지는 커널이 정한다. 파이에서 안 봤다 (RESULT.md 「확인하지 않은 것」).

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

from device.log_gate import LogGate

_log = logging.getLogger(__name__)

CARDS_PATH = Path("/proc/asound/cards")

PRESENT = "present"  # 있음
GONE = "gone"  # 없음
REPLACED = "replaced"  # 그 번호에 딴 카드
UNKNOWN = "unknown"  # 볼 수 없다. 막지 않는다

# PortAudio ALSA 이름 끝의 (hw:카드,장치). 앞은 카드 이름과 PCM 이름이다
_HW_TAIL = re.compile(r"\(hw:(\d+),(\d+)\)\s*$")
# /proc/asound/cards 의 첫 줄. 둘째 줄(긴 이름)은 공백으로 시작해 안 걸린다
_CARD_LINE = re.compile(r"^\s*(\d+) \[[^\]]*\]: .*? - (.*?)\s*$")


@dataclass(frozen=True)
class CardCheck:
    state: str
    card: int | None = None  # PortAudio 이름이 가리키는 카드 번호
    name: str | None = None  # 그 번호에 지금 있는 카드 이름 (딴 카드일 때 쓴다)
    moved_to: int | None = None  # 같은 이름의 카드가 지금 있는 번호 (없음일 때)

    @property
    def blocked(self) -> bool:
        """열면 안 되나. 모름은 막지 않는다."""
        return self.state in (GONE, REPLACED)


def parse_cards(text: str) -> dict[int, str]:
    """/proc/asound/cards 글을 {번호: 카드 이름} 으로. 「--- no soundcards ---」 면 빈 사전이다."""
    cards: dict[int, str] = {}
    for line in text.splitlines():
        m = _CARD_LINE.match(line)
        if m:
            cards[int(m.group(1))] = m.group(2)
    return cards


def _read_cards_text() -> str | None:
    """없으면 None. 윈도·WSL 에는 /proc/asound 가 없다. 시험은 이 함수를 바꿔 끼운다."""
    try:
        return CARDS_PATH.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def check_card(pa_name: str | None, cards_text: str | None = None) -> CardCheck:
    """PortAudio 장치 이름이 가리키는 ALSA 카드가 지금 있나. PortAudio 는 안 부른다.

    cards_text 를 안 주면 /proc/asound/cards 를 읽는다.
    """
    if not pa_name:
        return CardCheck(UNKNOWN)
    m = _HW_TAIL.search(pa_name)
    if m is None:
        return CardCheck(UNKNOWN)  # default · sysdefault · 윈도 이름. 카드 번호가 안 들어 있다
    card = int(m.group(1))
    if cards_text is None:
        cards_text = _read_cards_text()
        if cards_text is None:
            return CardCheck(UNKNOWN, card)
    cards = parse_cards(cards_text)

    def same(name: str) -> bool:
        return bool(name) and pa_name.startswith(f"{name}: ")

    now = cards.get(card)
    if now is not None:
        return CardCheck(PRESENT, card) if same(now) else CardCheck(REPLACED, card, now)
    moved = next((i for i, name in sorted(cards.items()) if same(name)), None)
    return CardCheck(GONE, card, moved_to=moved)


class CardWatch:
    """마이크 하나·이어폰 하나가 하나씩 든다. 빠짐과 돌아옴을 **한 줄씩** 적는다.

    여는 일은 발화마다 일어난다. 그래서 LogGate 로 누른다 (1·10·100번째만 적는다).
    ⚠️ 돌아옴은 clear() 다 — 「있다」 한 번이 결론이다 (audio_in 의 _device_gate 와 같은 자리).
    ⚠️ fail(key=...) 로 상태를 열쇠로 준다. 「없음」에서 「다른 번호로 돌아옴」으로 바뀌면
       사람이 할 일(다시 켜기)이 바뀌므로 다시 적는다.
    """

    def __init__(self, what: str) -> None:
        self._what = what  # 「마이크」 · 「이어폰」. 로그 머리
        self._gate = LogGate()

    def check(self, pa_name: str | None) -> str | None:
        """열면 안 되면 그 까닭(글자)을 돌려준다. 열어도 되면 None.

        예외는 부르는 쪽이 제 모듈의 AudioFormatError 로 올린다 — audio_in 과 audio_out 은
        서로를 import 하지 않는다 (두 파일 머리 주석).
        """
        result = check_card(pa_name)
        if not result.blocked:
            if result.state == PRESENT and self._gate.clear():
                _log.info("%s 카드가 돌아왔다: card%d (%s)", self._what, result.card, pa_name)
            return None
        reason = _reason(result, pa_name)
        if self._gate.fail(key=(result.state, result.moved_to)):
            _log.warning("%s 카드가 빠졌다 - PortAudio 를 안 부르고 예외로 끝낸다: %s", self._what, reason)
        return reason


def _reason(result: CardCheck, pa_name: str | None) -> str:
    if result.state == REPLACED:
        return (f"card{result.card} 자리에 다른 카드({result.name!r})가 있다. "
                f"고른 장치는 {pa_name!r} 이다 - 백엔드를 다시 켜야 장치 목록을 새로 읽는다")
    if result.moved_to is not None:
        return (f"card{result.card} 가 없다. 같은 이름의 카드가 card{result.moved_to} 로 돌아왔는데 "
                f"PortAudio 목록은 card{result.card} 를 쥐고 있다 - 백엔드를 다시 켜야 잡는다")
    return f"card{result.card} 가 없다 ({pa_name!r}). 카드가 빠졌다 - 다시 꽂으면 다음 열기에서 다시 본다"
