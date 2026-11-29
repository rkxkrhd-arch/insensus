# alsa_card.py: PortAudio 를 부르기 전에 그 장치의 ALSA 카드가 아직 꽂혀 있는지 본다 (S15P31E111-200)
#               카드가 빠지고 돌아오는 것을 늘 본다 · PortAudio 목록을 다시 읽는다 (S15P31E111-218)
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
# 다시 꽂으면 — 열린 스트림이 0개일 때만 PortAudio 목록을 다시 읽는다 (S15P31E111-218, PortAudio.reload)
#   ⚠️ Pa_Terminate 는 **프로세스 안의 열린 스트림을 전부 닫는다.** 이어폰은 회의 내내 열어 둔다
#      (device_b._ear_work 가 띄울 때 연다 · F-03-R4. 죽었을 때만 다시 연다 · -204). 그 스트림의 콜백 스레드가 도는 중에
#      다른 스레드(작업 스레드)가 terminate 하면, DeviceSink 가 쥔 스트림 포인터가 풀린 메모리를
#      가리킨다. 그 뒤 close() 가 그 포인터로 Pa_StopStream 을 부른다. 또 하나의 C 쪽 사고 자리다.
#   그래서 이렇게 둔다.
#     같은 번호로 돌아오면   PortAudio 목록의 "hw:2,0" 이 그대로 맞는다. 다시 읽지 않고 연다
#     다른 번호로 돌아오면   목록이 그 카드를 모른다. 빠질 때 마이크·이어폰을 닫았으므로 열린 스트림이 0개다.
#                          그것을 **센 값으로** 확인하고(PortAudio.streams) 다시 읽는다 (device_b 「-218」)
#     스트림이 남아 있으면   다시 읽지 않는다. 「다시 켜야 잡는다」를 적는다. 닫다 막힌 스트림(-204 EAR_ABORT_S)이 그 자리다 -
#                          닫혔는지 모르는 스트림을 Pa_Terminate 로 또 닫으면 위 사고 자리다
#   스트림을 만드는 일과 다시 읽는 일은 PortAudio.lock 하나로 가른다. 마이크는 작업 스레드가, 이어폰은 이어폰·감시
#   스레드가 열기 때문이다. 센 값은 스트림을 만든 직후 올리고 close 가 돌아온 뒤 내린다.
#   어느 번호로 돌아오는지는 커널이 정한다. 11/10 ssafy-01 에서는 네 번 다 같은 card2 로 돌아왔다 (1회차 보고서 raw journal
#   「이어폰 출력을 다시 열었다 (44100Hz, USB Audio Device: - (hw:2,0) (ALSA))」 17:16:48 · 17:17:52 · 17:19:37 · 17:29:26).
#
# 감시 스레드 — CardMonitor (S15P31E111-218)
#   CardWatch 는 **열 때만** 본다. 그래서 11/10 17:22:37~17:28:54 의 빠짐은 백엔드 로그에 안 남았다 (커널 로그에만).
#   CardMonitor 가 /proc/asound/cards 를 POLL_S 마다 읽어 빠짐·돌아옴을 한 줄씩 적고, 부르는 쪽(device_b)이 스트림을 닫고 연다.
#   ⚠️ 이 두 줄은 약속이다. S15P31E111-220 이 Grafana 로 읽는다. 바꾸려면 두 스토리가 같이 바꾼다.
#     오디오 장치 빠짐 card=<번호> id=<ALSA id>
#     오디오 장치 돌아옴 card=<번호> id=<ALSA id> 빠져 있던 시간=<초>s
#   어느 카드를 보나   이름에 조각(audio_out.OUTPUT_NAME_HINTS)이 든 첫 카드. PortAudio 장치를 이름으로 고르는 순서와 같다
#   빨리 뺐다 꽂으면   읽는 사이에 같은 번호로 돌아오면 목록만으로는 못 가른다. USB 카드는 /proc/asound/cardN/usbbus
#                    (「버스/장치 번호」, 커널 v6.12 sound/usb/proc.c:33-38)도 본다. 다시 붙으면 장치 번호가 바뀐다
#                    (11/10 01 커널 로그: 9 → 11 → 12 → 16). 그때 빠짐·돌아옴을 한꺼번에 적고, 빠져 있던 시간은 읽은 간격이다(윗값)
#   띄울 때 없으면     빠짐 줄이 없다(번호를 모른다). 경고 한 줄을 적고, 돌아옴 줄의 시간은 감시를 시작한 때부터 잰다
#   /proc 이 없으면    (윈도·WSL) 한 줄 적고 감시 스레드가 끝난다. 열 때 보는 CardWatch 와 같은 「모름」이다
#   ⚠️ 값 — 안 쟀다 (파이). /proc/asound/cards 와 usbbus 를 0.25초마다 한 번씩 읽는다. 노트북 tmpfs 에서 수십 µs 다.
#
# ⚠️ 카드가 없는 동안 한 코어 100% (11/10 01, 17:24~17:29) — 원인은 **PortAudio 의 콜백 스레드**다
#   빠진 카드에 열린 스트림이 남으면 그 스트림의 C 스레드가 쉬지 않고 돈다. 파이는 libportaudio2 19.6.0-1.2+b3
#   (infra/version-pins.txt:19)이고, 아래 행은 업스트림 v19.6.0(pa_stable_v190600_20161030)의 src/hostapi/alsa/pa_linux_alsa.c 다.
#   데비안 판은 행이 5줄 밀린다 (journal 의 「line: 3042」 snd_pcm_drop 이 업스트림 3037).
#     ① 커널은 빠진 카드의 파일에 poll 하면 기다리지 않고 EPOLLERR|EPOLLNVAL 을 돌려준다 (sound/core/init.c:443-446, 512)
#     ② PortAudio 는 POLLERR 을 xrun 으로 친다 (pa_linux_alsa.c:3657-3665)
#     ③ xrun 처리는 상태가 SND_PCM_STATE_XRUN 일 때만 무엇을 한다. 빠진 카드는 DISCONNECTED 라 아무것도 안 하고
#        오류 없이 돌아온다 (3254-3315)
#     ④ 콜백 스레드는 xrun 이면 쉬지 않고 continue 로 다시 poll 한다 (4269-4273). 잠드는 자리는 poll 이 0 을 돌려줄
#        때뿐이다 (3838-3852). 콜백은 안 불린다 — 그래서 -204 는 「408.1초 동안 소리를 안 가져갔다」로 봤다
#   시각이 맞는다. 이어폰이 죽어 있던 네 구간(빠진 때 커널 로그 → -204 가 닫은 때)과 1분 status 줄의 한 코어 최대
#   (1회차 보고서 trace/status-1700-1745.csv, 줄은 앞 1분 값)를 견주면 분마다 「도는 초 / 60」 에 붙는다.
#     죽은 구간                         status 줄   한 코어 최대   그 1분 안에서 죽어 있던 초
#     17:15:53 ~ 17:16:48 (54.9초)     17:16:01    15.0%        8초 (13%)
#                                     17:17:01    82.6%        47초 (78%)
#     17:17:13 ~ 17:17:52 (39.8초)     17:18:01    69.4%        39초 (65%)  ⚠️ USB 장치가 0.73초 만에 다시 붙었다 (커널 17:17:13.004 → 13.730)
#     17:18:35 ~ 17:19:37 (61.9초)     17:19:01    44.0%        26초 (43%)
#                                     17:20:01    60.5%        36초 (60%)
#     17:22:37 ~ 17:29:25 (408.1초)    17:23:01    40.3%        24초 (40%)
#                                     17:24 ~ 17:29  100%      60초
#                                     17:30:01    47.4%        25초 (42%)  카드는 17:28:54 에 돌아왔는데 안 멎었다
#   (그 1분에 발화 처리가 섞인 줄은 그만큼 더 높다.) 카드가 돌아와도 멎지 않고 **스트림을 닫아야** 멎는다.
#   그래서 빠지면 바로 닫는다 (device_b 「-218」). 17:17:13 처럼 읽는 사이에 돌아온 회차는 usbbus 로 가른다 (위 「감시 스레드」).
#   마이크도 같은 고리다 (방향만 capture). 마이크는 발언 중에만 열려 있다.
#   ⚠️ 파이에서 스레드 단위(top -H)로 본 것이 아니다. 위 코드와 시각으로 맞춘 것이다 — merge 뒤 Pi 확인 몫이다.

