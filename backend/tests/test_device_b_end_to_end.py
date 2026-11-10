# test_device_b_end_to_end.py: 진짜 발언권 흐름이 진짜 마이크 객체를 여는가 · 받은 발화가 이어폰과 화면까지 가는가
# (S15P31E111-160, -162, -178)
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
import io
import json
import threading
import time
import wave
from types import SimpleNamespace

import paho.mqtt.client as mqtt

from contract.eventlog import EventLog
from contract.events import EndReason
from control.device_link import DeviceLink
from control.floor import Change, FloorState, Kind
from control.floor_link import state_message
from control.node import FROM_B, RECEIVED, STATE, STOP, Node, consume
from control.pub import make_utterance
from device.audio_in import BLOCK_BYTES, BLOCK_FRAMES, WavSource
from device.audio_out import WavSink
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


# --- 장치 실패 → 바로 반납 (S15P31E111-187) -----------------------------------------
#
# ⚠️ 무음 한도(LIMIT)가 10초라, 반납이 그 안에 나가면 무음 반납이 아니라 장치 실패 반납이다.
#    그래도 사유까지 본다 - 시각만 보면 한도를 줄인 시험에서 둘이 섞인다.


class DeadMic:
    """여는 자리에서 예외를 일으키는 마이크. 파이에서 카드를 뽑은 회차와 같다 (device_b.py _open_mic)."""

    def __init__(self):
        self.starts = 0

    def start(self, on_block):
        self.starts += 1
        raise OSError("입력 장치가 없다")

    def stop(self):
        pass


class NoModel:
    """모델 파일이 없는 받아 적는 쪽."""

    def load(self):
        raise RuntimeError("모델 파일이 없다")


def releases(client):
    return [(m["turn"], m["reason"]) for _t, m in client.published if m.get("type") == "floor_release"]


def granted_then_wait_for_release(b, client, source_started):
    """참여자 단말로 승인을 받고, 반납 명령이 나갈 때까지(최대 3초) 돌린다."""
    node = Node(ME)

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        link = DeviceLink(node, b, LIMIT)
        # ⚠️ main 과 같게 (FROM_B, 사건) 으로 싸서 넣는다 (control/node.py:612). 위 시험들은
        #    B → A 사건이 안 나서 싸지 않고 넣어도 돌았다 - 여기서는 그 사건이 주인공이다
        link.start(lambda event: put((FROM_B, event)))

        def outside():
            put(state(1, kind=Kind.SESSION_START))
            put(state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME))
            wait_until(lambda: releases(client))
            put((STOP, None))

        feeder = threading.Thread(target=outside, name="outside")
        feeder.start()
        try:
            await asyncio.wait_for(consume(inbox, node, client, link), timeout=10)
        finally:
            feeder.join()
            link.close()

    started = time.monotonic()
    asyncio.run(scenario())
    assert source_started(), "시험이 보려던 자리가 아니다 - 마이크를 열려고도 안 했다"
    return time.monotonic() - started


def test_a_mic_that_will_not_open_gives_the_floor_back_at_once():
    """마이크를 못 열면 무음 한도를 기다리지 않고 device_fault 로 반납한다."""
    source = DeadMic()
    client = FakeClient()
    took = granted_then_wait_for_release(DeviceB(source), client, lambda: source.starts == 1)

    assert releases(client) == [(1, "device_fault")]
    assert took < LIMIT / 2, f"{took:.1f}초 걸렸다 - 무음 한도를 기다린 것 같다"


def test_a_device_without_a_transcriber_gives_the_floor_back_at_once(tmp_path):
    """STT 모델을 못 올린 채 뜬 단말. 발언이 열리면 바로 반납한다 - 마이크는 멀쩡해도 글자가 안 난다."""
    source = CountingWav(write_wav(tmp_path / "ko.wav", BLOCK_FRAMES * 50))
    client = FakeClient()
    b = DeviceB(source, transcriber=NoModel(), lang="ko")
    took = granted_then_wait_for_release(b, client, lambda: source.starts == 1)

    assert releases(client) == [(1, "device_fault")]
    assert took < LIMIT / 2, f"{took:.1f}초 걸렸다 - 무음 한도를 기다린 것 같다"


