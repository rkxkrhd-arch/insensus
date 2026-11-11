# 이어폰 어댑터 테스트 (S15P31E111-54)
#
# 돌려 보기
#   .venv\Scripts\python -m pytest backend\device\tests -q
#
# 이어폰이 없는 곳에서도 전부 돈다. sounddevice 를 import 하는 테스트가 하나도 없다 —
# 그게 돌아가는지를 마지막 테스트가 확인한다.

import logging
import subprocess
import sys
import threading
import time
import types
import wave
from pathlib import Path

import pytest

import device.alsa_card as alsa_card
import device.audio_out as A
from device.audio_out import (
    BLOCK_MS,
    CHANNELS,
    SAMPLE_WIDTH,
    AudioFormatError,
    CardGoneError,
    DeviceSink,
    EarOutput,
    WavSink,
    block_bytes,
)

REPO_ROOT = Path(__file__).resolve().parents[3]

RATE = 22050  # Piper 가 내는 값 (SRS F-03 구현 참고). 16kHz 고정이 아닌 것을 일부러 쓴다
BLOCK = block_bytes(RATE)


def audio(n: int, value: int = 1) -> bytes:
    """무음과 구분되는 소리. 채움(0x00)과 섞이지 않게 0 이 아닌 값을 쓴다."""
    return bytes([value]) * n


class ManualSink:
    """테스트가 손으로 꺼내 가는 출력. 스레드도 장치도 없어서 타이밍에 안 흔들린다."""

    def __init__(self, samplerate: int = RATE) -> None:
        self.samplerate = samplerate
        self.opened = 0
        self.closed = 0
        self._pull = None

    def open(self, pull):
        self.opened += 1
        self._pull = pull

    def close(self):
        self.closed += 1

    def pull(self, want: int = BLOCK) -> bytes:
        """장치가 「그만큼 내놔라」 하고 부르는 것을 흉내 낸다."""
        assert self._pull is not None, "열지 않고 꺼내려 했다"
        return self._pull(want)


class FakeStatus:
    """sounddevice 의 CallbackFlags 흉내. 아무 플래그도 없으면 거짓이다."""

    def __init__(self, output_underflow: bool = False) -> None:
        self.output_underflow = output_underflow

    def __bool__(self) -> bool:
        return self.output_underflow

    def __str__(self) -> str:
        return "output underflow" if self.output_underflow else ""


class FakeStream:
    def __init__(self, fail_start: bool = False, **kwargs) -> None:
        self.kwargs = kwargs
        self._fail_start = fail_start
        self.started = False
        self.closed = False
        self.stopped = self.aborted = False  # 어느 쪽으로 멈췄나 (S15P31E111-204: 죽은 출력은 abort)
        self.written: list[bytes] = []
        self.latency = 0.04  # PortAudio 가 알려 주는 출력 지연 (초)

    def start(self):
        if self._fail_start:
            raise OSError("Error opening RawOutputStream: Device unavailable")
        self.started = True

    def stop(self):
        self.started = False
        self.stopped = True

    def abort(self):
        self.started = False
        self.aborted = True

    def close(self):
        self.closed = True

    def fire(self, status: FakeStatus = None, frames: int = None) -> None:
        """PortAudio 가 제 스레드에서 콜백을 부르는 것을 흉내 낸다."""
        frames = self.kwargs["blocksize"] if frames is None else frames
        outdata = bytearray(frames * CHANNELS * SAMPLE_WIDTH)
        self.kwargs["callback"](outdata, frames, None, status or FakeStatus())
        self.written.append(bytes(outdata))


# 파이에서 본 출력 장치 목록을 그대로 흉내 낸다 (2026-10-31 ssafy-03).
# ⚠️ **기본 출력이 HDMI 고 USB 카드는 뒤에 있다.** 이 차례라야 「이름으로 안 고르면
# 엉뚱한 데로 간다」를 시험이 잡는다. 번호를 바꾼 목록은 PI_DEVICES_REBOOTED 다.
PI_DEVICES = [
    {"name": "vc4-hdmi-0: MAI PCM i2s-hifi-0 (hw:0,0)", "max_output_channels": 2, "hostapi": 0},
    {"name": "USB Audio Device: - (hw:2,0)", "max_output_channels": 2, "hostapi": 0},
    {"name": "sysdefault", "max_output_channels": 2, "hostapi": 0},
    {"name": "default", "max_output_channels": 2, "hostapi": 0},
]

# 다시 켠 뒤. 같은 USB 카드가 다른 번호에 있다 — 10/30 에 1번이던 것이 10/31 에는 아니었다.
PI_DEVICES_REBOOTED = [
    {"name": "vc4-hdmi-1: MAI PCM i2s-hifi-0 (hw:1,0)", "max_output_channels": 2, "hostapi": 0},
    {"name": "sysdefault", "max_output_channels": 2, "hostapi": 0},
    {"name": "hdmi", "max_output_channels": 2, "hostapi": 0},
    {"name": "USB Audio Device: - (hw:2,0)", "max_output_channels": 2, "hostapi": 0},
]


def fake_sounddevice(
    monkeypatch, *, fail_first: int = 0, devices: list[dict] | None = None, cards: str | None = None
) -> list[FakeStream]:
    """장치도 PortAudio 도 없이 DeviceSink 를 돌린다. 연 스트림 목록을 돌려준다.

    devices 로 장치 목록을 갈아 끼운다. 목록 자체를 바꿔 끼우면 다시 켠 뒤를 흉내 낸다.

    cards 는 /proc/asound/cards 글이다 (S15P31E111-200). 안 주면 그 파일이 없는 기계로 둔다 —
    카드 확인이 「모름」이 되어 지금까지처럼 연다. **시험하는 기계의 진짜 카드를 안 읽는다.**
    """
    monkeypatch.setattr(alsa_card, "_read_cards_text", lambda: cards)
    streams: list[FakeStream] = []
    left = [fail_first]
    table = PI_DEVICES if devices is None else devices

    def RawOutputStream(**kwargs):
        stream = FakeStream(fail_start=left[0] > 0, **kwargs)
        left[0] -= 1
        streams.append(stream)
        return stream

    def query_devices(device=None, kind=None):
        if device is None:
            return [dict(d, index=i) for i, d in enumerate(table)]
        if isinstance(device, int):
            return dict(table[device], index=device)
        for i, d in enumerate(table):
            if str(device).lower() in d["name"].lower():
                return dict(d, index=i)
        raise ValueError(f"No output device matching {device!r}")

    module = types.ModuleType("sounddevice")
    module.RawOutputStream = RawOutputStream
    module.query_devices = query_devices
    # 파이는 호스트 API 가 ALSA·OSS 둘뿐이다. 윈도는 넷이 뜨는데 그건 여기서 안 흉내 낸다.
    module.query_hostapis = lambda i=None: {"name": "ALSA"}
    # PortAudio 기본 출력. 파이에서는 이것이 HDMI 였다.
    module.default = types.SimpleNamespace(device=[0, 0])
    monkeypatch.setitem(sys.modules, "sounddevice", module)
    return streams


@pytest.fixture
def ear():
    sink = ManualSink()
    out = EarOutput(sink)
    utt = out.open()  # 이 발화의 번호. 조각을 넣을 때 같이 준다
    yield out, sink, utt
    out.close()


# --- 통: 조각을 이어 붙인다 ------------------------------------------------


def test_조각_경계와_장치_요청_경계가_달라도_이어진다(ear):
    out, sink, utt = ear
    # TTS 조각 길이는 제각각이라 장치가 달라는 크기의 배수가 아니다.
    out.write(audio(100, 1), utt)
    out.write(audio(50, 2), utt)
    out.write(audio(30, 3), utt)

    got = sink.pull(120)

    assert got == audio(100, 1) + audio(20, 2), "조각을 잘라서 이어 주지 않았다"
    assert out.queued_bytes == 60, "남은 것이 60바이트여야 한다"