from __future__ import annotations

import functools
import logging
import re
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from device.log_gate import LogGate

_log = logging.getLogger(__name__)

CARDS_PATH = Path("/proc/asound/cards")
# 감시 스레드가 /proc/asound/cards 를 읽는 간격. 완료 조건이 「1초 안에 감지」라 그 1/4 로 둔다 (머리 「감시 스레드」)
POLL_S = 0.25

PRESENT = "present"  # 있음
GONE = "gone"  # 없음
REPLACED = "replaced"  # 그 번호에 딴 카드
UNKNOWN = "unknown"  # 볼 수 없다. 막지 않는다

# PortAudio ALSA 이름 끝의 (hw:카드,장치). 앞은 카드 이름과 PCM 이름이다
_HW_TAIL = re.compile(r"\(hw:(\d+),(\d+)\)\s*$")
# /proc/asound/cards 의 첫 줄 「번호 [id]: 드라이버 - 카드 이름」. 둘째 줄(긴 이름)은 공백으로 시작해 안 걸린다.
# id 는 커널이 15자 칸에 왼쪽으로 붙여 쓴다(「[Device         ]」). 뒤 공백은 떼어 낸다
_CARD_LINE = re.compile(r"^\s*(\d+) \[([^\]]*)\]: .*? - (.*?)\s*$")


