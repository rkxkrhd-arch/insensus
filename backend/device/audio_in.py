# audio_in.py: 마이크를 열고 닫고, 들어온 소리를 16kHz·모노·int16 블록으로 내놓는다 (S15P31E111-31)
#
# 돌려 보기 (실제 마이크. 3초 녹음해서 블록 수와 피크를 찍는다)
#   cd backend && ..\.venv\Scripts\python -m device.audio_in
#   cd backend && ..\.venv\Scripts\python -m device.audio_in --wav rec.wav   # 파일을 입력으로
#
#   ⚠️ 윈도에서 출력을 파일이나 파이프로 돌릴 때는 **-X utf8** 을 붙인다.
#      안 붙이면 장치 이름에 든 글자(ü · é · en dash 류)에서 UnicodeEncodeError 로 **멈춘다**.
#      붙이면 안 멈추고 글자도 그대로 나온다 (2026-11-03 윈도 파이썬 3.12.12 에서 쟀다).
#      예:  ..\.venv\Scripts\python -X utf8 -m device.audio_in --list > out.txt
#
# ⚠️ `python backend\device\audio_in.py` 로는 **안 돈다** (S15P31E111-143 부터 바뀌었다).
#    이 파일이 device.log_gate 를 import 하는데, 파일을 바로 주면 sys.path 머리가
#    backend\device\ 라 device 가 안 보인다. gpio_in.py · gpio_led.py 도 같은 자리에 있다.
#    ⚠️ 마이크·이어폰 실기는 **윈도 파이썬**으로 한다 — WSL 에서는 USB 오디오가 안 잡힌다.
#
# 두 가지만 한다.
#   AudioSource  소리가 어디서 오는가.  장치(DeviceSource) 와 파일(WavSource) 을 바꿔 끼운다
#   MicInput     언제 여는가.  "현재 발언자 = 나" 일 때만 열고 그 밖의 상태면 즉시 닫는다 (SRS F-07-R5)
#
# 둘을 나눈 이유는 바뀌는 이유가 다르기 때문이다 — 규칙은 발언권 명세가 바뀔 때,
# 소스는 장치가 바뀔 때. 사람이 마이크에 대고 말하지 않아도 회귀 테스트가 돌아야 해서
# 파일 쪽이 필요하다.
#
# 여기서 안 하는 것
#   분절·무음 판정(VAD)   AI 트랙 몫.  on_block 이 그 자리다 — 감싸서 붙이면 된다
#   무음 한도 신호         **닫혔다 (D-30): B 가 잰다.** 재는 자리는 device/silence.py 이고,
#                        여기 on_block 밖에서 돈다 - 블록이 끊겨도 돌아야 하기 때문이다.
#                        한도 값은 MicOpen.silence_limit_s 가 준다
#   contract/ 의 이름들    여기서는 안 받는다.  마이크 지시(MicOpen·MicClose)를 받아 이 어댑터를
#                        부르는 것은 device/device_b.py 다.  이 어댑터는 "열라면 연다"까지다
#
# 샘플레이트 — 나가는 것은 언제나 16kHz 다.  여는 값만 장치에 맞춘다 (S15P31E111-102)
#   모델 래퍼가 받는 값은 16kHz 하나뿐이고(model-wrapper.md 2절) on_block 으로 나가는 것도
#   그대로다.  바뀐 것은 **장치를 어떤 값으로 여는가** 뿐이다.
#
#   2026-10-27 파이의 USB 사운드카드(GeneralPlus)가 16kHz 를 거절했다.  카드가 펌웨어로
#   44100·48000 만 말한다(/proc/asound/card2/stream0).  노트북 내장 마이크는 받아 줘서
#   PC 에서는 안 걸렸다 — 코드가 맞았던 게 아니라 하드웨어가 달랐다.
#   그래서 DeviceSource 는 장치가 받는 값 중 16kHz 의 정수배를 골라 열고, 그 자리에서
#   내려 잡아 내보낸다.  16kHz 를 그냥 받는 장치면 고르는 자리에서 16kHz 가 잡혀
#   내려 잡기가 아예 안 끼어든다 (노트북이 그렇다).
#
#   ⚠️ 왜 설정이 아니라 코드인가.  ALSA 에 plug 이름을 하나 만들어 두면 PortAudio 가 그
#   이름을 장치 목록에 올리고 변환을 ALSA 가 대신 한다 — 파이에서 실제로 확인했다
#   (2026-10-27).  그쪽이 코드는 안 늘지만 단말마다 설정 파일을 깔아야 한다.  그래서
#   기본은 코드로 두었다.  설정을 깔기로 하면 그 이름을 device 로 주기만 하면 된다 —
#   16kHz 가 잡혀서 내려 잡기가 저절로 꺼진다.  둘 중 하나 때문에 이 파일을 다시 고치지 않는다.
#
#   ⚠️ RNNoise(48kHz 전용)를 쓰기로 하면 내려 잡기 바로 앞이 그 자리다.  파이에서는
#   어차피 48kHz 로 열고 있다.
#
# 왜 입력 장치도 이름으로 고르나
#   출력에서 먼저 걸렸다. 장치를 안 지목하면 PortAudio 기본 장치로 가는데, 단말의 기본
#   출력이 HDMI 여서 소리가 이어폰으로 안 갔다 (S15P31E111-147, 2026-10-31 실측).
#
#   ⚠️ **입력은 지금 안 틀린다.** 단말에서 녹음할 수 있는 장치가 USB 카드 하나뿐이라
#   안 지목해도 거기로 간다 — HDMI 에는 녹음 끝이 아예 없다 (2026-10-31 ssafy-03).
#   그래서 이것은 **드러난 결함이 아니라 잠복한 결함**이다. 입력이 둘이 되는 날
#   (USB 웹캠 마이크 같은 것) 조용히 엉뚱한 데서 녹음한다.
#
#   번호로는 못 잡는다. **부팅마다 바뀐다** — 출력 쪽에서 같은 카드가 하루는 1번,
#   다음 날은 다른 자리였다. 그래서 번호를 쥐지 않고 열 때마다 이름으로 다시 고른다.
#
# 블록이 왜 320프레임(20ms)인가
#   audio-frontend.md §7 이 20~30ms 를 권하고, §2 표의 WebRTC VAD 는 10·20·30ms 프레임만 받는다.
#   나중에 VAD 가 붙을 때 블록을 다시 쪼개지 않도록 처음부터 합법 프레임으로 낸다.
#   ⚠️ 320 은 **나가는** 블록이다.  48kHz 로 연 장치에서는 960프레임씩 받아 320프레임으로
#   줄여 내보낸다.  받는 쪽이 보는 것은 640바이트 하나다 — **들어오는 블록이 배수일 때**.
#   PortAudio 는 blocksize 를 정해 주면 늘 그 수만큼 주므로 장치 쪽은 늘 그렇다.
#   배수가 아닌 블록을 넣으면 320 과 321 이 섞여 나온다(표본율은 그래도 안 밀린다).
#
# 스레드 계약 — 이 파일에 락이 없는 이유
#   open() 과 close() 는 **한 스레드에서만** 부른다.  python-backend.md §3 이 "모든 이벤트를
#   asyncio 루프 하나로 모으고 상태 변경은 그 루프 안에서만" 으로 정해 두었고, 마이크 지시도
#   그 이벤트 중 하나다.  그래서 여러 스레드가 동시에 여닫는 경우를 막는 장치를 두지 않는다.
#
#   ⚠️ on_block 은 그 루프가 아니라 소스의 제 스레드에서 불린다 — 장치 쪽은 PortAudio,
#   파일 쪽은 여기서 띄운 스레드.  받는 쪽에서 loop.call_soon_threadsafe 로 루프에 넘긴다.
#   그 안에서 close() 를 부르면 안 된다(RuntimeError 로 알려 준다).  닫고 싶으면 루프에
#   넘겨서 루프가 close() 를 부른다.
#
#   뼈대(A-11)가 여러 스레드에서 여닫는 모양으로 정해지면 그때 맞춰 넣는다.  미리 넣었다가
#   네 차례의 리뷰를 그 장치의 버그로 보냈다(2026-10-21).