def test_통이_비면_무음을_채워서_요청한_만큼_준다(ear):
    out, sink, utt = ear
    out.write(audio(10), utt)

    got = sink.pull(BLOCK)

    assert len(got) == BLOCK, "길이가 모자라면 PortAudio 가 예외를 일으킨다"
    assert got == audio(10) + b"\x00" * (BLOCK - 10)


def test_아무것도_안_넣었으면_통째로_무음이다(ear):
    out, sink, utt = ear

    got = sink.pull(BLOCK)

    assert got == b"\x00" * BLOCK
    assert out.playback.played_bytes == 0, "무음은 나간 소리로 안 센다"
    assert out.playback.silence_bytes == BLOCK


def test_여러_번_꺼내도_순서가_유지된다(ear):
    out, sink, utt = ear
    out.write(audio(BLOCK, 1) + audio(BLOCK, 2), utt)

    first, second = sink.pull(BLOCK), sink.pull(BLOCK)

    assert first == audio(BLOCK, 1)
    assert second == audio(BLOCK, 2)


# --- F-03-R4: 조각 사이에 장치를 다시 열지 않는다 --------------------------


def test_조각을_여러_번_넣어도_장치는_한_번만_연다(ear):
    out, sink, utt = ear
    for i in range(1, 11):
        out.write(audio(BLOCK, i), utt)
        sink.pull(BLOCK)

    assert sink.opened == 1, "조각마다 다시 열면 「툭」 소리가 난다 (F-03-R4)"
    assert sink.closed == 0


def test_open_을_두_번_불러도_한_번만_연다(ear):
    out, sink, utt = ear
    utt = out.open()

    assert sink.opened == 1


def test_통이_비었다_다시_차도_장치는_그대로다(ear):
    out, sink, utt = ear
    out.write(audio(10), utt)
    sink.pull(BLOCK)  # 비운다
    out.write(audio(10), utt)
    sink.pull(BLOCK)

    assert sink.opened == 1
    assert sink.closed == 0


# --- F-03-R7: 중단 -------------------------------------------------------


def test_중단하면_안_나간_소리를_버리고_그_양을_알려준다(ear):
    out, sink, utt = ear
    out.write(audio(300), utt)

    dropped = out.stop()

    assert dropped == 300
    assert out.queued_bytes == 0


def test_중단한_뒤에는_무음만_나간다(ear):
    out, sink, utt = ear
    out.write(audio(BLOCK * 3), utt)
    sink.pull(BLOCK)  # 한 블록은 이미 나갔다
    out.stop()

    assert sink.pull(BLOCK) == b"\x00" * BLOCK, "중단했는데 남은 소리가 또 나갔다"


def test_중단해도_장치는_닫지_않는다(ear):
    out, sink, utt = ear
    out.write(audio(BLOCK), utt)

    out.stop()

    assert sink.closed == 0, "바로 다음 발화가 온다. 닫으면 다시 열 때 「툭」 한다"
    assert out.is_open


def test_중단한_뒤에도_다음_발화를_받는다(ear):
    out, sink, utt = ear
    out.write(audio(BLOCK, 1), utt)
    out.stop()

    next_utt = out.begin()  # 중단한 뒤에는 발화를 새로 연다. 번호도 새로 받는다
    out.write(audio(BLOCK, 2), next_utt)

    assert sink.pull(BLOCK) == audio(BLOCK, 2)


def test_빈_통을_중단해도_예외가_안_난다(ear):
    out, _, utt = ear

    assert out.stop() == 0


# --- 늦게 온 조각: 조합표의 빈 칸 (2026-10-27, 상해님 리뷰) ----------------
#
# TTS 는 멈추라는 말을 듣고도 한동안 더 만든다(2026-10-25 실측). 그 조각이 늦게
# 도착한다. 「끝났다」고 한 뒤에 받으면 끊긴 사람의 소리가 다시 난다.
#
#                        늦은 조각을    다음 발화를 연 뒤의
#                        버리는가       늦은 조각을 버리는가
#   stop() 뒤              ①              ②  ← 끼어들기가 여기다
#   finish() 뒤            ③              ④
#   close() 뒤             ⑤              -   (닫았으면 다음 발화가 없다)
#
# 고치기 전에는 ⑤ 하나만 차 있었다. 나머지는 전부 그냥 나갔다.


def test_중단한_뒤에_온_늦은_조각은_버린다(ear):
    """①"""
    out, _, utt = ear
    out.write(audio(BLOCK), utt)
    out.stop()

    out.write(audio(BLOCK), utt)  # 끊긴 발화의 조각이 뒤늦게 왔다

    assert out.queued_bytes == 0


def test_중단하고_다음_발화를_연_뒤에_온_늦은_조각도_버린다(ear):
    """② 끼어들기. 중단하자마자 진행자 발화를 열기 때문에 여기가 제일 흔하다."""
    out, sink, utt = ear
    out.write(audio(BLOCK, 1), utt)
    out.stop()
    moderator = out.begin()

    out.write(audio(BLOCK, 1), utt)  # 끊긴 사람의 늦은 조각
    out.write(audio(BLOCK, 2), moderator)

    # 끊긴 사람 소리(1)가 한 바이트도 섞이면 안 된다
    assert sink.pull(BLOCK) == audio(BLOCK, 2)
    assert out.queued_bytes == 0


def test_finish_뒤에_온_늦은_조각은_버린다(ear):
    """③ 「여기까지」라고 해 놓고 받으면 다음 발화 앞에 끼어들어 나간다."""
    out, sink, utt = ear
    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)  # 앞 조각은 제대로 나갔다. 통을 비워 놓고 본다
    out.finish()

    out.write(audio(BLOCK), utt)

    assert out.queued_bytes == 0


def test_finish_하고_다음_발화를_연_뒤에_온_늦은_조각도_버린다(ear):
    """④"""
    out, sink, utt = ear
    out.write(audio(BLOCK, 1), utt)
    out.finish()
    sink.pull(BLOCK)
    next_utt = out.begin()

    out.write(audio(BLOCK, 1), utt)
    out.write(audio(BLOCK, 2), next_utt)

    assert sink.pull(BLOCK) == audio(BLOCK, 2)


def test_발화마다_번호가_다르다(ear):
    out, _, utt = ear

    assert out.begin() != utt


def test_열려_있는데_또_열면_번호는_그대로다(ear):
    """다시 열기는 발화를 새로 여는 것이 아니다. 쥐고 있던 번호가 계속 맞아야 한다."""
    out, sink, utt = ear

    assert out.open() == utt

    out.write(audio(BLOCK), utt)
    assert out.queued_bytes == BLOCK


# --- 닫기 ----------------------------------------------------------------


def test_닫으면_남은_소리를_버리고_장치를_닫는다(ear):
    out, sink, utt = ear
    out.write(audio(BLOCK), utt)

    out.close()

    assert sink.closed == 1
    assert not out.is_open
    assert out.queued_bytes == 0


def test_닫은_뒤에_온_조각은_조용히_버린다(ear):
    out, sink, utt = ear
    out.close()

    out.write(audio(BLOCK), utt)  # 중단된 발화의 조각이 뒤늦게 올 수 있다

    assert out.queued_bytes == 0


def test_닫기를_두_번_불러도_장치는_한_번만_닫는다(ear):
    out, sink, utt = ear
    out.close()
    out.close()

    assert sink.closed == 1


def test_열기_전에_쓴_것은_버린다():
    out = EarOutput(ManualSink())

    out.write(audio(BLOCK), out.begin())  # 번호가 맞아도 안 열려 있으면 안 받는다

    assert out.queued_bytes == 0