# --- 받은 발화 → 재생 지시 → 옮기기 → 합성 → 이어폰 (S15P31E111-162) ------------------
#
# 모델 자리에는 흉내를 세운다 (백엔드 가상환경에 interp 의존성이 없다). 이어폰 자리에는 WAV 파일이 선다.
# 보는 것은 **이음매**다: 수신 판정이 만든 Play 가 DeviceLink 를 지나 DeviceB 에 닿고, 소리가 파일에 적히는가.


class FakeTranslator:
    name = "fake"

    def __init__(self, pieces):
        self.pieces, self.calls, self.is_ready = pieces, [], False

    def load(self):
        self.is_ready = True

    def translate(self, text, src, tgt, glossary=None):
        self.calls.append((text, src, tgt))
        yield from self.pieces

    def cancel(self):
        pass


class FakeSynthesizer:
    name = "fake"
    samplerate = 16_000

    def __init__(self):
        self.calls, self.is_ready = [], False

    def load(self):
        self.is_ready = True

    def synthesize(self, text, lang):
        self.calls.append((text, lang))
        yield b"\x10\x00" * (self.samplerate // 10)  # 0.1초. 0 이 아닌 샘플이라 파일에서 무음과 구별된다

    def cancel(self):
        pass


def split(text):
    """interp.tts.split_clauses 의 흉내. 문장부호 뒤 공백에서 자른다."""
    import re

    return [c for c in re.split(r"(?<=[,.!?])\s+", " ".join(text.split())) if c]


def utterance(sender, turn, index, lang, text):
    return RECEIVED, json.dumps(make_utterance(sender, SESSION, turn, index, lang, text)).encode()


def test_a_received_utterance_is_spoken_through_the_ear(tmp_path):
    """다른 단말의 발화가 수신 판정을 지나 Play 가 되고, 옮겨져, 합성되어, 이어폰(여기서는 WAV)에 적힌다."""
    mt, tts = FakeTranslator(["안녕하세요, ", "여러분."]), FakeSynthesizer()
    ear_wav = tmp_path / "ear.wav"
    b = DeviceB(WavSource(write_wav(tmp_path / "mic.wav", BLOCK_FRAMES)), lang="ko", mt=mt, tts=tts, split=split,
                sink=lambda rate: WavSink(ear_wav, rate))
    node = Node(ME, lang="ko")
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
            put(state(2, speaker="ssafy-03", turn=1, kind=Kind.GRANT, device="ssafy-03"))
            put(utterance("ssafy-03", 1, 1, "en", "Hello everyone."))
            put(utterance(ME, 1, 2, "ko", "내 말은 안 들린다."))  # 대조군: 자기 발화는 재생하지 않는다
            assert wait_until(lambda: len(tts.calls) == 2 and b._ear.queued_bytes == 0, 5.0), "소리가 안 났다"
            time.sleep(0.1)  # WavSink 가 마지막 블록을 꺼내 갈 시간 (20ms 마다)
            put((STOP, None))

        feeder = threading.Thread(target=outside, name="outside")
        feeder.start()
        try:
            await asyncio.wait_for(consume(inbox, node, client, link), timeout=10)
        finally:
            feeder.join()
            link.close()

    asyncio.run(scenario())

    assert mt.calls == [("Hello everyone.", "en", "ko")]  # 옮길지는 수신 판정이 정했다 (en ≠ 내 언어 ko)
    assert tts.calls == [("안녕하세요,", "ko"), ("여러분.", "ko")]
    with wave.open(str(ear_wav)) as w:
        assert w.getframerate() == tts.samplerate  # 합성기가 알려 준 값으로 열렸다
        frames = w.readframes(w.getnframes())
    assert b"\x10\x00" * 100 in frames, "이어폰 파일에 합성한 소리가 없다"


def watch_screen(b):
    """화면에 내려간 봉투를 모은다. 붙은 화면이 없어도 **만들어 보내는 자리**까지는 지나간다.

    ⚠️ 이 이음매는 -178 에서 새로 생겼다 - 번역 자막은 **재생 스레드**가 만들어 루프로 넘긴다
       (call_soon_threadsafe). 양쪽 단위 시험이 다 통과하면서 가운데가 안 맞을 수 있는 자리다.
    """
    sent = []
    send_all = b.screen._send_all

    def spy(body):
        sent.append(body)
        send_all(body)

    b.screen._send_all = spy
    return sent


def test_a_received_utterance_reaches_the_screen_as_original_then_translation(tmp_path):
    """원문이 **먼저** 가고 번역문이 구마다 뒤따라 간다. 둘이 같은 seq 를 가리킨다 (S15P31E111-178)."""
    mt, tts = FakeTranslator(["안녕하세요, ", "여러분."]), FakeSynthesizer()
    b = DeviceB(WavSource(write_wav(tmp_path / "mic.wav", BLOCK_FRAMES)), lang="ko", mt=mt, tts=tts, split=split,
                sink=lambda rate: WavSink(tmp_path / "ear.wav", rate))
    sent = watch_screen(b)
    node = Node(ME, lang="ko")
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
            put(state(2, speaker="ssafy-03", turn=1, kind=Kind.GRANT, device="ssafy-03"))
            put(utterance("ssafy-03", 1, 1, "en", "Hello everyone."))
            assert wait_until(lambda: any(b["type"] == "utterance.translated" and b["payload"]["done"]
                                          for b in sent), 5.0), "번역 자막이 안 닫혔다"
            put((STOP, None))

        feeder = threading.Thread(target=outside, name="outside")
        feeder.start()
        try:
            await asyncio.wait_for(consume(inbox, node, client, link), timeout=10)
        finally:
            feeder.join()
            link.close()

    asyncio.run(scenario())

    lines = [body for body in sent if body["type"].startswith("utterance")]
    assert [body["type"] for body in lines] == [
        "utterance", "utterance.translated", "utterance.translated", "utterance.translated"]
    assert {body["payload"]["seq"] for body in lines} == {1}, "번역문이 원문과 다른 줄을 가리킨다"
    assert lines[0]["payload"]["original"] == "Hello everyone."
    assert lines[0]["payload"]["willTranslate"] is True
    assert [body["payload"]["translated"] for body in lines[1:]] == [
        "안녕하세요,", "안녕하세요, 여러분.", "안녕하세요, 여러분."]
    assert [body["payload"]["done"] for body in lines[1:]] == [False, False, True]


# ---- 한 키로 따라가기 (S15P31E111-183): A 와 B 가 같은 EventLog 에 쓴다 ----


class SayingAsr:
    """블록이 50개 쌓이면 문장 하나를 낸다. 말 끝은 넣은 소리의 0.5초 앞이다."""

    name = "fake"

    def load(self):
        pass

    def start(self, lang, on_utterance):
        self.on, self.fed, self.lang = on_utterance, 0, lang

    def feed(self, pcm):
        self.fed += 1
        if self.fed == 50:
            self.on(SimpleNamespace(text="안전모를 쓰세요", lang=self.lang, speech_end_s=0.5))

    def stop(self):
        pass


def key_lines(out):
    return [json.loads(x) for x in out.getvalue().splitlines()]


def run_scene(b, node, steps):
    """진짜 consume 위에 사건을 넣는다. steps(put) 은 다른 스레드에서 돈다."""

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        link = DeviceLink(node, b, LIMIT)
        link.start(lambda event: put((FROM_B, event)))

        def outside():
            steps(put)
            put((STOP, None))

        feeder = threading.Thread(target=outside, name="outside")
        feeder.start()
        try:
            await asyncio.wait_for(consume(inbox, node, FakeClient(), link), timeout=10)
        finally:
            feeder.join()
            link.close()

    asyncio.run(scenario())


def test_a_spoken_sentence_is_one_key_from_the_mic_to_mqtt(tmp_path):
    out = io.StringIO()
    log = EventLog(ME, out)
    b = DeviceB(WavSource(write_wav(tmp_path / "ko.wav", BLOCK_FRAMES * 60), realtime=True), transcriber=SayingAsr(),
                lang="ko", log=log, device_no=ME)
    node = Node(ME, lang="ko", log=log, show_text=False)

    def steps(put):
        put(state(1, kind=Kind.SESSION_START))
        put(state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME))
        assert wait_until(lambda: "mqtt_pub" in out.getvalue(), 5.0), "발화가 안 나갔다"

    run_scene(b, node, steps)

    by = {x["stage"]: x for x in key_lines(out)}
    utt = f"{SESSION}/1/{ME}/1"
    assert by["mqtt_pub"]["utt"] == utt
    assert by["speech_end"]["local_id"] == by["asr_done"]["local_id"] == by["mqtt_pub"]["local_id"]
    for stage in ("floor_recv", "mic_open", "speech_end", "asr_done", "mqtt_pub", "mic_close"):
        assert (by[stage]["session"], by[stage]["turn"]) == (SESSION, 1), stage
    assert by["speech_end"]["mono_ns"] < by["asr_done"]["mono_ns"] < by["mqtt_pub"]["mono_ns"]
    assert "안전모" not in out.getvalue()