@dataclass(frozen=True)
class Card:
    """/proc/asound/cards 의 카드 하나 (S15P31E111-218).

    usb 는 /proc/asound/cardN/usbbus 의 「버스/장치 번호」다. USB 카드가 아니거나 못 읽으면 None.
    같은 번호로 다시 붙은 카드를 가르는 데만 쓴다 (머리 「감시 스레드」 빨리 뺐다 꽂으면).
    """

    num: int
    id: str
    name: str
    usb: str | None = None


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


def parse_card_table(text: str) -> dict[int, Card]:
    """/proc/asound/cards 글을 {번호: Card} 로. 「--- no soundcards ---」 면 빈 사전이다. usb 는 안 채운다."""
    cards: dict[int, Card] = {}
    for line in text.splitlines():
        m = _CARD_LINE.match(line)
        if m:
            num = int(m.group(1))
            cards[num] = Card(num, m.group(2).strip(), m.group(3))
    return cards


def parse_cards(text: str) -> dict[int, str]:
    """/proc/asound/cards 글을 {번호: 카드 이름} 으로. 「--- no soundcards ---」 면 빈 사전이다."""
    return {num: card.name for num, card in parse_card_table(text).items()}


def pick_card(cards: dict[int, Card], hints: tuple[str, ...]) -> Card | None:
    """이름에 조각이 든 첫 카드. 없으면 None.

    audio_out._pick_output_device 와 같은 순서로 본다 — 조각을 앞엣것부터, 한 조각 안에서는 번호 순서로.
    PortAudio 목록이 ALSA 카드 번호 순서라 이렇게 해야 이어폰이 고른 카드와 감시하는 카드가 같다.
    """
    for hint in hints:
        needle = hint.lower()
        for num in sorted(cards):
            if needle in cards[num].name.lower():
                return cards[num]
    return None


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
        # -218 부터는 감시 스레드가 목록을 다시 읽는다. 그 전에 열거나, 감시가 없거나, 열린 스트림이 남아
        # 못 읽었을 때 이 줄이 나온다 (머리 「다시 꽂으면」)
        return (f"card{result.card} 가 없다. 같은 이름의 카드가 card{result.moved_to} 로 돌아왔는데 "
                f"PortAudio 목록은 card{result.card} 를 쥐고 있다 - 카드 감시가 목록을 다시 읽어야 열린다. "
                f"감시가 못 읽으면 백엔드를 다시 켜야 잡는다")
    return f"card{result.card} 가 없다 ({pa_name!r}). 카드가 빠졌다 - 다시 꽂으면 다음 열기에서 다시 본다"


# ---- PortAudio 목록 다시 읽기 (S15P31E111-218, 머리 「다시 꽂으면」) ----