# --- 형식 ----------------------------------------------------------------


def test_샘플_경계에_안_맞는_길이는_알려준다(ear):
    out, _, utt = ear

    with pytest.raises(AudioFormatError) as e:
        out.write(audio(99), utt)  # 16비트인데 홀수 바이트

    assert "99바이트" in str(e.value)


def test_빈_조각은_그냥_넘어간다(ear):
    out, _, utt = ear

    out.write(b"", utt)

    assert out.queued_bytes == 0


def test_samplerate_는_엔진이_정한_값을_그대로_쓴다():
    # 입력과 달리 출력은 고정할 수 없다. Piper 22.05kHz · Kokoro 24kHz.
    out = EarOutput(ManualSink(samplerate=24000))

    assert out.samplerate == 24000


# --- F-03-R11: 계측 ------------------------------------------------------


def test_첫_샘플_시각은_진짜_소리가_처음_나간_순간이다(ear):
    out, sink, utt = ear
    sink.pull(BLOCK)  # 아직 무음만 나갔다

    assert out.playback.first_audio_at is None, "무음이 나간 것은 재생 시작이 아니다"

    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)

    assert out.playback.first_audio_at is not None


def test_첫_샘플_시각은_처음_한_번만_찍힌다(ear):
    out, sink, utt = ear
    out.write(audio(BLOCK * 2), utt)
    sink.pull(BLOCK)
    first_at = out.playback.first_audio_at
    time.sleep(0.01)
    sink.pull(BLOCK)

    assert out.playback.first_audio_at == first_at
    assert out.playback.last_audio_at > first_at, "마지막 시각은 따라와야 한다"


def test_나간_소리는_채운_무음을_빼고_센다(ear):
    out, sink, utt = ear
    out.write(audio(100), utt)
    sink.pull(BLOCK)

    assert out.playback.played_bytes == 100
    assert out.playback.silence_bytes == BLOCK - 100


def test_소리_중간에_통이_바닥나면_끊김으로_센다(ear):
    out, sink, utt = ear
    out.write(audio(100), utt)  # 한 블록을 못 채운다

    sink.pull(BLOCK)

    assert out.playback.starved == 1, "이어폰에서 끊겨 들린 것이다"


def test_통이_아예_비어_있는_것은_끊김이_아니다(ear):
    out, sink, utt = ear

    sink.pull(BLOCK)

    assert out.playback.starved == 0, "낼 것이 없는 조용한 구간이지 끊긴 것이 아니다"


# --- drain ---------------------------------------------------------------


def test_drain_은_통이_빌_때까지_기다린다(ear):
    out, sink, utt = ear
    out.write(audio(BLOCK), utt)

    assert not out.drain(timeout=0.05), "아직 안 비었는데 돌아왔다"
    sink.pull(BLOCK)
    assert out.drain(timeout=1), "비었는데 안 돌아왔다"


def test_중단하면_drain_이_바로_돌아온다(ear):
    out, _, utt = ear
    out.write(audio(BLOCK), utt)
    out.stop()

    assert out.drain(timeout=0.5)


# --- 스레드: write 와 꺼내 가기가 동시에 돈다 ------------------------------


def test_넣는_스레드와_꺼내는_스레드가_겹쳐도_바이트가_안_섞인다():
    """write 는 이벤트 루프가, 꺼내 가기는 장치 스레드가 부른다. 락이 하는 일이다."""
    sink = ManualSink()
    out = EarOutput(sink)
    utt = out.open()

    chunks = [audio(778, (i % 254) + 1) for i in range(200)]

    def feed():
        for c in chunks:
            out.write(c, utt)

    writer = threading.Thread(target=feed)
    writer.start()

    drained = bytearray()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        drained += sink.pull(BLOCK)
        if not writer.is_alive() and out.queued_bytes == 0:
            break
    writer.join(timeout=5)
    drained += sink.pull(BLOCK)
    out.close()

    # 채운 무음(0x00)만 걷어 내면 넣은 것과 순서까지 같아야 한다.
    assert drained.replace(b"\x00", b"") == b"".join(chunks)


# --- WavSink -------------------------------------------------------------


def test_WavSink_는_꺼내_간_것을_그대로_파일에_적는다(tmp_path):
    path = tmp_path / "out.wav"
    sink = WavSink(path, RATE)
    out = EarOutput(sink)
    utt = out.open()
    out.write(audio(BLOCK * 2), utt)

    assert out.drain(timeout=5), "끝까지 꺼내 가지 못했다"
    out.close()

    with wave.open(str(path), "rb") as w:
        assert w.getnchannels() == CHANNELS
        assert w.getsampwidth() == SAMPLE_WIDTH
        assert w.getframerate() == RATE
        written_frames = w.readframes(w.getnframes())
    assert written_frames.replace(b"\x00", b"") == audio(BLOCK * 2)


def test_WavSink_는_무음도_적는다(tmp_path):
    # 조각 사이 무음 길이를 파일에서 재야 한다 (F-03-R4).
    path = tmp_path / "out.wav"
    sink = WavSink(path, RATE)
    out = EarOutput(sink)
    utt = out.open()
    time.sleep(0.05)
    out.close()

    with wave.open(str(path), "rb") as w:
        assert w.getnframes() > 0, "낼 것이 없다고 아무것도 안 적으면 길이를 못 잰다"


def test_WavSink_를_닫으면_스레드가_거둬진다(tmp_path):
    sink = WavSink(tmp_path / "out.wav", RATE)
    sink.open(lambda n: b"\x00" * n)
    sink.close()

    alive = [t for t in threading.enumerate() if t.name == "wav-sink"]
    assert alive == []


# --- DeviceSink ----------------------------------------------------------


def test_장치를_이름으로_지정한_것이_그대로_넘어간다(monkeypatch):
    # F-03-R5: Pi 에서 카드 번호는 부팅 순서에 따라 바뀐다. 이름으로 고정해야 한다.
    streams = fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE, device="USB Audio Device")
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == "USB Audio Device"
    assert streams[0].kwargs["channels"] == CHANNELS, "F-03-R6: mono 여야 한다"
    assert streams[0].kwargs["dtype"] == "int16"
    assert streams[0].kwargs["samplerate"] == RATE
    assert streams[0].kwargs["blocksize"] == int(RATE * BLOCK_MS / 1000)


def test_장치를_안_주면_USB_카드를_이름으로_골라_연다(monkeypatch):
    # 2026-10-31 ssafy-03: 안 지목하고 열면 card0(HDMI)으로 나갔다. 소리는 안 들리는데
    # 「끊김 0회」로 멀쩡하게 끝나서 눈에 안 띄었다. 그래서 기본 장치에 맡기지 않는다.
    streams = fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == 1, "PI_DEVICES 에서 USB 카드는 1번이다"
    assert "USB Audio" in sink.device_name


def test_카드가_빠졌으면_이어폰도_PortAudio_를_안_부르고_예외로_끝난다(monkeypatch):
    # S15P31E111-200. 마이크에서 죽은 것과 같은 자리다 - PortAudio 목록에는 hw:2,0 이 남아 있다
    unplugged = " 0 [vc4hdmi0       ]: vc4-hdmi - vc4-hdmi-0\n                      vc4-hdmi-0\n"
    streams = fake_sounddevice(monkeypatch, cards=unplugged)
    sink = DeviceSink(RATE)
    with pytest.raises(AudioFormatError, match="card2"):
        sink.open(lambda n: b"\x00" * n)
    assert streams == []
    assert "USB Audio" in sink.device_name, "무엇을 열려다 막혔는지는 남아야 한다"