def test_a_heard_sentence_is_one_key_from_mqtt_to_the_ear(tmp_path):
    out = io.StringIO()
    log = EventLog(ME, out)
    mt, tts = FakeTranslator(["안녕하세요, ", "여러분."]), FakeSynthesizer()
    b = DeviceB(WavSource(write_wav(tmp_path / "mic.wav", BLOCK_FRAMES)), lang="ko", mt=mt, tts=tts, split=split,
                sink=lambda rate: WavSink(tmp_path / "ear.wav", rate), log=log, device_no=ME)
    node = Node(ME, lang="ko", log=log, show_text=False)
    peer = "ssafy-03"

    def steps(put):
        put(state(1, kind=Kind.SESSION_START))
        put(state(2, speaker=peer, turn=1, kind=Kind.GRANT, device=peer))
        put(utterance(peer, 1, 1, "en", "Hello everyone."))
        assert wait_until(lambda: '"play_done"' in out.getvalue(), 5.0), "소리가 끝나지 않았다"

    run_scene(b, node, steps)

    utt = f"{SESSION}/1/{peer}/1"
    lines = [x for x in key_lines(out) if x["utt"] == utt]
    assert sorted(x["stage"] for x in lines) == sorted(
        ["mqtt_recv", "play_cmd", "screen_push", "mt_start", "mt_first_fragment", "mt_done", "tts_first_in", "tts_first_audio",
         "play_start", "play_done"])
    by = {x["stage"]: x for x in lines}
    order = ["mqtt_recv", "play_cmd", "mt_start", "mt_first_fragment", "tts_first_in", "tts_first_audio", "play_start",
             "play_done"]
    times = [by[s]["mono_ns"] for s in order]
    assert times == sorted(times), "시각 순서가 경로 순서와 달라졌다"
    assert "Hello" not in out.getvalue() and "안녕" not in out.getvalue()