from __future__ import annotations

import logging
import math
import sys
import threading
import time
import wave
from array import array
from collections.abc import Callable
from operator import mul
from pathlib import Path
from typing import Protocol

from device import alsa_card
from device.alsa_card import CardWatch, holding_portaudio
from device.log_gate import LogGate

_log = logging.getLogger(__name__)

# model-wrapper.md 3절 Transcriber.feed(pcm) 이 받는 모양과 같다
SAMPLE_RATE = 16_000
CHANNELS = 1
SAMPLE_WIDTH = 2  # int16 리틀엔디언
BLOCK_FRAMES = 320  # 20ms
BLOCK_BYTES = BLOCK_FRAMES * CHANNELS * SAMPLE_WIDTH  # 640

# 장치를 열어 볼 값. 앞에서부터 받아 주는 첫 값으로 연다 — 적게 나를수록 좋으니 낮은 값부터다.
# 전부 16kHz 의 정수배라 내려 잡기가 "factor 개마다 하나" 로 끝난다.
# 44100 이 여기 없는 이유: 16000 과의 비가 441:160 이라 정수배 솎음으로 안 된다.
CAPTURE_RATES = (16_000, 32_000, 48_000)

# 장치가 정수배를 하나도 안 받을 때, 그럼 무엇은 받는지 적어 주려고 훑는 값
_PROBE_RATES = (16_000, 22_050, 24_000, 32_000, 44_100, 48_000)

_TAP_SHIFT = 15  # 계수를 정수로 들고 다니려고 2^15 를 곱해 둔다
_TAP_COUNT = 31  # 길수록 전환이 가파르고 그만큼 느리다 (파이 실측 31탭 = 블록당 0.76ms)

# array("h") 는 기계 바이트 순서다. 우리 계약은 리틀엔디언이라 다른 기계에서는 뒤집어 준다.
# 파이도 PC 도 리틀엔디언이라 지금은 둘 다 거짓이지만, 조용히 틀리는 쪽으로 두지 않는다.
_NEEDS_SWAP = sys.byteorder != "little"

OnBlock = Callable[[bytes], None]


class AudioFormatError(ValueError):
    """16kHz·모노·int16 이 아닌 입력."""


class CardGoneError(AudioFormatError):
    """고른 장치의 ALSA 카드가 없다 (S15P31E111-200). 열기 전에 PortAudio 밖에서 보고 낸다.

    AudioFormatError 를 잇는다 — 카드가 없을 때 지금까지 올라가던 예외와 같은 갈래로 받게 한다.
    """


class MicContractError(RuntimeError):
    """MicInput 을 쓰는 쪽이 스레드 계약을 어겼다.

    소비자(on_block)에서 난 예외와 구분하려고 따로 둔다. 소비자 예외는 블록 하나를 버리고
    넘어가지만, 이것은 부르는 쪽을 고쳐야 하는 일이라 삼키지 않고 그대로 올린다.
    """


class AudioSource(Protocol):
    """소리가 오는 곳. start 하면 블록을 밀어 넣기 시작하고 stop 하면 멎는다."""

    def start(self, on_block: OnBlock) -> None: ...

    def stop(self) -> None: ...