class PortAudio:
    """프로세스에 하나(PORTAUDIO). 스트림을 만드는 일과 목록을 다시 읽는 일을 가르고, 열린 스트림 수를 센다.

    lock     스트림을 만들고 시작하는 동안(DeviceSink.open · DeviceSource.start), 목록을 보고 다시 읽는 동안 쥔다.
             ⚠️ 이 락을 쥔 채 다른 락을 잡지 않는다. 잠금 순서는 device_b 머리 「-218」 — 이것이 맨 안쪽이다
    streams  만든 뒤 아직 닫히지 않은 스트림 수. 닫다 막힌 스트림(abort 시간 초과)은 영영 안 내려간다 - 그러면
             다시 읽지 않는다. 그것이 맞다 (머리)
    """

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self._count_lock = threading.Lock()  # streams 만. 닫는 스레드(ear-abort)가 lock 을 안 기다리게 따로 둔다
        self._streams = 0

    @property
    def streams(self) -> int:
        return self._streams

    def opened(self) -> None:
        """스트림을 하나 만들었다. lock 안에서 부른다."""
        with self._count_lock:
            self._streams += 1

    def closed(self) -> None:
        """스트림 하나가 닫혔다 (close · abort 가 돌아온 뒤). 어느 스레드에서 불러도 된다."""
        with self._count_lock:
            self._streams = max(0, self._streams - 1)

    def knows(self, card: Card, *, capture: bool = False) -> bool:
        """지금 PortAudio 목록이 이 카드를 이 번호로 아나. sounddevice 를 아직 안 들였으면 참이다 - 들일 때 새로 읽는다.

        capture  참이면 그 카드의 **입력 쪽**(max_input_channels > 0)도 목록에 있어야 안다고 친다 (S15P31E111-241).
                 꽂은 직후에 읽은 목록에는 재생 쪽만 있을 수 있다. 그 목록으로 굳으면 마이크가 이름으로 못 찾는다
                 (11/13 ssafy-02: 꽂고 0.54초에 읽은 목록 → 이어폰은 열렸는데 「걸리는 입력 장치가 없다」가 9번)
        """
        sounddevice = sys.modules.get("sounddevice")
        if sounddevice is None:
            return True
        tail = re.compile(rf"\(hw:{card.num},\d+\)\s*$")
        with self.lock:
            try:
                devices = list(sounddevice.query_devices())
            except Exception:  # noqa: BLE001 - 다시 켜기가 터져 PortAudio 가 꺼져 있다 (reload 독스트링). 모르는 것으로 쳐야
                return False  # 다음 reload 가 켜기만 해 본다. 참으로 치면 꺼진 채 남는다
        found = [d for d in devices if d["name"].startswith(f"{card.name}: ") and tail.search(d["name"])]
        if capture:
            return any(d.get("max_input_channels", 0) > 0 for d in found)
        return bool(found)

    def reload(self) -> str | None:
        """열린 스트림이 0개면 목록을 다시 읽는다 (Pa_Terminate → Pa_Initialize). 못 했으면 그 까닭, 했으면 None.

        ⚠️ sounddevice 의 비공개 함수 둘(_terminate · _initialize)을 쓴다. 공개된 길이 없다 (sounddevice 0.5.6).
        ⚠️ _initialize 는 Pa_Initialize 동안 **프로세스의 표준 오류(fd 2)를 /dev/null 로 돌린다** (ALSA 가 쏟는 줄을
           덮으려고). 그 사이(파이에서 수십 ms 로 짐작, 안 쟀다) 다른 스레드가 쓰는 로그 줄은 사라진다.
        ⚠️ 끝내기(Pa_Terminate)만 되고 다시 켜기가 터지면 PortAudio 가 꺼진 채다. 다음에 부르면 끄지 않고 켜기만 한다.
        """
        sounddevice = sys.modules.get("sounddevice")
        if sounddevice is None:
            return None  # 아직 안 들였다. 들일 때 새로 읽는다
        with self.lock:
            if self._streams:
                return f"열린 스트림이 {self._streams}개 남아 있다"
            started = time.monotonic()
            if getattr(sounddevice, "_initialized", 1) > 0:
                sounddevice._terminate()
            sounddevice._initialize()
        _log.info("PortAudio 장치 목록을 다시 읽었다 (%.0fms)", (time.monotonic() - started) * 1000)
        return None


PORTAUDIO = PortAudio()


def holding_portaudio(method):
    """메서드를 PortAudio.lock 안에서 돌린다. DeviceSink.open · DeviceSource.start 에 단다.

    self._portaudio 를 본다 (시험이 따로 준다). 메서드 몸통을 통째로 감싸 들여쓰기를 안 바꾸려고 장식자로 둔다.
    """

    @functools.wraps(method)
    def run(self, *args, **kwargs):
        with self._portaudio.lock:
            return method(self, *args, **kwargs)

    return run