# --- 화면에서 바꾼 언어가 A 와 B 에 같이 걸리는가 (S15P31E111-203) ------------------------
#
# 2026-11-09 17:02 실기기: 단말은 --lang en 으로 떴고 화면에서 한국어를 골랐다. 언어가 백엔드에 안 닿아
# 한국어를 en 으로 받아 적어 en 꼬리표로 보냈다. 여기서는 그 단말을 세우고 화면 쪽(PUT /api/config)이
# 부르는 자리 - DeviceB.set_lang - 를 루프 스레드에서 부른다. 보는 것은 셋이다:
#   받아 적기 언어(ASR start) · 보낸 utterance 의 lang · 받은 발화의 번역 방향(옮길지는 A, 옮기는 것은 B).


class QuietMic:
    """열리기만 하고 블록을 안 주는 마이크. 글자는 아래 받아 적는 쪽 흉내가 낸다."""

    def __init__(self):
        self.starts = self.stops = 0
        self.fell_back_to_default, self.device_name = False, "quiet"

    def start(self, on_block):
        self.starts += 1

    def stop(self):
        self.stops += 1


class Transcriber:
    """받아 적는 쪽 흉내 (계약 v2 2절). start 때 받은 언어를 starts 에 남기고, say 로 그 언어 문장을 낸다."""

    name = "fake"

    def __init__(self):
        self.starts, self._on, self._lang = [], None, None

    def load(self):
        pass

    def start(self, lang, on_utterance):
        self.starts.append(lang)
        self._lang, self._on = lang, on_utterance

    def feed(self, pcm):
        pass

    def stop(self):
        self._on = None

    def say(self, text):
        on = self._on
        assert on is not None, "열린 발언이 없는데 말하려 했다"
        thread = threading.Thread(target=on, args=(SimpleNamespace(text=text, lang=self._lang),), name="fake-asr")
        thread.start()
        thread.join()