def test_다시_켜서_번호가_바뀌어도_USB_카드로_연다(monkeypatch):
    # 번호로 쥐고 있으면 여기서 깨진다. 10/30 에 1번이던 카드가 10/31 에는 3번이었다.
    streams = fake_sounddevice(monkeypatch, devices=PI_DEVICES_REBOOTED)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == 3
    assert "USB Audio" in sink.device_name


def test_열_때마다_다시_고른다(monkeypatch):
    # 한 번 고른 번호를 쥐고 있으면 다시 켠 뒤에 딴 카드를 가리킨다.
    table = [dict(d) for d in PI_DEVICES]
    streams = fake_sounddevice(monkeypatch, devices=table)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)
    sink.close()
    assert streams[0].kwargs["device"] == 1

    table.insert(0, {"name": "새로 꽂힌 무엇", "max_output_channels": 2, "hostapi": 0})
    sink.open(lambda n: b"\x00" * n)

    assert streams[1].kwargs["device"] == 2, "쥐고 있던 1번이 아니라 다시 고른 2번이어야 한다"


def test_USB_카드가_없으면_기본_장치로_열되_경고를_남긴다(monkeypatch, caplog):
    # ⚠️ 조용히 넘어가면 단말에서 HDMI 로 나간다. 못 찾았다는 것이 보여야 한다.
    hdmi_only = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    streams = fake_sounddevice(monkeypatch, devices=hdmi_only)
    sink = DeviceSink(RATE)

    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] is None, "기본 장치에 맡긴다"
    assert len(caplog.records) == 1
    assert "HDMI" in caplog.records[0].getMessage()


def test_장치를_직접_주면_고르지_않고_경고도_없다(monkeypatch, caplog):
    # 고르는 자리를 건너뛴다. 사람이 지목한 것을 코드가 뒤집으면 안 된다.
    hdmi_only = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    streams = fake_sounddevice(monkeypatch, devices=hdmi_only)
    sink = DeviceSink(RATE, device=0)

    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == 0
    assert caplog.records == []


def test_장치_이름을_못_읽어도_열리는_것을_막지_않는다(monkeypatch):
    # 이름은 보여 주기용이다. 이름 때문에 소리가 안 나면 안 된다.
    streams = fake_sounddevice(monkeypatch)
    sys.modules["sounddevice"].query_devices = lambda *a, **k: 1 / 0
    sink = DeviceSink(RATE, device="USB Audio Device")
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == "USB Audio Device"
    assert sink.device_name is None


def test_이름_조각을_바꾸면_그대로_먹는다(monkeypatch):
    # ⚠️ hints 를 기본 인자에 묶으면 여기서 깨진다. 파이썬은 기본 인자를 정의 때 한 번
    # 묶으므로 상수를 고쳐도 안 먹는다 — 고쳤는데 조용히 무시되는 자리가 된다.
    streams = fake_sounddevice(monkeypatch)
    monkeypatch.setattr(A, "OUTPUT_NAME_HINTS", ("sysdefault",))
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == 2, "PI_DEVICES 에서 sysdefault 는 2번이다"


def test_이름_조각에_대문자가_있어도_걸린다(monkeypatch):
    # ⚠️ 안 내리면 **아무것도 안 걸려서** 조용히 기본 장치(HDMI)로 떨어진다.
    # 실측 노트에는 'USB Audio' 로 적혀 있어서, 그걸 그대로 옮겨 적으면 이 길로 샌다.
    streams = fake_sounddevice(monkeypatch)
    monkeypatch.setattr(A, "OUTPUT_NAME_HINTS", ("USB Audio",))
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == 1


def test_헤드셋이_먼저_꽂혀_있어도_단말_카드를_고른다(monkeypatch):
    # ALSA 에서 USB 오디오 장치는 PCM 이름이 대개 'USB Audio' 라, 헤드셋도
    # 'Jabra …: USB Audio (hw:1,0)' 꼴로 뜬다. 넓은 조각 하나만 보면 그쪽이 먼저 걸리는데
    # **경고도 없고 깃발도 안 서서** 조용히 틀린다 (MR !66 리뷰 2026-10-31).
    섞인_목록 = [
        {"name": "vc4-hdmi-0: MAI PCM i2s-hifi-0 (hw:0,0)", "max_output_channels": 2, "hostapi": 0},
        {"name": "Jabra EVOLVE 20 MS: USB Audio (hw:1,0)", "max_output_channels": 2, "hostapi": 0},
        {"name": "USB Audio Device: - (hw:2,0)", "max_output_channels": 2, "hostapi": 0},
    ]
    streams = fake_sounddevice(monkeypatch, devices=섞인_목록)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == 2, "Jabra(1번)가 아니라 단말 카드(2번)여야 한다"
    assert sink.fell_back_to_default is False


def test_좁은_이름이_안_걸리면_넓은_조각으로_내려간다(monkeypatch):
    # 넓은 조각을 버리면 안 되는 이유. 같은 카드가 윈도에서 어떤 이름으로 뜨는지 아직
    # 못 봤다 — 좁은 것만 남기면 윈도 실기가 조용히 기본 장치로 떨어진다.
    좁은_이름이_없는_목록 = [
        {"name": "vc4-hdmi-0: MAI PCM i2s-hifi-0 (hw:0,0)", "max_output_channels": 2, "hostapi": 0},
        {"name": "스피커 (USB Audio) (MME)", "max_output_channels": 2, "hostapi": 0},
    ]
    streams = fake_sounddevice(monkeypatch, devices=좁은_이름이_없는_목록)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] == 1
    assert sink.fell_back_to_default is False


def test_열린_장치_이름에_호스트_API_가_같이_붙는다(monkeypatch):
    # 윈도에서는 같은 카드가 MME·WASAPI 로 여러 번 뜨고 **이름이 똑같다.** 이름만
    # 적어 두면 어느 길로 열렸는지 모르는데, 그 길에 따라 지연이 40ms 와 200ms 로 갈린다.
    fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    assert "USB Audio" in sink.device_name
    assert "(ALSA)" in sink.device_name


def test_여는_데_실패해도_어느_장치였는지_남는다(monkeypatch):
    # PortAudio 의 오류 글(-9994 · -9997)에는 장치 이름이 안 들어 있다.
    # 여기서 지워 버리면 「무엇을 열다 예외가 났나」를 아무 데서도 못 본다.
    fake_sounddevice(monkeypatch, fail_first=1)
    sink = DeviceSink(RATE)
    with pytest.raises(OSError):
        sink.open(lambda n: b"\x00" * n)

    assert sink.device_name is not None
    assert "USB Audio" in sink.device_name


def test_USB_가_없는_채로_발화가_이어져도_경고가_쌓이지_않는다(monkeypatch, caplog):
    # ⚠️ open() 은 **발화마다** 불린다. F-03-R4 는 「발화가 끝날 때까지 안 닫는다」지
    # 「한 번만 연다」가 아니다 (EarOutput 독스트링).
    없는_목록 = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    fake_sounddevice(monkeypatch, devices=없는_목록)
    sink = DeviceSink(RATE)

    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        for _ in range(3):
            sink.open(lambda n: b"\x00" * n)
            sink.close()

    경고 = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(경고) == 1, "세 번 열었어도 첫 번째만 적힌다"


