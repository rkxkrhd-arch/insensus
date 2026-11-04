# test_device_b_end_to_end.py: 진짜 발언권 흐름이 진짜 마이크 객체를 여는가 (S15P31E111-160)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/tests/test_device_b_end_to_end.py -q
#
# ⚠️ 이 자리가 **이음매**다. control 쪽 시험은 B 자리에 받은 사건을 적는 객체를 두고,
#    device 쪽 시험은 사건을 손으로 넣는다. 둘 다 통과하면서 가운데가 안 맞을 수 있다.
#    여기서는 진짜 DeviceLink 가 진짜 DeviceB 를 부르고, 마이크 자리에는 WAV 파일이 선다.
#    브로커는 안 쓴다 — floor_state 의 바이트를 손으로 넣는다 (control/tests/test_device_link.py 와 같은 방식).
#
# 시험 이름은 영어로 쓴다 (2026-11-03 결정).

import asyncio
import json
import threading
import time
import wave

import paho.mqtt.client as mqtt

from contract.events import EndReason
from control.device_link import DeviceLink
from control.floor import Change, FloorState, Kind
from control.floor_link import state_message
from control.node import STATE, STOP, Node, consume
from device.audio_in import BLOCK_BYTES, BLOCK_FRAMES, WavSource
from device.device_b import DeviceB

ME, MOD = "ssafy-02", "ssafy-01"
SESSION, EPOCH = "s-1", "e0000001"
LIMIT = 10.0


def state(seq, *, speaker=None, turn=0, kind=Kind.RESYNC, device=None, reason=None):
    """진행자 단말이 보낸 floor_state 의 바이트."""
    notice = FloorState(SESSION, speaker, turn, (), Change(kind, device, reason))
    return STATE, json.dumps(state_message(MOD, EPOCH, seq, notice)).encode()


class FakeClient:
    """MQTT 로 내보내는 자리. 보낸 것을 적어 두기만 한다."""

    def __init__(self):
        self.published = []

    def publish(self, topic, payload, qos, retain=False):
        self.published.append((topic, json.loads(payload)))
        info = mqtt.MQTTMessageInfo(len(self.published))
        info.rc = mqtt.MQTT_ERR_SUCCESS
        return info


class CountingWav:
    """WAV 파일을 마이크 자리에 세우고, 블록이 몇 개 지나갔는지 센다."""

    def __init__(self, path):
        self._inner = WavSource(path)
        self.blocks = 0
        self.sizes = set()
        self.starts = 0
        self.stops = 0

    def start(self, on_block):
        def tap(pcm):
            self.blocks += 1
            self.sizes.add(len(pcm))
            on_block(pcm)

        self.starts += 1
        self._inner.start(tap)

    def stop(self):
        self.stops += 1
        self._inner.stop()


def write_wav(path, frames):
    samples = bytearray()
    for i in range(frames):
        samples += ((i % 500) * 50).to_bytes(2, "little", signed=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16_000)
        w.writeframes(bytes(samples))
    return path


def wait_until(predicate, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.001)
    return predicate()


def test_being_granted_the_floor_actually_opens_the_mic(tmp_path):
    """승인 → 마이크가 실제로 열리고 블록이 온다. 반납이 확인되면 닫힌다.

    ⚠️ 승인과 반납을 한꺼번에 넣으면 마이크가 열렸다 닫히는 사이에 블록이 하나도 안 올 수
       있다. 그러면 「0개」를 보고도 통과로 읽게 된다. 그래서 **블록이 온 것을 보고 나서**
       반납을 넣는다.
    """
    source = CountingWav(write_wav(tmp_path / "ko.wav", BLOCK_FRAMES * 50))
    b = DeviceB(source)
    node = Node(ME)
    client = FakeClient()

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        link = DeviceLink(node, b, LIMIT)
        link.start(lambda event: put(event))

        def outside():
            put(state(1, kind=Kind.SESSION_START))
            put(state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME))
            assert wait_until(lambda: source.blocks >= 10), "승인했는데 블록이 안 온다"
            put(state(3, turn=1, kind=Kind.RELEASE, device=ME, reason=EndReason.SELF))
            assert wait_until(lambda: source.stops == 1), "반납했는데 마이크가 안 닫힌다"
            put((STOP, None))

        feeder = threading.Thread(target=outside, name="outside")
        feeder.start()
        try:
            await asyncio.wait_for(consume(inbox, node, client, link), timeout=10)
        finally:
            feeder.join()
            link.close()

    asyncio.run(scenario())

    assert source.starts == 1, f"마이크를 {source.starts}회 열었다"
    assert source.stops == 1, f"마이크를 {source.stops}회 닫았다"
    assert source.blocks >= 10, f"블록이 {source.blocks}개밖에 안 왔다"
    assert source.sizes == {BLOCK_BYTES}, f"블록 길이가 섞였다: {source.sizes}"


def test_the_mic_never_opens_without_the_floor(tmp_path):
    """⚠️ 대조군. 승인이 없으면 마이크는 열리지 않는다.

    「열렸다」만 보면 늘 열리는 코드도 통과한다. 발언권 규칙은 A 에 있고 B 는 열라면 연다.
    """
    source = CountingWav(write_wav(tmp_path / "ko.wav", BLOCK_FRAMES * 50))
    b = DeviceB(source)
    node = Node(ME)
    client = FakeClient()

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        link = DeviceLink(node, b, LIMIT)
        link.start(lambda event: put(event))

        def outside():
            put(state(1, kind=Kind.SESSION_START))
            # 다른 단말이 발언권을 받았다. 나는 아니다
            put(state(2, speaker="ssafy-03", turn=1, kind=Kind.GRANT, device="ssafy-03"))
            time.sleep(0.2)
            put((STOP, None))

        feeder = threading.Thread(target=outside, name="outside")
        feeder.start()
        try:
            await asyncio.wait_for(consume(inbox, node, client, link), timeout=10)
        finally:
            feeder.join()
            link.close()

    asyncio.run(scenario())

    assert source.starts == 0, "승인도 안 받았는데 마이크를 열었다"
    assert source.blocks == 0