def sent_utterances(client):
    return [(m["turn"], m["lang"], m["text"]) for _t, m in client.published if m.get("type") == "utterance"]


def test_a_language_picked_on_the_screen_reaches_asr_the_sent_tag_and_the_translation_direction():
    asr, mic, mt = Transcriber(), QuietMic(), FakeTranslator(["번역문."])
    b = DeviceB(mic, transcriber=asr, lang="en", mt=mt, split=split)  # backend.env 의 --lang en 으로 뜬 단말
    node = Node(ME, lang="en")
    client = FakeClient()

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        link = DeviceLink(node, b, LIMIT)
        link.start(lambda event: put((FROM_B, event)))

        def outside():
            put(state(1, kind=Kind.SESSION_START))
            put(state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME))
            assert wait_until(lambda: asr.starts == ["en"]), f"발언 1 이 안 열렸다: {asr.starts}"
            # 발언 1 중에 화면에서 한국어를 골랐다. PUT 처리기처럼 루프 스레드에서 부른다
            loop.call_soon_threadsafe(b.set_lang, "ko")
            assert wait_until(lambda: node.lang == "ko"), "A 가 LangChanged 를 못 받았다"
            asr.say("Still the first turn.")  # 발언 1 은 en 으로 열렸다 - 그대로 en
            assert wait_until(lambda: len(sent_utterances(client)) == 1)
            put(state(3, turn=1, kind=Kind.RELEASE, device=ME, reason=EndReason.SELF))
            put(state(4, speaker="ssafy-03", turn=2, kind=Kind.GRANT, device="ssafy-03"))
            put(utterance("ssafy-03", 2, 1, "en", "Hello everyone."))  # 진행자가 English 로 말한다
            put(utterance("ssafy-03", 2, 2, "ko", "같은 말은 안 옮긴다."))  # 대조군
            assert wait_until(lambda: mt.calls), "받은 발화를 안 옮겼다"
            put(state(5, turn=2, kind=Kind.RELEASE, device="ssafy-03", reason=EndReason.SELF))
            put(state(6, speaker=ME, turn=3, kind=Kind.GRANT, device=ME))
            assert wait_until(lambda: asr.starts == ["en", "ko"]), f"발언 3 의 언어: {asr.starts}"
            asr.say("안녕하세요.")
            assert wait_until(lambda: len(sent_utterances(client)) == 2)
            put((STOP, None))

        feeder = threading.Thread(target=outside, name="outside")
        feeder.start()
        try:
            await asyncio.wait_for(consume(inbox, node, client, link), timeout=10)
        finally:
            feeder.join()
            link.close()

    asyncio.run(scenario())

    assert asr.starts == ["en", "ko"]  # 받아 적기: 열린 발언은 옛 언어, 다음 발언부터 새 언어
    assert sent_utterances(client) == [(1, "en", "Still the first turn."), (3, "ko", "안녕하세요.")]  # 보낸 꼬리표
    assert mt.calls == [("Hello everyone.", "en", "ko")]  # 받은 쪽 번역 방향 (ko 발화는 그대로)