# ---- 감시 스레드 (S15P31E111-218, 머리 「감시 스레드」) ----


class ProcCards:
    """진짜 /proc/asound 를 읽는다. 시험은 같은 모양(read · usb · captures)의 가짜를 준다."""

    def read(self) -> str | None:
        return _read_cards_text()

    def usb(self, num: int) -> str | None:
        try:
            return (CARDS_PATH.parent / f"card{num}" / "usbbus").read_text(encoding="utf-8").strip() or None
        except OSError:
            return None

    def captures(self, num: int) -> bool:
        """그 카드에 입력(마이크) 쪽이 있나 - /proc/asound/cardN/pcm*c (S15P31E111-241). 못 읽으면 거짓.

        커널이 카드를 올릴 때 재생 · 입력 쪽을 같이 적는다 (ssafy-02: card2 에 pcm0c · pcm0p). PortAudio 목록이 입력 쪽을
        아직 못 봤는지를 이것과 견줘 안다 (PortAudio.knows capture). 재생만 하는 카드는 거짓이라 기다리지 않는다.
        """
        try:
            return any((CARDS_PATH.parent / f"card{num}").glob("pcm*c"))
        except OSError:
            return False


def _same(a: Card | None, b: Card | None) -> bool:
    """같은 카드인가. 버스 번호는 둘 다 읽었을 때만 견준다.

    ⚠️ 못 읽은 것(None)을 다른 값으로 치면 안 된다. 빠지는 중인 카드는 usbbus 가 빈 글이다
       (sound/usb/proc.c:36 chip->shutdown) - 그 한 번에 「빠짐 · 돌아옴」이 거짓으로 적히고 다음에 또 빠짐이 적힌다.
    """
    if a is None or b is None:
        return a is b
    if (a.num, a.id, a.name) != (b.num, b.id, b.name):
        return False
    return a.usb is None or b.usb is None or a.usb == b.usb


@dataclass(frozen=True)
class CardEvent:
    """빠짐(present 거짓) · 돌아옴(present 참) 하나.

    card    빠짐이면 빠진 카드, 돌아옴이면 돌아온 카드. 띄울 때부터 없었던 빠짐은 None 이다
    before  돌아옴이면 빠지기 전 카드. 띄울 때부터 없었으면 None
    gone_s  돌아옴이면 빠져 있던 시간 (초)
    """

    present: bool
    card: Card | None
    before: Card | None = None
    gone_s: float | None = None