def test_빠졌다_돌아왔다_다시_빠지면_두_번째도_적힌다(monkeypatch, caplog):
    # ⚠️ 여기가 ok() 와 clear() 를 가르는 자리다. ok() 는 settle_s(10초) 동안 **이어서**
    # 멀쩡해야 구간을 닫는데, 그 10초는 **1초 watchdog** 을 전제로 고른 값이다.
    # open() 은 watchdog 이 아니라 발화마다 불려서 10초가 안 차고, 구간이 안 닫힌 채
    # 두 번째 빠짐이 같은 구간의 2번째가 된다 — 1·10·100 에 안 걸려 **통째로 눌린다.**
    # (MR !66 리뷰 2026-10-31. 고치기 전 판에서는 경고가 하나만 남는다.)
    없는_목록 = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    sink = DeviceSink(RATE)

    with caplog.at_level(logging.INFO, logger="device.audio_out"):
        for 목록 in (없는_목록, None, 없는_목록):  # 빠짐 → 돌아옴 → 다시 빠짐
            fake_sounddevice(monkeypatch, devices=목록)
            sink.open(lambda n: b"\x00" * n)
            sink.close()

    경고 = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(경고) == 2, "복구가 구간을 닫아야 두 번째 빠짐이 「1번째」로 다시 적힌다"
    복구 = [r for r in caplog.records if r.levelno == logging.INFO]
    assert len(복구) == 1, "돌아온 것도 한 줄 남아야 한다"
    assert "다시 찾았다" in 복구[0].getMessage()


def test_고르다_난_예외는_장치가_없다와_다른_줄로_남는다(monkeypatch, caplog):
    # 난 예외를 「이름에 걸리는 장치가 없다」로만 적으면, 카드도 케이블도 멀쩡한데
    # 거기부터 뽑아 보게 된다 (MR !66 리뷰 2026-10-31).
    fake_sounddevice(monkeypatch)
    sys.modules["sounddevice"].query_devices = lambda *a, **k: 1 / 0
    sink = DeviceSink(RATE)

    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        sink.open(lambda n: b"\x00" * n)

    assert len(caplog.records) == 1, "장애는 하나다 — 줄만 갈린다"
    기록 = caplog.records[0]
    assert "읽다 예외가 났다" in 기록.getMessage()
    assert "없다" not in 기록.getMessage()
    assert 기록.exc_info is not None, "무엇에서 예외가 났는지가 같이 남아야 한다"


def test_기본_장치로_떨어진_것을_깃발로_알린다(monkeypatch):
    # 로그 한 줄은 데모 중에 아무도 안 본다. 부르는 쪽(LED·상태)이 볼 수 있어야 한다.
    없는_목록 = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    fake_sounddevice(monkeypatch, devices=없는_목록)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)
    assert sink.fell_back_to_default is True

    sink.close()
    fake_sounddevice(monkeypatch)  # USB 가 돌아왔다
    sink.open(lambda n: b"\x00" * n)
    assert sink.fell_back_to_default is False, "돌아오면 깃발도 내려야 한다"


def test_고르다_터져도_여는_것을_막지_않는다(monkeypatch):
    # 핫플러그 직후처럼 목록을 읽다 예외가 나는 때가 있다. 그때 open() 이 통째로 올라가면
    # 부르는 쪽은 「못 찾으면 기본으로 떨어진다」는 약속과 다른 것을 받는다.
    streams = fake_sounddevice(monkeypatch)
    sys.modules["sounddevice"].query_devices = lambda *a, **k: 1 / 0
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    assert streams[0].kwargs["device"] is None
    assert sink.fell_back_to_default is True


def test_장치가_달라는_만큼_정확히_준다(monkeypatch):
    streams = fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE)
    out = EarOutput(sink)
    utt = out.open()
    out.write(audio(10), utt)

    streams[0].fire()

    first_write = streams[0].written[0]
    assert len(first_write) == streams[0].kwargs["blocksize"] * CHANNELS * SAMPLE_WIDTH
    assert first_write.startswith(audio(10))


def test_요청_길이가_평소와_달라도_맞춰_준다(monkeypatch):
    # PortAudio 는 블록 크기를 늘 지켜 주지 않는다. 길이가 어긋나면 통째로 예외를 일으킨다.
    streams = fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE)
    out = EarOutput(sink)
    utt = out.open()
    out.write(audio(BLOCK * 3), utt)

    streams[0].fire(frames=64)

    assert len(streams[0].written[0]) == 64 * CHANNELS * SAMPLE_WIDTH


def test_여는_데_실패하면_닫고_다음에_다시_연다(monkeypatch):
    streams = fake_sounddevice(monkeypatch, fail_first=1)
    sink = DeviceSink(RATE)

    with pytest.raises(OSError):
        sink.open(lambda n: b"\x00" * n)

    assert streams[0].closed, "연 것을 안 닫고 올렸다"
    sink.open(lambda n: b"\x00" * n)
    assert len(streams) == 2, "실패한 스트림을 들고 있어서 다시 안 열었다"


def test_끊긴_구간에는_로그를_남긴다(monkeypatch, caplog):
    streams = fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        streams[0].fire(FakeStatus(output_underflow=True))
        sink.close()

    assert len(caplog.records) == 1
    assert "못 받은 것 1회" in caplog.records[0].getMessage()


def test_깨끗한_구간에는_로그가_없다(monkeypatch, caplog):
    # 누적값으로 판정하면 한 번 끊긴 뒤로는 깨끗한 구간마다 「끊김 0회」가 찍힌다.
    streams = fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE)

    sink.open(lambda n: b"\x00" * n)
    streams[0].fire(FakeStatus(output_underflow=True))
    sink.close()

    caplog.clear()  # caplog.records 는 with 블록이 아니라 테스트 전체 것을 담는다
    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        sink.open(lambda n: b"\x00" * n)
        streams[1].fire()
        sink.close()

    assert caplog.records == []
    assert sink.output_underflows == 1, "누적값 자체는 남아 있어야 한다"


def test_닫은_뒤_또_닫아도_예외가_안_난다(monkeypatch):
    fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)
    sink.close()
    sink.close()


# --- 장치 없는 환경 -------------------------------------------------------


def test_모듈을_열_때_sounddevice_를_import_하지_않는다():
    """libportaudio2 가 없는 곳에서도 이 파일이 열려야 한다. DeviceSink.open 안에서만 import 한다."""
    code = (
        "import sys; sys.path.insert(0, r'%s');"
        " import device.audio_out; print('sounddevice' in sys.modules)"
        % (REPO_ROOT / "backend")
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "False"


def test_장치가_안_열려_있으면_지연은_0이다(monkeypatch):
    fake_sounddevice(monkeypatch)
    sink = DeviceSink(RATE)

    assert sink.latency == 0.0

    sink.open(lambda n: b"\x00" * n)
    sink.close()
    assert sink.latency == 0.0, "닫은 뒤에도 옛 값을 들고 있으면 안 된다"


# --- 발화 경계: F-03-R11 은 「발화마다」를 요구한다 ------------------------


def test_발화가_바뀌면_첫_샘플_시각이_다시_찍힌다(ear):
    # 장치를 발화 사이에 안 닫으므로(F-03-R4) 저절로 비워지는 자리가 없다.
    # begin() 을 안 두면 두 번째 발화부터 첫 발화의 시각이 그대로 찍힌다.
    out, sink, utt = ear
    utt = out.begin()
    out.write(audio(BLOCK, 1), utt)
    sink.pull(BLOCK)
    first_utterance_at = out.playback.first_audio_at
    out.finish()

    time.sleep(0.01)
    sink.pull(BLOCK)  # 발화 사이. 장치는 계속 꺼내 간다

    utt = out.begin()
    out.write(audio(BLOCK, 2), utt)
    sink.pull(BLOCK)

    assert out.playback.first_audio_at > first_utterance_at, "앞 발화의 시각이 그대로 남았다"


def test_발화가_바뀌면_나간_양도_다시_센다(ear):
    out, sink, utt = ear
    utt = out.begin()
    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)
    out.finish()

    utt = out.begin()
    out.write(audio(100), utt)
    sink.pull(BLOCK)

    assert out.playback.played_bytes == 100, "앞 발화의 양까지 더해졌다"