def _lowpass_taps(factor: int, length: int = _TAP_COUNT) -> tuple[int, ...]:
    """내려 잡기 전에 거는 저역통과. 창 씌운 sinc 를 정수 계수로 만든다.

    그냥 factor 개마다 하나씩 집으면 8kHz 위에 있던 소리가 접혀 내려와(에일리어싱)
    **없던 소리가 생긴다.** 사람 말소리는 그 위가 약해서 귀로는 잘 모르지만 ASR 은 듣는다.
    단말에 numpy 가 없어서(backend/requirements.lock.txt 에 cffi·paho-mqtt·sounddevice 뿐)
    직접 만든다. 계수가 좌우 대칭이라 되감지 않고 그대로 곱해도 된다.

    ⚠️ **31탭이 "8kHz 위를 버린다"는 말은 과장이다.** 계수에서 직접 잰 응답은 이렇다.

        5500Hz  -0.07 dB      7000Hz  -1.90 dB      9000Hz  -14.2 dB
        6500Hz  -0.86 dB      8000Hz  -6.05 dB     10000Hz  -29.6 dB · 12000Hz -62 dB

    9kHz 짜리는 7kHz 자리로 -14 dB 만 깎인 채 접혀 내려온다. 31탭으로는 말소리 위쪽을
    살리면서 그 위를 더 죽이는 것이 동시에 안 된다 — 전환 구간이 5kHz 쯤 되기 때문이다.
    탭을 63 으로 늘리면 둘 다 좋아지지만(7000Hz -0.25 · 9000Hz -31) 블록당 0.76ms 가
    두 배가 된다. **31 로 두는 근거**는 정답 아는 소리(ko.wav)에 잡음을 섞어 24판을 돌린
    것이다 (2026-10-27, TestProject 2026-10-27/asr_확인/거친소리에서_견준다.py).

        넓은 잡음 6dB    거르지 않고 솎기만 한 길만 틀렸다 — 거르는 일이 값을 한다
        그 밖의 23판     31탭 · 63탭 · ai 리샘플 · 그냥 솎기가 전부 같았다
        밑진 판          0 / 24.  거르는 일이 말소리를 깎아서 손해 본 판은 없었다

    ⚠️ 잡음은 사람이 섞은 것이고 녹음은 한 토막이다. 실제 광대역 마이크가 오면 다시 본다.
    """
    half = (length - 1) / 2
    cutoff = 0.5 / factor  # 샘플레이트 대비. 48000→16000 이면 1/6, 곧 8kHz
    taps = []
    for i in range(length):
        x = i - half
        h = 2 * cutoff if x == 0 else math.sin(2 * math.pi * cutoff * x) / (math.pi * x)
        taps.append(h * (0.54 - 0.46 * math.cos(2 * math.pi * i / (length - 1))))  # 해밍 창
    scale = (1 << _TAP_SHIFT) / sum(taps)
    ints = [round(t * scale) for t in taps]
    # 반올림이 쌓여 합이 2^15 에서 한둘 어긋난다. 가운데 계수로 맞춰 둔다 — 합이 딱 맞아야
    # 세기가 안 변한다(같은 소리가 조금 커지거나 작아지지 않는다).
    ints[length // 2] += (1 << _TAP_SHIFT) - sum(ints)
    return tuple(ints)


class _Decimator:
    """정수배로 내려 잡는다. 블록 사이에 꼬리를 들고 있어야 이음매가 안 튄다.

    ⚠️ 꼬리를 안 들고 블록마다 따로 거르면 20ms 마다 한 번씩 이음매가 생긴다 — 초당 50번이면
    사람 귀에 윙윙거림이고 ASR 에는 없던 소리다. 그래서 상태가 있고, 그래서 **하나의 개방
    구간에 하나씩** 만든다 (다시 열면 새것이다).
    """

    def __init__(self, factor: int) -> None:
        self._factor = factor
        self._taps = _lowpass_taps(factor)
        # ⚠️ 꼬리를 0 으로 채우고 시작하면 안 된다. 들어오는 소리에 직류가 얹혀 오면
        # (파이의 USB 카드는 +79) 첫 출력 여섯 개가 0 에서 그 값까지 기어올라, **여는
        # 자리마다 계단이 하나** 생긴다 — 바닥 잡음보다 24dB 크다 (실측 2026-10-27
        # ssafy-03: 바닥 -76dBFS, 계단 -52dBFS). 소리가 아니라 이 코드가 만든 것이고,
        # 마이크는 발언마다 여닫으므로 매번 붙는다. 그래서 첫 블록을 보고 채운다 (feed).
        self._tail: list[int] | None = None
        self._next = len(self._taps) - 1  # 다음 샘플이 쓸 자리 (꼬리까지 붙인 버퍼 기준)

    def feed(self, pcm: bytes) -> bytes:
        src = array("h")
        src.frombytes(pcm)
        if _NEEDS_SWAP:
            src.byteswap()
        tail = self._tail
        if tail is None:
            # 첫 블록이다. 빈 블록이면 아직 정할 수 없으니 다음 블록으로 미룬다.
            if not src:
                return b""
            # ⚠️ 첫 **샘플** 로 채우면 안 된다. 장치가 스트림 맨 앞에 0 을 하나 끼워 보낼
            # 때가 있다 — 12판 중 3판, 언제나 한 개였다 (실측 2026-10-27 ssafy-03).
            # 그 판에서는 0 으로 채우는 셈이 되어 계단이 그대로 남는다. 블록 평균은 960개
            # 중 하나가 0 이어도 거의 안 움직이고(+79.5 → +78.9), 0 을 중심으로 흔들리는
            # 소리에서는 어차피 0 이라 여기서 하는 일이 없다.
            tail = [round(sum(src) / len(src))] * (len(self._taps) - 1)
        buf = tail + src.tolist()
        taps = self._taps
        n = len(taps)
        out = array("h")
        # 나가는 샘플 하나마다 들어온 것 factor 개를 먹는다.
        # ⚠️ 다음에 쓸 자리를 들고 넘어간다. 매번 꼬리 끝에서 새로 시작하면, 블록이
        # factor 의 배수가 아닐 때 자리가 조금씩 앞으로 밀린다 — 960 대신 961 을 주면
        # 320 이 아니라 321 개가 나와서(642바이트) 표본율이 slowly 올라간다.
        i = self._next
        while i < len(buf):
            v = sum(map(mul, taps, buf[i - n + 1 : i + 1])) >> _TAP_SHIFT
            out.append(32767 if v > 32767 else -32768 if v < -32768 else v)
            i += self._factor
        self._tail = buf[-(n - 1) :]
        # 다음 버퍼에서는 앞이 len(src) 만큼 잘려 나간다. 그만큼 빼서 자리를 옮겨 둔다.
        self._next = i - (len(buf) - (n - 1))
        if _NEEDS_SWAP:
            out.byteswap()
        return out.tobytes()


# 입력 장치를 알아보는 이름 조각. 소문자로 비교하고, **앞엣것부터** 본다.
# 파이의 USB 사운드카드는 PortAudio 에 'USB Audio Device: - (hw:2,0)' 으로 뜬다.
# ⚠️ audio_out.py 의 OUTPUT_NAME_HINTS 와 일부러 따로 둔다. 입력과 출력은 목록이 다르고,
# 한쪽만 다른 카드를 써야 할 수 있다. 두 파일이 서로를 import 하게 만들지 않는다.
#
# ⚠️ 왜 하나가 아니라 둘인가 — 좁은 이름이 먼저다
#   ALSA 에서 USB 오디오 장치는 PCM 이름이 대개 'USB Audio' 라, 헤드셋이나 웹캠도
#   'Jabra EVOLVE 20 MS: USB Audio (hw:1,0)' 꼴로 뜬다. 넓은 조각 하나만 보면 그쪽이
#   먼저 걸리는데 **경고도 없고 깃발도 안 선다** — 조용히 틀리는 쪽이다
#   (MR !66 리뷰 2026-10-31, 김상해님). 마이크는 더 그렇다. 헤드셋에는 마이크가 달려 있어
#   **소리가 들어오기까지 한다** — 빈 입력이면 금방 알아챌 것을, 엉뚱한 마이크는 안 띈다.
#   ⚠️ 넓은 쪽을 **버리지는 않는다.** 같은 카드가 윈도에서 어떤 이름으로 뜨는지 아직 못 봤다.
#   ⚠️ 넓은 조각에 **둘 이상** 걸리는 경우는 그대로 남는다. 그때는 앞엣것을 연다.
INPUT_NAME_HINTS = ("usb audio device", "usb audio")


def _pick_input_device(sounddevice, hints: tuple[str, ...] | None = None) -> int | None:
    """이름에 조각이 든 첫 입력 장치의 번호. 없으면 None.

    조각이 여럿이면 **앞엣것부터** 본다. 앞엣것에 하나라도 걸리면 뒤는 안 본다 —
    좁은 이름이 걸리는데 넓은 이름으로 내려가면 좁게 적은 뜻이 없다.

    ⚠️ **다시 고르는 값은 공짜다** — 파이에서 중앙값 0.03ms (2026-10-31 ssafy-03, 30회.
    목록 훑기 0.02 + 이름·호스트 API 읽기 0.01). PortAudio 는 열 때 한 번 훑고
    (`import sounddevice` 가 39ms) 그 뒤로는 캐시를 준다.

    ⚠️ **캐시라서, 프로세스가 도는 중에 꽂은 카드는 안 보일 수 있다. 안 쟀다.**
    여기서 막는 것은 「다시 켜면 번호가 바뀐다」 쪽이고 그건 쟀다 (10/30 에 1번이던
    USB 카드가 10/31 에는 다른 자리였다). 도는 중의 핫플러그까지 따라가려면
    sounddevice 의 _terminate/_initialize 로 다시 훑게 해야 한다 — 여기서 안 한다.

    ⚠️ hints 기본값을 `= INPUT_NAME_HINTS` 로 적으면 안 된다. 파이썬은 기본 인자를
    **함수를 정의할 때 한 번** 묶으므로, 나중에 INPUT_NAME_HINTS 를 바꿔도 안 먹는다.
    """
    # 목록은 한 번만 읽는다. 조각마다 다시 읽으면 조각 수만큼 값이 붙고, 읽는 사이에
    # 목록이 바뀌면 **조각마다 다른 목록**을 보게 된다.
    devices = list(sounddevice.query_devices())
    for hint in INPUT_NAME_HINTS if hints is None else hints:
        # ⚠️ 조각도 소문자로 내린다. 안 내리면 "USB Audio" 처럼 대문자가 든 조각이 **아무것도
        # 안 걸려서** 조용히 기본 장치로 떨어진다 — 이 함수가 막으려는 바로 그 일이다.
        needle = hint.lower()
        for i, d in enumerate(devices):
            if d["max_input_channels"] > 0 and needle in d["name"].lower():
                return i
    return None


def _acceptable_rates(sounddevice, device):
    """장치가 받아 준다는 값을 16kHz 의 정수배만, 낮은 값부터 하나씩 내놓는다.

    ⚠️ **게으르다.** 첫 값으로 열리면 나머지는 물어보지도 않는다 — 고르는 자리가 파이에서
    62ms 를 먹고(실측 2026-10-27 ssafy-03) 마이크는 발언마다 여닫는다.

    ⚠️ **하나만 고르지 않고 하나씩 내놓는 이유.** 「받는다」고 말해 놓고 정작 못 여는 장치가
    있다. check_input_settings 는 블록 크기를 안 보기 때문이다 — ALSA 최소 기간이 320프레임
    보다 큰 카드는 16000 을 받는다고 해 놓고 blocksize=320 으로 열 때 예외가 난다. 그때 48000 은
    960프레임이라 열렸을 수 있는데, 하나만 골라 두면 거기까지 못 간다.
    그래서 부르는 쪽이 실제로 열어 보고 안 되면 다음 값으로 넘어간다.
    S15P31E111-102 가 푸는 문제와 같은 종류다 — 장치가 제 말을 어긴다.
    """

    last_error: list[BaseException] = []

    def accepts(rate: int) -> bool:
        try:
            sounddevice.check_input_settings(
                device=device, samplerate=rate, channels=CHANNELS, dtype="int16"
            )
        except Exception as e:  # noqa: BLE001 - 어느 이유든 "이 값으로는 못 연다"로 친다
            last_error[:] = [e]
            return False
        return True

    yielded = False
    for rate in CAPTURE_RATES:
        if accepts(rate):
            yielded = True
            yield rate
    if yielded:
        return
    accepted = [r for r in _PROBE_RATES if accepts(r)]
    if not accepted:
        # ⚠️ 하나도 안 받으면 레이트 문제가 아닐 공산이 크다 — 이름을 잘못 줬거나, 안 꽂혀
        # 있거나, 남이 쥐고 있거나. 그때 「정수배를 안 받는다」고 말하면 ALSA 설정을 뒤지게
        # 된다. 밑에서 올라온 말을 그대로 붙여 준다.
        raise AudioFormatError(
            "이 장치는 어떤 표본율로도 안 열린다. 표본율이 아니라 장치를 봐야 한다 "
            "(이름이 맞는가 · 꽂혀 있는가 · 다른 프로그램이 쥐고 있는가). "
            f"마지막으로 돌아온 말: {last_error[0] if last_error else '없음'}"
        ) from (last_error[0] if last_error else None)
    raise AudioFormatError(
        f"이 장치는 {SAMPLE_RATE}Hz 의 정수배를 하나도 받지 않는다. "
        f"받는 값: {accepted}. "
        "ALSA 에 plug 이름을 만들어(type plug) 그 이름을 device 로 주면 변환을 ALSA 가 한다."
    )


def _check_format(w: wave.Wave_read) -> None:
    got = (w.getframerate(), w.getnchannels(), w.getsampwidth())
    want = (SAMPLE_RATE, CHANNELS, SAMPLE_WIDTH)
    if got != want:
        raise AudioFormatError(
            f"16000Hz·1채널·16비트여야 한다. "
            f"받은 것: {got[0]}Hz·{got[1]}채널·{got[2] * 8}비트"
        )


class _Playback:
    """한 번의 재생. 파일·스레드·신호를 이 실행만 들고 있다.

    ⚠️ 이것을 인스턴스가 하나씩 들고 있으면 안 된다. `stop()` 의 join 은 1초에 끊기므로
    느린 소비자 앞에서는 **옛 스레드가 살아 있는 채로** stop 이 끝난다. 신호를 공유하면
    바로 이어진 `start()` 가 그 신호를 끄면서 **옛 스레드까지 되살린다** —
    읽는 스레드가 둘이 되어 같은 `on_block` 에 두 줄기가 들어간다 (MR !21 리뷰, 2026-10-22).
    """

    __slots__ = ("wav", "thread", "stop", "done")

    def __init__(self, wav: wave.Wave_read) -> None:
        self.wav = wav
        self.thread: threading.Thread | None = None
        self.stop = threading.Event()
        self.done = threading.Event()


class WavSource:
    """WAV 파일에서 읽는다. 사람 목소리 없이 회귀 테스트를 돌리기 위한 입력.

    장치 쪽과 똑같이 다른 스레드에서 밀어 넣는다. 그래야 받는 코드가 둘을 구분하지 않는다.
    realtime=True 면 실제 속도로 흘린다(사람이 들어 볼 때). 블록마다 고정으로 쉬는 것이
    아니라 시작 시각 기준 마감까지만 쉰다 — 고정으로 쉬면 on_block 에 걸린 시간이 쌓인다.
    """

    def __init__(self, path: str | Path, *, realtime: bool = False) -> None:
        self._path = Path(path)
        self._realtime = realtime
        self._play: _Playback | None = None

    def start(self, on_block: OnBlock) -> None:
        play = self._play
        # "돌고 있다" 는 멈추라고 한 적이 없고 아직 살아 있을 때다. 멈추라고 한 실행은
        # 아직 안 죽었어도 끝난 것으로 본다 — 자기 신호를 보고 곧 나간다.
        if (
            play is not None
            and not play.stop.is_set()
            and play.thread is not None
            and play.thread.is_alive()
        ):
            return
        # 형식 확인은 여기서 한다. 스레드 안에서 예외가 나면 부르는 쪽이 못 본다.
        w = wave.open(str(self._path), "rb")
        try:
            _check_format(w)
        except AudioFormatError:
            w.close()
            raise
        play = _Playback(w)
        play.thread = threading.Thread(
            target=self._run, args=(play, on_block), name="wav-source", daemon=True
        )
        self._play = play
        play.thread.start()

    def stop(self) -> None:
        play = self._play
        if play is None:
            return
        play.stop.set()
        if play.thread is not None and play.thread is not threading.current_thread():
            play.thread.join(timeout=1.0)
        # 파일은 여기서 안 닫는다. join 이 시간 초과했을 수 있고, 그러면 아직 읽고 있는
        # 스레드의 파일을 닫는 셈이 된다. 읽는 쪽이 끝나면서 스스로 닫는다(_run 의 finally).

    def wait(self, timeout: float | None = None) -> bool:
        """읽는 스레드가 끝날 때까지 기다린다. 장치 소스에는 없다 — 끝이 없기 때문이다.

        끝났다는 것이지 끝까지 읽었다는 뜻은 아니다. stop() 으로 끊겼을 수도 있다.
        """
        play = self._play
        if play is None:
            return True
        return play.done.wait(timeout)

    def _run(self, play: _Playback, on_block: OnBlock) -> None:
        started = time.monotonic()
        sent = 0
        try:
            while not play.stop.is_set():
                raw = play.wav.readframes(BLOCK_FRAMES)
                if not raw:
                    break
                if len(raw) < BLOCK_BYTES:
                    # 마지막 자투리는 무음으로 채운다. 길이가 다른 블록을 ASR 에 주지 않는다.
                    raw += b"\x00" * (BLOCK_BYTES - len(raw))
                if play.stop.is_set():
                    # 읽는 사이에 멈추라는 지시가 왔다. 이 블록은 안 넘긴다.
                    break
                on_block(raw)
                sent += 1
                if self._realtime:
                    # 처리 시간을 빼고 기다린다. 블록마다 고정 20ms 를 쉬면 on_block 에 걸린
                    # 시간이 그대로 쌓여, 10초짜리 파일이 11초가 된다.
                    delay = started + sent * BLOCK_FRAMES / SAMPLE_RATE - time.monotonic()
                    if delay > 0:
                        play.stop.wait(delay)
        finally:
            # 이 실행의 것만 건드린다. 남의 실행 상태를 지우면 새 재생이 끝난 것으로 보인다.
            play.wav.close()
            play.done.set()


class DeviceSource:
    """실제 마이크. sounddevice(PortAudio).

    device 를 안 주면 **USB 사운드카드를 이름으로 찾아서** 연다 (카드 번호는 부팅 순서에
    따라 바뀐다). 못 찾으면 PortAudio 기본 입력 장치로 열되 경고를 남긴다.
    **고른 장치는 device_name 으로 본다. 여는 데 실패해도 남는다** — 그때는
    「무엇을 열다 예외가 났나」가 제일 궁금하기 때문이다.

    16kHz 를 안 받는 장치면 정수배로 열어서 내려 잡는다. 어느 값으로 열었는지는 start()
    뒤에 capture_rate 로 본다. capture_rate= 를 직접 주면 고르는 자리를 건너뛴다 (실측용).
    """

    def __init__(
        self, device: int | str | None = None, *, capture_rate: int | None = None,
        portaudio: alsa_card.PortAudio | None = None,
    ) -> None:
        if capture_rate is not None and (
            capture_rate < SAMPLE_RATE or capture_rate % SAMPLE_RATE
        ):
            raise AudioFormatError(
                f"여는 값은 {SAMPLE_RATE}Hz 의 정수배여야 한다. 받은 것: {capture_rate}Hz"
            )
        self._device = device
        # 스트림을 만드는 동안 쥐는 락과 열린 스트림 수 (S15P31E111-218, alsa_card.py 「다시 꽂으면」). 시험이 따로 준다
        self._portaudio = portaudio if portaudio is not None else alsa_card.PORTAUDIO
        self.device_name: str | None = None  # 열려고 고른 장치. start() 가 채운다
        # ⚠️ 이름으로 못 찾아 **기본 장치로 떨어졌나.** 부르는 쪽(LED·상태)이 이 값을 보고
        # 사람에게 알릴 수 있게 내놓는다 — 로그 한 줄은 회의 중에 아무도 안 본다.
        self.fell_back_to_default = False
        # ⚠️ 「USB 입력이 없다」를 누르는 LogGate. start() 는 **발화마다** 불린다
        # (MicInput.open — 아래 「한 번 고른 값은 기억한다」 주석과 같은 자리다).
        # 안 누르면 USB 카드가 빠진 채로 회의가 도는 동안 발화 한 번에 한 줄씩 쌓인다.
        self._device_gate = LogGate()
        # 고른 장치의 ALSA 카드가 아직 꽂혀 있나 (S15P31E111-200). 빠짐·돌아옴을 한 줄씩 적는다
        self._card_watch = CardWatch("마이크")
        self._wanted_rate = capture_rate
        self._stream = None
        self._overflow_mark = 0
        self._warning_mark = 0
        self.capture_rate: int | None = None  # 실제로 연 값. 한 번도 안 열었으면 None
        self.input_overflows = 0  # PortAudio 가 버린 입력 횟수 (누적)
        self.callback_warnings = 0  # 유실 말고 다른 이상까지 포함한 횟수 (누적)

    @holding_portaudio  # 감시 스레드가 PortAudio 목록을 다시 읽는 일과 겹치지 않게 (S15P31E111-218). 작업 스레드가 부른다
    def start(self, on_block: OnBlock) -> None:
        if self._stream is not None:
            return
        # ⚠️ import 를 여기서 하는 이유: 모듈 맨 위에 두면 libportaudio2 가 없는 곳에서
        # 이 파일 자체가 안 열린다. 그러면 WavSource 만 쓰는 테스트까지 같이 죽는다.
        import sounddevice

        # 열 때마다 다시 고른다. 번호를 쥐고 있으면 다음 부팅에 딴 카드를 가리킨다.
        # ⚠️ **한 번 골라서 두 군데에 같이 넘긴다** — 값을 재는 _acceptable_rates 와
        # 실제로 여는 RawInputStream 이 서로 다른 카드를 보면, 이 카드가 받는다고 한 값으로
        # 저 카드를 여는 꼴이 된다.
        device = self._device
        self.fell_back_to_default = False
        if device is None:
            pick_error: Exception | None = None
            try:
                device = _pick_input_device(sounddevice)
            except Exception as exc:  # noqa: BLE001 - 고르다 터져도 "못 찾았다"로 친다
                # 핫플러그 직후처럼 목록을 읽는 중에 PortAudio 가 예외를 일으키는 때가 있다.
                # 부르는 쪽은 「못 찾으면 기본으로 떨어진다」만 알면 된다.
                device = None
                # ⚠️ 그래도 **로그에서는 가른다.** 난 예외를 「장치가 없다」로만 적으면
                # 카드도 케이블도 멀쩡한데 거기부터 뽑아 보게 된다
                # (MR !66 리뷰 2026-10-31, 김상해님).
                pick_error = exc
            if device is None:
                self.fell_back_to_default = True
                # 장애는 하나다 — 터져서든 없어서든 **기본 장치로 떨어진 것** 하나.
                # 그래서 fail() 은 한 번만 부르고, 적는 줄만 가른다.
                if self._device_gate.fail():
                    if pick_error is not None:
                        _log.warning(
                            "입력 장치 목록을 읽다 예외가 났다. 기본 입력 장치로 연다 "
                            "- 단말이면 USB 사운드카드가 아닐 수 있다",
                            exc_info=pick_error,
                        )
                    else:
                        _log.warning(
                            "이름 조각 %r 에 걸리는 입력 장치가 없다. 기본 입력 장치로 연다 "
                            "- 단말이면 USB 사운드카드가 아닐 수 있다",
                            INPUT_NAME_HINTS,
                        )
            # ⚠️ ok() 가 아니라 clear() 다. ok() 는 settle_s(10초) 동안 **이어서** 멀쩡해야
            # 구간을 닫는데, 그 값은 **1초 watchdog** 을 전제로 고른 것이다. start() 는
            # watchdog 이 아니라 **발화마다** 불려서, 10초가 차는 때가 다음 발화로 밀린다.
            # 그 사이에 다시 빠지면 같은 구간의 2번째로 세어져 1·10·100 에 안 걸리고
            # **통째로 눌린다** (MR !66 리뷰 2026-10-31, 김상해님).
            # 여기는 「이름으로 찾았다」 한 번이 결론인 자리라 clear() 쪽이다 (log_gate.clear 독스트링).
            elif self._device_gate.clear():
                _log.info("이름 조각 %r 에 걸리는 입력 장치를 다시 찾았다", INPUT_NAME_HINTS)
        # ⚠️ 호스트 API 도 같이 담는다. 윈도에서는 **같은 카드가 MME·DirectSound·WASAPI·
        # WDM-KS 로 여러 번 뜨고 이름이 똑같다.** 이름만 적어 두면 어느 길로 열렸는지 모른다 —
        # 이 파일 --device 도움말에 적힌 「MME 사운드 매퍼가 무음을 줬다」가 그 자리다.
        # 여기서는 적어 두기만 한다. 어느 길을 **고를지**는 이 티켓에서 안 정한다.
        pa_name = None  # PortAudio 가 쥔 이름. 카드 확인에 쓴다 (아래)
        try:
            probe = sounddevice.default.device[0] if device is None else device
            info = sounddevice.query_devices(probe, "input")
            pa_name = info["name"]
            api = sounddevice.query_hostapis(info["hostapi"])["name"]
            self.device_name = f"{info['name']} ({api})"
        except Exception:  # 이름은 보여 주기용이다. 못 읽었다고 여는 것을 막지 않는다
            self.device_name = None

        # ⚠️ 카드가 빠졌으면 **PortAudio 를 부르기 전에** 끝낸다 (S15P31E111-200).
        #    PortAudio 목록은 Pa_Initialize 때 읽은 것이라 빠진 카드의 hw:2,0 이 남는다. 그 자리를
        #    열면 C assert 로 프로세스가 죽는다 (2026-11-09 ssafy-01). 값을 묻는 것(_acceptable_rates)도
        #    PortAudio 가 ALSA 를 여는 일이라 그 앞에서 본다. 확인 방법·틈은 alsa_card.py 머리 주석.
        #    예외는 CardGoneError(AudioFormatError 를 잇는다)다 — device_b._open_mic 이 device_fault 로 알린다.
        def ensure_card() -> None:
            reason = self._card_watch.check(pa_name)
            if reason is not None:
                raise CardGoneError(f"마이크 카드가 없다: {reason}")

        ensure_card()

        # 한 번 고른 값은 기억한다. 고르는 자리가 파이에서 62ms 를 먹는데(16000·32000 을
        # 거절당하고 48000 에서 멎는다) 마이크는 발언마다 여닫으므로 그게 매번 붙는다.
        # 실측 2026-10-27 ssafy-03: 고르면서 열면 102ms, 기억한 값으로 열면 38ms.
        # ⚠️ 그 뒤로 **장치를 이름으로 고르는 일이 이 길에 붙었다**(S15P31E111-147).
        # 그 값은 중앙값 0.03ms 다 (2026-10-31 ssafy-03). 38ms 에 견주면 묻힌다 —
        # 자세한 것은 _pick_input_device 독스트링.
        def try_open(rate: int):
            """그 값으로 열어서 돌리기까지 한다. 못 하면 연 것을 닫고 올린다."""
            factor = rate // SAMPLE_RATE
            # 이 개방 구간만 쓰는 것이다. 꼬리를 들고 있어서 다시 열면 새것이어야 한다.
            decimate = _Decimator(factor).feed if factor > 1 else None

            def callback(indata, frames, time_info, status) -> None:
                if status:
                    # ⚠️ 콜백 안에서는 세기만 한다. 여기서 로그를 쓰면 그 I/O 가 콜백을 늦춰
                    # 유실이 더 나고, 그 유실이 다시 로그를 부른다. 로그는 stop() 에서 한 번에.
                    self.callback_warnings += 1
                    if status.input_overflow:
                        self.input_overflows += 1
                # indata 는 PortAudio 가 돌려 쓰는 버퍼다. bytes() 로 복사해서 넘겨야 한다.
                pcm = bytes(indata)
                # ⚠️ 내려 잡기가 PortAudio 콜백 안에서 돈다. 블록 하나에 0.76ms, 20ms 예산의
                # 3.8% 다 (실측 2026-10-27 ssafy-03, 31탭·200회 중앙값. 최대 0.81ms.
                # 말소리 세기 ±20000 을 넣고 잰 것 — 조용한 소리만 넣으면 0.71 로 낮게 나온다).
                # on_block(ASR 래퍼)이 이미 이 스레드에서 돌므로 자리는 같다.
                on_block(decimate(pcm) if decimate is not None else pcm)

            # 처음 여는 회차는 값을 묻는 데 파이에서 62ms 가 든다. 그 사이에 빠졌을 수 있어 한 번 더 본다.
            # ⚠️ 이 줄과 스트림 생성 사이의 틈은 남는다 (alsa_card.py 「막지 못하는 것」).
            ensure_card()
            stream = sounddevice.RawInputStream(
                samplerate=rate,
                channels=CHANNELS,
                dtype="int16",
                blocksize=BLOCK_FRAMES * factor,
                device=device,
                callback=callback,
            )
            self._portaudio.opened()  # 닫힐 때까지 PortAudio 목록을 다시 읽지 않는다 (alsa_card.py 「다시 꽂으면」)
            try:
                stream.start()
            except BaseException:
                # 연 것을 닫는다. 여기서 객체를 남기면 다음 open 이 "이미 열려 있다"고 보고
                # 그냥 돌아가, 마이크가 열린 줄 알면서 소리가 안 들어온다.
                stream.close()
                self._portaudio.closed()
                raise
            return stream, factor

        remembered = self.capture_rate

        def candidates():
            """열어 볼 값을 차례로 내놓는다."""
            if self._wanted_rate is not None:
                # 사람이 준 값이다. 말없이 다른 값으로 바꾸지 않는다 — 실측용이라 어느
                # 값으로 열렸는지가 결과의 전제다.
                yield self._wanted_rate
                return
            seen = set()
            if remembered is not None:
                # 기억한 값부터. 고르는 자리(파이에서 62ms)를 건너뛴다.
                seen.add(remembered)
                yield remembered
            for rate in _acceptable_rates(sounddevice, device):
                if rate not in seen:
                    yield rate

        self._overflow_mark = self.input_overflows
        self._warning_mark = self.callback_warnings
        # 장치가 바뀌었을 수 있다(뽑았다 다시 꽂으면 다른 카드일 수 있다). 먼저 지워서,
        # 못 열고 나가면 기억이 안 남게 한다 — 한 번 틀린 값에 갇히지 않는다.
        self.capture_rate = None
        last_error: Exception | None = None
        for rate in candidates():
            try:
                stream, factor = try_open(rate)
            except CardGoneError:
                # ⚠️ 다음 값으로 넘어가지 않는다. 넘어가면 다음 값을 묻느라 빠진 카드에 PortAudio 를 또 부른다
                raise
            except Exception as e:  # noqa: BLE001 - 어느 이유든 "이 값으로는 못 연다"로 친다
                # ⚠️ Exception 까지만 잡는다. BaseException 으로 잡으면 여는 중에 누른
                # Ctrl-C 가 다음 값으로 열리면서 조용히 사라진다.
                _log.info("%dHz 로는 못 열었다: %s", rate, e)
                last_error = e
                continue
            break
        else:
            if last_error is None:  # 후보가 하나도 없었다. 여기까지 올 일은 없다
                raise AudioFormatError("열어 볼 표본율 후보가 하나도 없다")
            raise last_error
        self._stream = stream
        self.capture_rate = rate
        if factor > 1:
            _log.info("마이크를 %dHz 로 열고 %d:1 로 내려 잡는다", rate, factor)

    def stop(self) -> None:
        stream, self._stream = self._stream, None
        if stream is None:
            return
        # 이번 개방 구간에서 생긴 것만 본다. 누적으로 보면 한 번 유실된 뒤로는
        # 깨끗한 구간마다 「유실 0회」가 찍혀, 진짜 유실이 눈에 안 들어온다.
        lost = self.input_overflows - self._overflow_mark
        odd = self.callback_warnings - self._warning_mark
        if odd:
            _log.warning(
                "마이크 입력 이상 %d회 (그중 유실 %d회, 유실 누적 %d회)",
                odd,
                lost,
                self.input_overflows,
            )
        # ⚠️ PortAudio 콜백 안에서 부르면 안 된다. Pa_StopStream 은 그 콜백이 끝나기를
        # 기다리므로 영영 안 돌아온다. 그래서 MicInput.close 가 그 경우를 막는다.
        # ⚠️ 빠진 카드의 마이크도 stop() 으로 닫힌다. 입력만 있는 스트림은 버퍼를 비울 것이 없어 콜백 스레드가
        #    고리 맨 위에서 바로 나온다 (alsa_card.py 「한 코어 100%」 ④ 의 같은 고리. PortAudio v19.6.0
        #    pa_linux_alsa.c:4246-4260, 출력 통이 비었나는 pa_process.c:1656-1659 - 입력만이면 늘 비었다)
        stream.stop()
        stream.close()
        self._portaudio.closed()


class MicInput:
    """마이크를 언제 여는가. SRS F-07-R5 가 사는 자리.

    "현재 발언자 = 나" 를 받은 뒤에만 열고, 그 밖의 상태를 받으면 즉시 닫는다.
    같은 지시가 두 번 와도 결과가 같다(발언권은 멱등이다 — backend-split.md A-2).

    ⚠️ **open() 과 close() 는 한 스레드에서만 부른다.** 그래서 여기에 락이 없다.
    그 한 스레드가 어느 스레드인지는 부르는 쪽이 정한다 — device/device_b.py 에서는
    **작업 스레드**다. 여는 데 파이에서 처음 147 ms 가 걸려 루프에서 못 열기 때문이다
    (device_b.py 머리 주석, 2026-11-04 교육장 실측).
    블록을 주는 스레드(on_block 안)에서는 close() 를 부르지 않는다 — 부르면 그 스레드가
    자기를 기다리게 되므로, 멈추는 대신 MicContractError 로 알려 준다. 거기서 닫고 싶으면
    닫으라는 지시를 open() 을 부른 그 스레드로 넘긴다.
    """

    def __init__(self, source: AudioSource, on_block: OnBlock) -> None:
        self._source = source
        self._on_block = on_block
        self._open = False
        self._deliver_thread: int | None = None
        # 로그를 누르는 LogGate (device/log_gate.py). 구간은 **한 번의 개방**이다 — open() 이
        # 열고 close() 가 합계를 찍는다.
        #
        # ⚠️ 여기는 steps=(1,) 로 좁힌다. 이 로그는 소리를 읽는 콜백 안에서 쓰인다. 1·10·100
        #    으로 벌리면 그 I/O 가 **다시 입력을 흘린다** — 로그가 입력을 망가뜨리는 자리다.
        self._consumer_gate = LogGate(steps=(1,), every=0)

    @property
    def is_open(self) -> bool:
        return self._open

    @property
    def consumer_errors(self) -> int:
        """on_block 에서 예외가 난 횟수. 누계다 — LogGate 가 든다."""
        return self._consumer_gate.total

    def open(self) -> None:
        if self._open:
            return
        self._open = True
        # 이번 개방의 구간을 연다. 지난 개방에서 난 예외가 이번 개방의 자국을 누르면 안 된다.
        self._consumer_gate.clear()
        try:
            self._source.start(self._deliver)
        except BaseException:
            self._open = False
            raise

    def close(self) -> None:
        if threading.get_ident() == self._deliver_thread:
            raise MicContractError(
                "on_block 안에서 close() 를 부르면 안 된다 - 소스를 멈추는 일이 "
                "바로 그 스레드가 끝나기를 기다린다. 닫으라는 지시를 open() 을 부른 스레드로 "
                "넘겨 거기서 close() 를 불러라 (device/device_b.py 는 작업 스레드다)."
            )
        if not self._open:
            return
        self._open = False  # 블록은 이 순간 끊긴다. F-07-R5 는 여기서 지켜졌다
        self._source.stop()
        dropped = self._consumer_gate.run  # 이번 개방에서 버린 블록 수 (누계가 아니다)
        if dropped:
            _log.warning("이번 개방에서 블록 %d개를 소비자 예외로 버렸다", dropped)

    def _deliver(self, pcm: bytes) -> None:
        self._deliver_thread = threading.get_ident()
        # 닫은 뒤에 소스 스레드가 늦게 한 번 더 부를 수 있다. 그건 내보내지 않는다.
        if not self._open:
            return
        try:
            self._on_block(pcm)
        except MicContractError:
            # 계약 위반은 삼키지 않는다. 소비자에서 난 예외가 아니라 부르는 쪽을 고쳐야 하는
            # 일이고, 아래에서 같이 받으면 "블록 하나 버렸다"로 묻혀 마이크가 안 닫힌 채
            # 남는다. 올려 보내면 그 자리에서 크게 터져 눈에 띈다.
            raise
        except Exception:
            # ⚠️ 소비자가 터져도 마이크는 계속 돈다. 예외를 그냥 올려 보내면 WavSource 는
            # 읽는 스레드가 죽고 DeviceSource 는 PortAudio 가 스트림을 끝내는데, 여기서는
            # 그걸 모르고 _open 을 참으로 둔다 — 그 발언이 통째로 사라진다.
            # on_block 은 ASR 래퍼를 부르는 자리이고 래퍼는 WrapperError 를 올릴 수 있다
            # (model-wrapper.md 2절). 그 발화 하나를 버리고 다음 블록으로 간다.
            # 이번 개방에서 첫 번째만 자국을 남긴다. 매번 쓰면 그 I/O 가 다시 입력을 흘린다.
            if self._consumer_gate.fail():
                _log.exception("블록을 넘기다 예외가 났다. 이 블록은 버리고 계속한다")


def _levels(pcm: bytes) -> tuple[float, float, float]:
    """최대·평균 세기(dBFS)와 직류 치우침. 세기는 **직류를 뺀 뒤** 잰다.

    ⚠️ 안 빼면 아무것도 못 본다. 파이의 USB 카드는 모든 샘플이 +163 쯤에 얹혀 와서
    (실측 2026-10-27 ssafy-03), 그대로 재면 바닥이 -46 dBFS 로 보인다 — 진짜 바닥은
    -79 다. 31 dB 를 잘못 보는 것이고, 그 위에 소리가 얹혀도 세기가 거의 안 움직인다.
    그걸 모르고 「소리가 안 들어온다」로 읽은 적이 있다.

    최대와 평균이 얼마나 벌어지는지는 파형이 정한다 — 순음 3.0 · 잡음 12~13 · 사람 말 15 넘게.
    ⚠️ 그래서 「12~13 이 안 되면 이상하다」로 읽으면 안 된다. 시험용 톤이 3.0 으로 정상이다.
    부르는 쪽은 순음 밑(2.5)을 문턱으로 쓴다.
    """
    n = len(pcm) // 2
    if n == 0:
        return (-math.inf, -math.inf, 0.0)
    vals = [int.from_bytes(pcm[i * 2 : i * 2 + 2], "little", signed=True) for i in range(n)]
    dc = sum(vals) / n
    centered = [v - dc for v in vals]
    peak = max(abs(v) for v in centered)
    rms = math.sqrt(sum(v * v for v in centered) / n)
    to = lambda x: -math.inf if x <= 0 else 20 * math.log10(x / 32768)
    return (to(peak), to(rms), dc)


def main() -> None:
    import argparse
    import time

    parser = argparse.ArgumentParser(description="마이크 어댑터를 눈으로 확인한다")
    parser.add_argument("--wav", help="장치 대신 이 WAV 파일을 입력으로 쓴다")
    parser.add_argument("--seconds", type=float, default=3.0)
    parser.add_argument(
        "--device",
        help="입력 장치 번호나 이름. 안 주면 이름에 "
        f"{' 나 '.join(repr(h) for h in INPUT_NAME_HINTS)} 가 든 장치를 앞에서부터 찾아 연다. "
        "못 찾으면 기본 장치로 떨어지는데, 기본이 무음을 주는 경우가 있다 "
        "(2026-10-21 이 노트북에서 MME 사운드 매퍼가 그랬다). --list 로 골라서 넣는다",
    )
    parser.add_argument("--list", action="store_true", help="입력 장치를 훑어보고 끝낸다")
    parser.add_argument(
        "--save", help="받은 소리를 이 경로에 16kHz·모노 WAV 로 적는다 (ASR 에 넘겨 보려고)"
    )
    parser.add_argument(
        "--capture-rate",
        type=int,
        help="장치를 이 값으로 연다 (16000 의 정수배). 안 주면 장치가 받는 값 중에서 고른다",
    )
    args = parser.parse_args()

    if args.list:
        import sounddevice

        for i, d in enumerate(sounddevice.query_devices()):
            if d["max_input_channels"] > 0:
                api = sounddevice.query_hostapis(d["hostapi"])["name"]
                print(f"[{i}] {d['name']}  ({api})")
        return

    device: int | str | None = args.device
    if device is not None and device.isdigit():
        device = int(device)

    blocks: list[bytes] = []
    source: AudioSource = (
        WavSource(args.wav)
        if args.wav
        else DeviceSource(device, capture_rate=args.capture_rate)
    )
    mic = MicInput(source, on_block=blocks.append)

    # ⚠️ 연 **뒤에** 찍는다. 어느 장치가 잡혔는지는 DeviceSource 가 고르고 나야 안다.
    # finally 인 이유: 여는 데 실패해도 찍어야 한다. 실패하는 쪽이 더 궁금하다.
    try:
        mic.open()
    finally:
        if args.wav:
            print(f"입력: WAV {args.wav}")
        else:
            # ⚠️ 이름을 못 읽었어도 **사람이 준 --device 는 손에 있다.**
            name = getattr(source, "device_name", None) or (
                f"{args.device} (이름 못 읽음)" if args.device else "(이름 못 읽음)"
            )
            print(f"입력: 마이크 {name}")
            if getattr(source, "fell_back_to_default", False):
                # ⚠️ 여기에 「⚠️」 나 em dash 를 쓰면 안 된다. 윈도 콘솔(cp949)이 못 찍고 예외가 난다
                #    — USB 카드가 없는 노트북에서는 **늘 지나는 줄**이다 (MR !66 리뷰 2026-10-31).
                print("주의: USB 사운드카드를 이름으로 못 찾아 기본 장치로 열었다")
    print(f"열림: {mic.is_open}")
    if not args.wav:
        opened_rate = source.capture_rate  # type: ignore[union-attr]
        factor = opened_rate // SAMPLE_RATE
        print(f"연 값: {opened_rate}Hz" + (f" → {factor}:1 로 내려 잡는다" if factor > 1 else ""))
    if args.wav:
        source.wait(timeout=args.seconds + 5)  # type: ignore[union-attr]
    else:
        time.sleep(args.seconds)
    mic.close()
    print(f"닫힘: {not mic.is_open}")

    pcm = b"".join(blocks)
    sizes = {len(b) for b in blocks}
    print(f"블록 {len(blocks)}개 · 크기 {sizes} · {len(pcm) // 2}샘플")
    if pcm:
        peak, rms, dc = _levels(pcm)
        print(f"피크 {peak:.1f} dBFS · 평균 {rms:.1f} dBFS · 직류 {dc:+.1f}")
        if peak == -math.inf:
            # ⚠️ 먼저 본다. 둘 다 -inf 면 peak - rms 가 nan 이고, nan < 2.5 는 거짓이라
            # 아래 경고가 조용히 안 뜬다 — 정작 가장 수상한 경우에 그렇다.
            #
            # ⚠️ 여기서 "전부 0" 이라고 쓰면 안 된다. 세기는 직류를 뺀 뒤 재므로, 모든
            # 샘플이 +163 으로 붙박여 있어도 흔들림이 0 이라 peak 가 -inf 가 된다. 파이의
            # USB 카드가 바로 그 모양이라(553행), 바로 윗줄이 "직류 +163" 을 찍어 놓고
            # 여기서 "장치가 무음을 준다" 고 말하면 읽는 사람이 둘 사이에서 헤맨다.
            if dc == 0:
                print("  주의: 샘플이 전부 0 이다. 작은 것이 아니라 장치가 무음을 주고 있다")
            else:
                print(
                    f"  주의: 샘플이 전부 {dc:+.0f} 으로 붙박여 있다. 흔들림이 아예 없다 "
                    "- 소리가 아니라 장치가 같은 값만 주고 있다"
                )
        elif peak - rms < 2.5:
            # ⚠️ 문턱이 2.5 인 이유. 피크와 평균이 벌어지는 정도는 파형에 따라 정해져 있다 —
            # 순음 3.0 · 잡음 12~13 · 사람 말 15 넘게. 그래서 6 으로 두면 **시험용 톤을
            # 넣을 때마다** 이 경고가 뜬다(루프백 시험이 그 모양이다). 순음 밑인 2.5 로
            # 내려서, 사각파·먹힌 소리·붙박이 값처럼 진짜 이상한 것만 걸리게 한다.
            print(
                f"  주의: 피크와 평균이 {peak - rms:.1f} dB 밖에 안 벌어진다. 순음이라도 3.0 은 "
                "되고 잡음이면 12~13 이다. 소리가 아니라 붙박이 값일 수 있다"
            )
    if args.save:
        with wave.open(args.save, "wb") as w:
            w.setnchannels(CHANNELS)
            w.setsampwidth(SAMPLE_WIDTH)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(pcm)
        print(f"적었다: {args.save} ({SAMPLE_RATE}Hz·모노·{len(pcm) // 2}샘플)")


if __name__ == "__main__":
    main()