class CardMonitor:
    """오디오 장치(USB 카드)가 빠지고 돌아오는 것을 POLL_S 마다 본다. 줄은 여기서 적고, 할 일은 on_event 가 한다.

    on_event  CardEvent 하나. **감시 스레드**에서 불린다. 터져도 감시는 이어 간다
    on_tick   읽을 때마다 한 번 (사건 뒤). 다시 열기 · 다시 읽기를 되풀이해 보는 자리다 (device_b._card_tick)
    poll()    한 번 읽고 견준다. 시험은 스레드 없이 이것을 부른다. /proc 을 볼 수 없으면 거짓
    wait      읽기 사이에 (멈춤 표, 간격 초) 로 불린다. 멈추라면 참. 기본은 그 표에서 간격만큼 잔다.
              시험은 실제 시간 대신 한 번씩 읽게 하는 것을 준다 - 바쁜 CI 에서 시간에 기댄 시험이 흔들렸다 (!137 1차)
    now       빠져 있던 시간을 재는 시계. 시험은 가짜를 준다
    """

    def __init__(
        self,
        hints: tuple[str, ...],
        on_event: Callable[[CardEvent], None],
        *,
        cards=None,
        on_tick: Callable[[], None] | None = None,
        now: Callable[[], float] = time.monotonic,
        period_s: float | None = None,
        name: str = "card-watch",
        wait: Callable[[threading.Event, float], bool] | None = None,
    ) -> None:
        self._hints = hints
        self._on_event = on_event
        self._on_tick = on_tick
        self._cards = cards if cards is not None else ProcCards()
        self._now = now
        self._period_s = period_s if period_s is not None else POLL_S  # 부를 때 읽는다 - 시험이 POLL_S 를 줄인다
        self._name = name
        self._card: Card | None = None  # 마지막으로 본 카드. 없으면 None
        self._first = True
        self._gone_at: float | None = None  # 빠진 때. 있으면 None
        self._lost: Card | None = None  # 빠지기 전 카드. 돌아옴 사건의 before 다. 띄울 때부터 없었으면 None
        self._read_at: float | None = None  # 마지막으로 읽은 때
        self._stop = threading.Event()
        self._wait = wait if wait is not None else (lambda stop, seconds: stop.wait(seconds))
        self._thread: threading.Thread | None = None
        self._fail_gate = LogGate()  # 「감시하다 예외」. 0.25초마다 쌓이지 않게

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name=self._name, daemon=True)
        self._thread.start()

    def stop(self, timeout: float) -> bool:
        """세운다. timeout 안에 끝났으면 참. 데몬이라 못 끝나도 프로세스는 끝난다."""
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is None or thread is threading.current_thread():
            return True
        thread.join(timeout)
        return not thread.is_alive()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                if not self.poll():
                    return
            except Exception:  # noqa: BLE001 - 한 번 터졌다고 감시를 멈추지 않는다
                if self._fail_gate.fail():
                    _log.exception("카드 감시가 예외를 냈다 - 이어 본다")
            # ⚠️ 읽을 때마다 **반드시** 여기서 잔다. 이 줄 말고 고리를 도는 길이 없다 - 카드가 없는 동안에도 같다
            if self._wait(self._stop, self._period_s):
                return

    def poll(self) -> bool:
        text = self._cards.read()
        if text is None:
            if self._first:
                self._first = False
                _log.info("카드 감시를 안 한다 - %s 가 없다 (윈도·WSL). 열 때 보는 확인도 「모름」이다", CARDS_PATH)
                return False
            # 처음에는 읽혔는데 지금 못 읽었다. 감시를 그치면 말없이 꺼진 채 남는다 - 적고 다음 읽기에서 다시 본다
            if self._fail_gate.fail():
                _log.warning("카드 감시가 %s 를 못 읽었다 - 다음 읽기에서 다시 본다", CARDS_PATH)
            return True
        card = pick_card(parse_card_table(text), self._hints)
        if card is not None:
            card = replace(card, usb=self._cards.usb(card.num))
        now = self._now()
        before, read_at, self._read_at = self._card, self._read_at, now
        if self._first:
            self._first = False
            self._card = card
            if card is None:
                self._gone_at = now
                _log.warning("오디오 장치가 없다 - 이름 조각 %r 에 걸리는 카드가 없다. 꽂으면 바로 잡는다", self._hints)
                self._tell(CardEvent(False, None))
            else:
                _log.info("카드 감시 시작: card=%d id=%s (%s)", card.num, card.id, card.name)
        elif _same(card, before):
            if card is not None and card.usb is not None:
                self._card = card  # 버스 번호를 못 읽었다가 읽었으면 그것을 쥔다
        else:
            self._card = card
            if before is not None:
                # 빠졌다. 같이 돌아와 있으면(번호 · 버스 번호가 바뀌었다) 읽는 사이에 뺐다 꽂은 것이다
                _log.info("오디오 장치 빠짐 card=%d id=%s", before.num, before.id)
                self._gone_at = read_at if card is not None else now
                self._lost = before
                self._tell(CardEvent(False, before))
            if card is not None:
                gone_s = now - self._gone_at if self._gone_at is not None else 0.0
                self._gone_at = None
                _log.info("오디오 장치 돌아옴 card=%d id=%s 빠져 있던 시간=%.1fs", card.num, card.id, gone_s)
                self._tell(CardEvent(True, card, self._lost, gone_s))
        if self._on_tick is not None:
            try:
                self._on_tick()
            except Exception:  # noqa: BLE001 - 위 _tell 과 같다
                if self._fail_gate.fail():
                    _log.exception("카드 감시의 되풀이 일이 예외를 냈다 - 이어 본다")
        return True

    def _tell(self, event: CardEvent) -> None:
        try:
            self._on_event(event)
        except Exception:  # noqa: BLE001 - 할 일이 터져도 감시는 이어 간다. 다음 사건은 다음 사건이다
            if self._fail_gate.fail():
                _log.exception("카드 사건을 처리하다 예외가 발생했다: %r", event)