def test_begin_은_장치를_여닫지_않는다(ear):
    out, sink, utt = ear
    utt = out.begin()
    utt = out.begin()

    assert sink.opened == 1, "발화 사이에 다시 열면 「툭」 소리가 난다 (F-03-R4)"
    assert sink.closed == 0


# --- 끊김을 셋으로 가른다 -------------------------------------------------


def test_말_중간에_한_블록이_통째로_비면_끊김이다(ear):
    # 부분만 찬 경우보다 이쪽이 더 흔하다. PortAudio 의 underflow 로도 안 잡힌다 —
    # 우리가 제때 무음을 돌려줬기 때문이다.
    out, sink, utt = ear
    utt = out.begin()
    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)  # 소리가 나가는 중

    sink.pull(BLOCK)  # 다음 조각이 늦었다
    sink.pull(BLOCK)

    assert out.playback.starved == 2, "말 중간의 공백을 못 셌다"


def test_첫_조각을_기다리는_동안은_끊김이_아니다(ear):
    # begin() 은 했는데 아직 아무 조각도 안 온 상태. 발화는 시작됐지만 낼 것이 없다.
    out, sink, utt = ear
    utt = out.begin()

    sink.pull(BLOCK)
    sink.pull(BLOCK)

    assert out.playback.starved == 0, "시작 지연을 끊김으로 셌다"


def test_중단_뒤_다시_조각이_오기_전까지도_끊김이_아니다(ear):
    out, sink, utt = ear
    utt = out.begin()
    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)
    out.stop()

    sink.pull(BLOCK)

    assert out.playback.starved == 0


def test_finish_뒤의_조용함은_끊김이_아니다(ear):
    out, sink, utt = ear
    utt = out.begin()
    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)
    out.finish()

    sink.pull(BLOCK)
    sink.pull(BLOCK)

    assert out.playback.starved == 0, "발화가 끝난 뒤의 조용함을 끊김으로 셌다"


def test_중단한_뒤의_조용함도_끊김이_아니다(ear):
    out, sink, utt = ear
    utt = out.begin()
    out.write(audio(BLOCK * 3), utt)
    sink.pull(BLOCK)
    out.stop()

    sink.pull(BLOCK)

    assert out.playback.starved == 0


def test_finish_를_안_불러도_끊김은_센다(ear):
    """못 세는 쪽으로 조용히 틀리지 않는다. 많이 세는 것은 눈에 띄고, 0 은 안 띈다."""
    out, sink, utt = ear
    out.write(audio(BLOCK), utt)  # begin 도 finish 도 안 불렀다
    sink.pull(BLOCK)
    sink.pull(BLOCK)

    assert out.playback.starved == 1


def test_끊김_누적은_발화를_넘어_남는다(ear):
    out, sink, utt = ear
    utt = out.begin()
    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)
    sink.pull(BLOCK)  # 끊김 1

    utt = out.begin()  # 발화 기록은 새로 연다
    assert out.playback.starved == 0
    assert out.starved_total == 1, "누적까지 지우면 「이번엔 깨끗하다」만 남는다"


def test_끊긴_적이_있으면_닫을_때_남긴다(ear, caplog):
    out, sink, utt = ear
    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)
    sink.pull(BLOCK)

    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        out.close()

    assert any("1번 끊겼다" in r.getMessage() for r in caplog.records)


# --- WavSink: 시간축과 옛 스레드 -----------------------------------------


def test_WavSink_는_기본이_실제_속도다(tmp_path):
    """빨리 돌리는 모드의 파일에서는 시간을 못 잰다. 0.05초에 1.6시간어치가 적힌 적이 있다."""
    sink = WavSink(tmp_path / "out.wav", RATE)

    assert sink._realtime is True

    out = EarOutput(sink)
    utt = out.open()
    time.sleep(0.1)
    out.close()
    sink.wait(timeout=2)

    with wave.open(str(tmp_path / "out.wav"), "rb") as w:
        measured_seconds = w.getnframes() / w.getframerate()
    assert 0.02 < measured_seconds < 0.5, f"파일 길이가 실제 시간과 안 맞는다: {measured_seconds:.3f}초"


def test_빨리_돌리는_모드는_따로_켜야_한다(tmp_path):
    sink = WavSink(tmp_path / "out.wav", RATE, realtime=False)
    out = EarOutput(sink)
    utt = out.open()
    time.sleep(0.02)
    out.close()
    sink.wait(timeout=2)

    with wave.open(str(tmp_path / "out.wav"), "rb") as w:
        measured_seconds = w.getnframes() / w.getframerate()
    assert measured_seconds > 1.0, "빨리 돌리는 모드인데 실제 속도로 돌았다"


def test_닫을_때_스레드가_안_끝나면_알려준다(tmp_path, monkeypatch, caplog):
    """조용히 넘어가면 「닫았는데 파일이 깨졌다」로만 보인다."""
    monkeypatch.setattr(A, "JOIN_TIMEOUT_S", 0.1)
    release, blocked = threading.Event(), threading.Event()
    sink = WavSink(tmp_path / "out.wav", RATE)

    def blocking_write(n):
        blocked.set()
        release.wait(5)
        return b"\x00" * n

    sink.open(blocking_write)
    # 스레드가 꺼내 가기까지 가기 전에 닫으면 그냥 깨끗이 끝난다. 그러면 이 시험이 아니다.
    assert blocked.wait(5), "스레드가 꺼내 가기까지 못 갔다"
    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        sink.close()

    assert any("미완성" in r.getMessage() for r in caplog.records)
    release.set()
    assert sink.wait(timeout=5), "풀어 줬는데도 안 끝났다"


def test_안_끝난_옛_스레드를_되살리지_않는다(tmp_path, monkeypatch):
    """신호를 공유하면 뒤이은 open() 이 옛 스레드의 멈춤 신호까지 꺼 버린다 (MR !21 과 같은 자리)."""
    monkeypatch.setattr(A, "JOIN_TIMEOUT_S", 0.1)
    release, blocked = threading.Event(), threading.Event()
    sink = WavSink(tmp_path / "out.wav", RATE)

    def blocking_write(n):
        blocked.set()
        release.wait(5)
        return b"\x00" * n

    sink.open(blocking_write)
    assert blocked.wait(5), "스레드가 꺼내 가기까지 못 갔다"
    old_run = sink._writing
    sink.close()  # 시간 초과한다. 옛 스레드는 아직 살아 있다

    sink.open(lambda n: b"\x00" * n)  # 새 실행
    assert sink._writing is not old_run
    assert old_run.stop.is_set(), "옛 실행의 멈춤 신호가 꺼졌다. 되살아난다"

    release.set()
    assert old_run.done.wait(5), "옛 스레드가 안 나갔다"
    sink.close()


def test_다시_열면_누적_끊김도_처음부터_센다(ear, caplog):
    """깨끗하게 쓴 구간을 닫는데 옛 끊김이 또 찍히면, 진단이 엉뚱한 데를 가리킨다."""
    out, sink, utt = ear
    out.write(audio(BLOCK), utt)
    sink.pull(BLOCK)
    sink.pull(BLOCK)  # 끊김 1
    out.close()

    utt = out.open()  # 이번 구간은 깨끗하다
    assert out.starved_total == 0, "옛 누적을 그대로 들고 있다"
    assert out.playback.starved == 0, "옛 발화 기록을 그대로 들고 있다"

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        out.close()

    assert caplog.records == [], "깨끗한 구간인데 끊겼다고 남겼다"


# --- 죽은 출력: 감지 · abort 로 닫기 · 다시 열기 (S15P31E111-204) --------------------
#
# 2026-11-09 17:07~17:14 실기: 카드를 뺐다 꽂은 뒤 콜백이 멎고 버퍼가 10.1초에서 안 줄었다.
# 가짜 sounddevice 에서는 fire() 를 안 부르는 것이 「콜백이 멎었다」다. 시계는 가짜를 줘서 안 잔다.

# 파이 모양. test_alsa_card.py 와 같은 글이다 — 커널 형식대로 만든 것이고 단말에서 직접 뜬 글이 아니다.
PI_CARDS = """\
 0 [vc4hdmi0       ]: vc4-hdmi - vc4-hdmi-0
                      vc4-hdmi-0
 1 [vc4hdmi1       ]: vc4-hdmi - vc4-hdmi-1
                      vc4-hdmi-1
 2 [Device         ]: USB-Audio - USB Audio Device
                      GeneralPlus USB Audio Device at usb-xhci-hcd.1-1, full speed
"""
PI_CARDS_UNPLUGGED = "\n".join(PI_CARDS.splitlines()[:4]) + "\n"
PI_CARDS_MOVED = PI_CARDS_UNPLUGGED + """\
 3 [Device         ]: USB-Audio - USB Audio Device
                      GeneralPlus USB Audio Device at usb-xhci-hcd.1-1, full speed
"""


class Clock:
    """가짜 시계. t 를 시험이 민다."""

    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def test_콜백이_불리는_동안은_멎은_시간이_0_에_머문다(monkeypatch):
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS)
    clock = Clock()
    sink = DeviceSink(RATE, now=clock)
    assert sink.stalled_s == 0.0, "안 열었다"

    sink.open(lambda n: b"\x00" * n)
    clock.t += 1.5
    assert sink.stalled_s == 1.5, "첫 콜백 전에는 연 때부터 잰다"
    streams[0].fire()
    assert sink.stalled_s == 0.0
    clock.t += 0.02
    streams[0].fire()  # 줄 소리가 없어도 블록마다 불린다 - 무음을 달라고 한다
    assert sink.stalled_s == 0.0

    clock.t += 3.0  # 여기서 카드가 빠졌다. 콜백이 더 안 온다
    assert sink.stalled_s == 3.0
    sink.close()
    assert sink.stalled_s == 0.0, "닫은 출력은 죽은 것이 아니다"


def test_죽은_출력은_stop_이_아니라_abort_로_닫고_쌓인_소리를_버린_뒤_같은_카드로_다시_연다(monkeypatch):
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS)
    clock = Clock()
    out = EarOutput(DeviceSink(RATE, now=clock))
    utt = out.open()
    out.write(audio(BLOCK * 5), utt)
    clock.t += 3.0
    assert out.stalled_s == 3.0

    assert out.close_dead(1.0) == (BLOCK * 5, True)

    assert streams[0].aborted and streams[0].closed
    assert not streams[0].stopped, "죽은 출력에 Pa_StopStream 은 남은 버퍼가 나가기를 기다린다"
    assert not out.is_open and out.queued_bytes == 0 and out.stalled_s == 0.0

    utt = out.open()  # 다음 재생. 같은 card2 로 돌아왔다
    assert len(streams) == 2 and streams[1].started
    out.write(audio(BLOCK, 7), utt)
    streams[1].fire()
    assert streams[1].written[-1] == audio(BLOCK, 7), "다시 연 출력이 새 소리를 가져간다"
    out.close()


def test_카드가_아직_없으면_다시_열기를_PortAudio_전에_막고_돌아오면_연다(monkeypatch, caplog):
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS)
    clock = Clock()
    out = EarOutput(DeviceSink(RATE, now=clock))
    out.open()
    clock.t += 3.0
    out.close_dead(1.0)

    with caplog.at_level(logging.INFO, logger="device.alsa_card"):
        monkeypatch.setattr(alsa_card, "_read_cards_text", lambda: PI_CARDS_UNPLUGGED)
        with pytest.raises(CardGoneError, match="card2 가 없다"):
            out.open()
        assert not out.is_open
        assert len(streams) == 1, "카드가 없는데 PortAudio 를 불렀다"

        monkeypatch.setattr(alsa_card, "_read_cards_text", lambda: PI_CARDS)
        out.open()

    assert len(streams) == 2 and out.is_open
    assert "이어폰 카드가 빠졌다" in caplog.text
    assert "이어폰 카드가 돌아왔다: card2" in caplog.text
    out.close()


def test_다른_번호로_돌아오면_다시_켜야_잡는다고_한_줄_적고_막는다(monkeypatch, caplog):
    """PortAudio 목록은 card2 를 쥐고 있다. 열 때마다 막히지만 줄은 하나다 (CardWatch 의 LogGate)."""
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS_MOVED)
    out = EarOutput(DeviceSink(RATE))

    with caplog.at_level(logging.WARNING, logger="device.alsa_card"):
        for _ in range(3):  # 재생마다 다시 열어 본다
            with pytest.raises(CardGoneError, match="card3 로 돌아왔는데"):
                out.open()

    assert streams == []
    lines = [r.getMessage() for r in caplog.records]
    assert len(lines) == 1 and "백엔드를 다시 켜야 잡는다" in lines[0]


def test_죽은_스트림을_닫다_막히면_시간이_차서_돌아온다(monkeypatch):
    """PortAudio 가 C 안에서 막히면 파이썬에서 못 끊는다. 부르는 스레드는 그래도 timeout 에 돌아온다."""
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)
    release = threading.Event()
    streams[0].abort = lambda: release.wait(5)  # 막혔다

    started = time.monotonic()
    assert sink.abort(0.05) is False
    assert time.monotonic() - started < 1.0, "막힌 닫기를 끝까지 기다렸다"
    assert sink.stalled_s == 0.0, "버려 둔 스트림을 열린 것으로 본다"
    release.set()


def test_죽은_스트림을_닫다_난_예외는_삼키고_한_줄_적고_다시_열기를_막지_않는다(monkeypatch, caplog):
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS)
    sink = DeviceSink(RATE)
    sink.open(lambda n: b"\x00" * n)

    def broken():
        raise OSError("Error aborting stream: Unanticipated host error")

    streams[0].abort = broken
    with caplog.at_level(logging.WARNING, logger="device.audio_out"):
        assert sink.abort(1.0) is True

    assert "죽은 이어폰 출력을 닫다 예외가 발생했다" in caplog.text
    sink.open(lambda n: b"\x00" * n)
    assert len(streams) == 2, "닫다 난 오류가 다시 열기를 막았다"
    sink.close()


def test_콜백_시각을_안_내는_출력은_안_죽고_close_dead_는_close_로_닫는다(ear):
    out, sink, utt = ear  # ManualSink 에는 stalled_s 도 abort 도 없다 (WavSink 와 같다)
    out.write(audio(BLOCK), utt)
    assert out.stalled_s == 0.0

    assert out.close_dead(1.0) == (BLOCK, True)
    assert sink.closed == 1 and not out.is_open


# --- 소리 위치 표시: 첫 소리·재생 끝을 재는 자리 (S15P31E111-183) -----------------------


@pytest.fixture
def watched(ear):
    out, sink, utt = ear
    heard = []
    out.watch(lambda tag, ns: heard.append((tag, ns)))
    return out, sink, utt, heard


def test_mark_first_fires_when_the_next_written_sample_leaves(watched):
    out, sink, utt, heard = watched
    sink.pull(100)  # 아직 아무것도 안 넣었다. 무음만 나간다
    out.mark_first("시작")
    assert heard == []
    out.write(audio(100), utt)
    assert heard == [], "통에 넣기만 했다. 아직 장치로 안 갔다"
    sink.pull(10)
    assert [tag for tag, _ in heard] == ["시작"]


def test_mark_first_waits_for_the_previous_utterance_to_leave(watched):
    """이어 말할 때 앞 발화의 소리가 통에 남는다. 새 발화의 첫 소리는 그 뒤다 (Playback.first_audio_at 은 여기서 틀린다)."""
    out, sink, utt, heard = watched
    out.write(audio(100, 1), utt)
    out.finish()
    sink.pull(40)  # 앞 발화 60바이트가 남았다
    next_utt = out.begin()
    out.mark_first("다음 시작")
    out.write(audio(50, 2), next_utt)

    sink.pull(60)
    assert heard == [], "앞 발화의 소리만 나갔다"
    assert out.playback.first_audio_at is not None, "이 값이 틀리는 자리다. 그래서 위치로 잰다"
    sink.pull(1)
    assert [tag for tag, _ in heard] == ["다음 시작"]


def test_mark_last_fires_when_the_last_written_sample_leaves(watched):
    out, sink, utt, heard = watched
    out.write(audio(100), utt)
    out.mark_last("끝")
    sink.pull(99)
    assert heard == []
    sink.pull(1)
    assert [tag for tag, _ in heard] == ["끝"]


def test_mark_last_when_everything_already_left_uses_the_last_sample_time(watched):
    out, sink, utt, heard = watched
    out.write(audio(100), utt)
    sink.pull(100)
    left_at = out.playback.last_audio_at
    time.sleep(0.02)
    out.mark_last("끝")
    assert [tag for tag, _ in heard] == ["끝"], "더 나갈 소리가 없다. 다음 pull 을 기다리면 그만큼 늦게 찍힌다"
    assert heard[0][1] == int(left_at * 1e9)


def test_marks_fire_in_order_with_the_time_of_the_pull(watched):
    out, sink, utt, heard = watched
    out.mark_first("시작")
    out.write(audio(100), utt)
    out.mark_last("끝")
    before = time.monotonic_ns()
    sink.pull(200)
    after = time.monotonic_ns()
    assert [tag for tag, _ in heard] == ["시작", "끝"]
    assert all(before <= ns <= after for _, ns in heard)


def test_stop_forgets_marks_and_keeps_positions_right(watched):
    out, sink, utt, heard = watched
    out.mark_first("시작")
    out.write(audio(100), utt)
    out.mark_last("끝")
    out.stop()  # 버린 소리는 안 나간다. 표시도 안 울린다
    sink.pull(100)
    assert heard == []

    next_utt = out.begin()
    out.mark_first("다음")
    out.write(audio(10), next_utt)
    sink.pull(1)
    assert [tag for tag, _ in heard] == ["다음"], "버린 100바이트를 위치에서 안 빼면 여기서 안 울린다"


def test_a_first_mark_after_stop_does_not_wait_for_the_next_utterance(watched):
    """끼어들기(-178)로 멈춘 발화의 늦은 조각은 write 가 버린다. 그 앞에 단 표시가 다음 발화의 첫 소리에 울리면 안 된다."""
    out, sink, utt, heard = watched
    out.stop()
    out.mark_first("멈춘 발화")
    out.write(audio(100), utt)  # 받는 중이 아니라 버려진다

    next_utt = out.begin()
    out.mark_first("다음")
    out.write(audio(10), next_utt)
    sink.pull(10)
    assert [tag for tag, _ in heard] == ["다음"]


def test_take_marks_hands_back_the_waiting_tags_and_they_never_fire(watched):
    """죽은 출력을 닫기 전에 (-204) 버릴 소리의 표시를 떼어 간다. 뗀 표시는 다시 연 뒤 소리에 안 울린다."""
    out, sink, utt, heard = watched
    out.mark_first("첫 소리")
    out.write(audio(100), utt)
    out.mark_last("재생 끝")

    assert out.take_marks() == ["첫 소리", "재생 끝"]
    assert out.take_marks() == []
    out.close_dead(1.0)
    out.open()
    out.write(audio(10), out.begin())
    sink.pull(200)
    assert heard == []


def test_marks_do_nothing_without_a_watcher(ear):
    out, sink, utt = ear
    out.mark_first("시작")
    out.write(audio(100), utt)
    out.mark_last("끝")
    assert sink.pull(100) == audio(100)


def test_watching_does_not_change_the_sound(watched):
    out, sink, utt, _ = watched
    out.mark_first("시작")
    out.write(audio(30, 1), utt)
    out.write(audio(30, 2), utt)
    out.mark_last("끝")
    assert sink.pull(100) == audio(30, 1) + audio(30, 2) + b"\x00" * 40


# --- 열린 스트림 수와 PortAudio 락 (S15P31E111-218) -----------------------------------
# 감시 스레드는 열린 스트림이 0개일 때만 PortAudio 목록을 다시 읽는다 (alsa_card.py 「다시 꽂으면」). 그 수를 여기서 맞춘다.


def test_이어폰_스트림을_열고_닫으면_열린_스트림_수가_오르내린다(monkeypatch):
    fake_sounddevice(monkeypatch, cards=PI_CARDS)
    pa = alsa_card.PortAudio()
    sink = DeviceSink(RATE, portaudio=pa)
    sink.open(lambda n: b"\x00" * n)
    assert pa.streams == 1
    sink.close()
    assert pa.streams == 0
    sink.open(lambda n: b"\x00" * n)
    assert sink.abort(1.0) and pa.streams == 0, "abort 로 닫아도 내린다 (빠진 카드는 이 길로 닫는다)"


def test_시작하다_실패한_이어폰_스트림은_세지_않는다(monkeypatch):
    streams = fake_sounddevice(monkeypatch, fail_first=1, cards=PI_CARDS)
    pa = alsa_card.PortAudio()
    with pytest.raises(OSError):
        DeviceSink(RATE, portaudio=pa).open(lambda n: b"\x00" * n)
    assert streams[0].closed and pa.streams == 0


def test_닫다_막힌_이어폰_스트림은_안_내린다(monkeypatch):
    """시간이 차 버려 둔 스트림이 남아 있으면 목록을 다시 읽지 않아야 한다 - 닫혔는지 모르는 스트림이다."""
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS)
    pa = alsa_card.PortAudio()
    sink = DeviceSink(RATE, portaudio=pa)
    sink.open(lambda n: b"\x00" * n)
    release = threading.Event()
    streams[0].abort = lambda: release.wait(2.0)
    assert not sink.abort(0.05)
    assert pa.streams == 1 and pa.reload() is not None
    release.set()
    assert wait_for(lambda: pa.streams == 0), "늦게라도 닫히면 내린다"


def test_이어폰_열기는_PortAudio_락을_쥔다(monkeypatch):
    fake_sounddevice(monkeypatch, cards=PI_CARDS)
    pa = alsa_card.PortAudio()
    sink = DeviceSink(RATE, portaudio=pa)
    opened = threading.Event()
    with pa.lock:  # 감시 스레드가 목록을 다시 읽는 중이다
        t = threading.Thread(target=lambda: (sink.open(lambda n: b"\x00" * n), opened.set()))
        t.start()
        assert not opened.wait(0.1), "다시 읽는 중에 스트림을 만들면 안 된다"
    assert opened.wait(1.0)
    t.join(1.0)
    sink.close()


def wait_for(predicate, timeout=2.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.005)
    return predicate()


def test_여는_동안_열림이_서기_전에_발화_번호를_올린다():
    """감시 스레드가 이어폰을 다시 여는 동안 이어폰 스레드가 is_open 을 보고 begin() 을 부를 수 있다 (S15P31E111-218).
    열림이 먼저 서면 그 begin() 뒤에 open 의 begin() 이 와서 그 발화 번호가 낡고 소리가 말없이 버려진다 (!137 리뷰)."""
    out = EarOutput(ManualSink())
    seen = []
    begin = out.begin
    out.begin = lambda: (seen.append(out.is_open), begin())[1]
    out.open()
    assert seen == [False] and out.is_open
    out.close()
