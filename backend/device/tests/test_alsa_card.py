# 카드 사전 확인 테스트 (S15P31E111-200)
#
# 돌려 보기
#   cd backend && ../.venv/bin/python -m pytest device/tests/test_alsa_card.py -q
#
# /proc/asound 를 안 읽는다. 글을 직접 주거나 _read_cards_text 를 바꿔 끼운다 —
# 시험하는 기계에 꽂힌 카드에 따라 답이 바뀌면 안 된다.

import logging

import pytest

import device.alsa_card as C
from device.alsa_card import GONE, PRESENT, REPLACED, UNKNOWN, CardWatch, check_card, parse_cards

# 파이 모양. ⚠️ 이 글은 커널 형식(「%2i [%-15s]: %s - %s」 + 긴 이름 줄)대로 만든 것이다.
# 단말에서 직접 뜬 글이 아니다 — id·긴 이름은 짐작이고, 견주는 것은 「 - 」 뒤의 카드 이름뿐이다.
PI_CARDS = """\
 0 [vc4hdmi0       ]: vc4-hdmi - vc4-hdmi-0
                      vc4-hdmi-0
 1 [vc4hdmi1       ]: vc4-hdmi - vc4-hdmi-1
                      vc4-hdmi-1
 2 [Device         ]: USB-Audio - USB Audio Device
                      GeneralPlus USB Audio Device at usb-xhci-hcd.1-1, full speed
"""
# USB 카드가 빠진 뒤
PI_CARDS_UNPLUGGED = "\n".join(PI_CARDS.splitlines()[:4]) + "\n"
# 다시 꽂았는데 다른 번호로 돌아왔다
PI_CARDS_MOVED = PI_CARDS_UNPLUGGED + """\
 3 [Device         ]: USB-Audio - USB Audio Device
                      GeneralPlus USB Audio Device at usb-xhci-hcd.1-1, full speed
"""
# 그 번호에 다른 카드가 들어왔다
PI_CARDS_OTHER = PI_CARDS_UNPLUGGED + """\
 2 [EVOLVE20       ]: USB-Audio - Jabra EVOLVE 20 MS
                      GN Netcom A/S Jabra EVOLVE 20 MS at usb-xhci-hcd.1-1, full speed
"""
USB_MIC = "USB Audio Device: - (hw:2,0)"  # 파이에서 PortAudio 가 내놓는 이름 (2026-10-31 ssafy-03)


def test_카드_목록을_번호와_이름으로_읽는다():
    assert parse_cards(PI_CARDS) == {0: "vc4-hdmi-0", 1: "vc4-hdmi-1", 2: "USB Audio Device"}


def test_카드가_하나도_없으면_빈_목록이다():
    assert parse_cards("--- no soundcards ---\n") == {}


def test_카드가_있으면_있음이다():
    assert check_card(USB_MIC, PI_CARDS) == C.CardCheck(PRESENT, 2)
    assert not check_card(USB_MIC, PI_CARDS).blocked


def test_카드가_빠졌으면_없음이고_막는다():
    """14:56 ssafy-01 의 모양. PortAudio 목록에는 hw:2,0 이 남았는데 카드 2 가 없다."""
    got = check_card(USB_MIC, PI_CARDS_UNPLUGGED)
    assert got.state == GONE and got.card == 2 and got.moved_to is None
    assert got.blocked


def test_카드가_다른_번호로_돌아왔으면_그_번호를_알려준다():
    got = check_card(USB_MIC, PI_CARDS_MOVED)
    assert got.state == GONE and got.moved_to == 3
    assert got.blocked, "PortAudio 목록은 hw:2,0 을 쥐고 있다. 열면 없는 카드를 연다"


def test_그_번호에_이름이_다른_카드가_있으면_막는다():
    got = check_card(USB_MIC, PI_CARDS_OTHER)
    assert got.state == REPLACED and got.name == "Jabra EVOLVE 20 MS"
    assert got.blocked, "열면 엉뚱한 카드다"


def test_카드_이름에_콜론이_들어_있어도_멀쩡한_카드를_막지_않는다():
    # 이름을 「: 」로 잘라서 견주면 여기서 「딴 카드」가 된다 — 마이크가 안 열린다
    cards = " 2 [Mic            ]: USB-Audio - Foo: Bar Mic\n                      Foo\n"
    assert check_card("Foo: Bar Mic: USB Audio (hw:2,0)", cards).state == PRESENT


def test_이름의_앞머리만_같은_다른_카드는_같은_카드로_치지_않는다():
    cards = " 2 [Dev            ]: USB-Audio - USB Audio\n                      x\n"
    assert check_card(USB_MIC, cards).state == REPLACED


@pytest.mark.parametrize("name", [None, "", "default", "sysdefault", "Microphone (USB Audio Device), MME"])
def test_hw_이름이_아니면_모름이고_막지_않는다(name):
    got = check_card(name, PI_CARDS_UNPLUGGED)
    assert got.state == UNKNOWN and not got.blocked


def test_proc_asound_가_없으면_모름이고_막지_않는다(monkeypatch):
    # 윈도·WSL. 지금까지처럼 PortAudio 에 맡긴다
    monkeypatch.setattr(C, "_read_cards_text", lambda: None)
    got = check_card(USB_MIC)
    assert got.state == UNKNOWN and not got.blocked


def test_진짜_파일을_읽는다(monkeypatch, tmp_path):
    path = tmp_path / "cards"
    path.write_text(PI_CARDS_UNPLUGGED)
    monkeypatch.setattr(C, "CARDS_PATH", path)
    assert check_card(USB_MIC).state == GONE
    monkeypatch.setattr(C, "CARDS_PATH", tmp_path / "없다")
    assert check_card(USB_MIC).state == UNKNOWN


# --- 빠짐·돌아옴 로그 ---------------------------------------------------------


def _set(monkeypatch, text):
    monkeypatch.setattr(C, "_read_cards_text", lambda: text)


def _lines(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "device.alsa_card"]


def test_빠짐과_돌아옴을_한_줄씩_적는다(monkeypatch, caplog):
    watch = CardWatch("마이크")
    caplog.set_level(logging.INFO, logger="device.alsa_card")

    _set(monkeypatch, PI_CARDS)
    assert watch.check(USB_MIC) is None
    assert _lines(caplog) == [], "처음부터 있던 카드는 「돌아왔다」가 아니다"

    _set(monkeypatch, PI_CARDS_UNPLUGGED)
    for _ in range(5):  # 카드가 빠진 채 발화 다섯 번
        assert "card2 가 없다" in watch.check(USB_MIC)
    빠짐 = [m for m in _lines(caplog) if "빠졌다" in m]
    assert len(빠짐) == 1, f"발화마다 쌓이면 안 된다: {빠짐}"

    _set(monkeypatch, PI_CARDS)
    assert watch.check(USB_MIC) is None
    assert watch.check(USB_MIC) is None
    돌아옴 = [m for m in _lines(caplog) if "돌아왔다" in m]
    assert len(돌아옴) == 1 and "마이크" in 돌아옴[0] and "card2" in 돌아옴[0]


def test_다른_번호로_돌아오면_다시_켜라고_한_줄_더_적는다(monkeypatch, caplog):
    watch = CardWatch("마이크")
    caplog.set_level(logging.INFO, logger="device.alsa_card")
    _set(monkeypatch, PI_CARDS_UNPLUGGED)
    watch.check(USB_MIC)
    watch.check(USB_MIC)
    _set(monkeypatch, PI_CARDS_MOVED)
    reason = watch.check(USB_MIC)
    watch.check(USB_MIC)

    assert "card3" in reason and "다시 켜야" in reason
    줄 = _lines(caplog)
    assert len(줄) == 2, f"없음 한 줄 + 다른 번호 한 줄이어야 한다: {줄}"
    assert "다시 켜야" in 줄[1]


# --- 감시 스레드: 빠짐·돌아옴을 늘 본다 (S15P31E111-218) ------------------------------
#
# 가짜 /proc/asound 를 준다 (FakeCards). 시계도 가짜라 「빠져 있던 시간」이 정해진 값이다.
# 줄 모양은 -220 이 Grafana 로 읽는 약속이라 글자 그대로 본다 (alsa_card.py 머리 「감시 스레드」).

import sys  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import types  # noqa: E402

from device.alsa_card import Card, CardEvent, CardMonitor, PortAudio, parse_card_table, pick_card  # noqa: E402

HINTS = ("usb audio device", "usb audio")  # audio_out.OUTPUT_NAME_HINTS 와 같은 값


class FakeCards:
    """/proc/asound/cards 와 cardN/usbbus. text 가 None 이면 /proc/asound 가 없는 기계(윈도·WSL)다."""

    def __init__(self, text=PI_CARDS, usb=None):
        self.text = text
        self.usbs = {2: "003/011"} if usb is None else usb
        self.reads = 0
        self._lock = threading.Lock()

    def read(self):
        with self._lock:
            self.reads += 1
        return self.text

    def usb(self, num):
        return self.usbs.get(num)


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _monitor(cards, **kw):
    events = []
    clock = FakeClock()
    monitor = CardMonitor(HINTS, events.append, cards=cards, now=clock, **kw)
    return monitor, events, clock


USB2 = Card(2, "Device", "USB Audio Device", "003/011")


def test_카드_줄에서_id_를_떼어_읽는다():
    table = parse_card_table(PI_CARDS)
    assert table[2] == Card(2, "Device", "USB Audio Device")
    assert table[0].id == "vc4hdmi0"


def test_감시할_카드는_조각_순서대로_고른다():
    """PortAudio 장치를 이름으로 고르는 순서와 같아야 이어폰이 연 카드와 감시하는 카드가 같다."""
    cards = parse_card_table(PI_CARDS_UNPLUGGED + " 3 [CODEC          ]: USB-Audio - USB Audio CODEC\n"
                             + " 4 [Device         ]: USB-Audio - USB Audio Device\n")
    assert pick_card(cards, HINTS).num == 4, "좁은 조각(usb audio device)에 걸리는 카드가 먼저다"
    assert pick_card(parse_card_table(PI_CARDS_UNPLUGGED), HINTS) is None


def test_빠짐과_같은_번호_돌아옴을_약속한_줄로_한_줄씩_적는다(caplog):
    cards = FakeCards()
    monitor, events, clock = _monitor(cards)
    caplog.set_level(logging.INFO, logger="device.alsa_card")

    assert monitor.poll()
    assert events == [], "처음부터 있던 카드는 사건이 아니다"
    assert "카드 감시 시작: card=2 id=Device (USB Audio Device)" in _lines(caplog)

    cards.text = PI_CARDS_UNPLUGGED
    clock.t += 0.25
    monitor.poll()
    clock.t += 0.25
    monitor.poll()  # 빠진 채 한 번 더 - 또 적지 않는다
    cards.text, cards.usbs = PI_CARDS, {2: "003/016"}  # 다시 붙으면 USB 장치 번호가 바뀐다
    clock.t += 376.75
    monitor.poll()

    assert _lines(caplog)[1:] == ["오디오 장치 빠짐 card=2 id=Device",
                                  "오디오 장치 돌아옴 card=2 id=Device 빠져 있던 시간=377.0s"]
    assert events == [CardEvent(False, USB2),
                      CardEvent(True, Card(2, "Device", "USB Audio Device", "003/016"), USB2, 377.0)]


def test_다른_번호로_돌아오면_전_카드와_새_카드를_같이_넘긴다(caplog):
    cards = FakeCards()
    monitor, events, clock = _monitor(cards)
    caplog.set_level(logging.INFO, logger="device.alsa_card")
    monitor.poll()
    cards.text = PI_CARDS_UNPLUGGED
    monitor.poll()
    cards.text, cards.usbs = PI_CARDS_MOVED, {3: "003/012"}
    clock.t += 3.0
    monitor.poll()

    assert _lines(caplog)[-1] == "오디오 장치 돌아옴 card=3 id=Device 빠져 있던 시간=3.0s"
    back = events[-1]
    assert back.present and back.card.num == 3 and back.before.num == 2


def test_읽는_사이에_뺐다_꽂으면_버스_번호로_가르고_두_줄을_한꺼번에_적는다(caplog):
    """11/10 17:17:13 모양 - USB 장치가 0.73초 만에 다시 붙었다(커널 로그). 읽는 사이에 같은 card2 로 돌아오면 목록만으로는
    아무 일도 없던 것으로 보인다. 그때 스트림은 낡은 채 39.8초 돌았다 (alsa_card.py 머리 표)."""
    cards = FakeCards()
    monitor, events, clock = _monitor(cards)
    caplog.set_level(logging.INFO, logger="device.alsa_card")
    monitor.poll()
    cards.usbs = {2: "003/011"}
    clock.t += 0.25
    monitor.poll()
    assert events == []
    cards.usbs = {2: "003/012"}
    clock.t += 0.25
    monitor.poll()

    assert _lines(caplog)[1:] == ["오디오 장치 빠짐 card=2 id=Device",
                                  "오디오 장치 돌아옴 card=2 id=Device 빠져 있던 시간=0.2s"], "빠져 있던 시간은 읽은 간격(윗값)이다"
    assert [e.present for e in events] == [False, True]


def test_버스_번호를_잠깐_못_읽어도_빠짐으로_치지_않는다(caplog):
    """빠지는 중인 카드는 usbbus 가 빈 글이다 (sound/usb/proc.c chip->shutdown). 그 한 번을 거짓 빠짐으로 적지 않는다."""
    cards = FakeCards()
    monitor, events, _ = _monitor(cards)
    monitor.poll()
    cards.usbs = {}
    monitor.poll()
    cards.usbs = {2: "003/011"}
    monitor.poll()
    assert events == []


def test_띄울_때_없으면_경고하고_꽂으면_감시를_시작한_때부터_잰다(caplog):
    cards = FakeCards(PI_CARDS_UNPLUGGED)
    monitor, events, clock = _monitor(cards)
    caplog.set_level(logging.INFO, logger="device.alsa_card")
    monitor.poll()
    assert events == [CardEvent(False, None)]
    assert "오디오 장치가 없다" in caplog.text and "오디오 장치 빠짐" not in caplog.text, "번호를 모르는 빠짐 줄은 안 쓴다"
    cards.text = PI_CARDS
    clock.t += 12.0
    monitor.poll()
    assert _lines(caplog)[-1] == "오디오 장치 돌아옴 card=2 id=Device 빠져 있던 시간=12.0s"
    assert events[-1].before is None


def test_proc_asound_가_없으면_한_줄_적고_감시를_그친다(caplog):
    cards = FakeCards(None)
    monitor, events, _ = _monitor(cards)
    caplog.set_level(logging.INFO, logger="device.alsa_card")
    assert not monitor.poll()
    assert "카드 감시를 안 한다" in caplog.text and events == []


def test_처음_뒤에_못_읽으면_한_줄_적고_이어_본다(caplog):
    """처음에 읽히던 /proc 을 잠깐 못 읽었다. 감시를 그치면 말없이 꺼진 채 남는다 (!137 리뷰)."""
    cards = FakeCards()
    monitor, events, _ = _monitor(cards)
    monitor.poll()
    cards.text = None
    with caplog.at_level(logging.WARNING, logger="device.alsa_card"):
        assert monitor.poll() and monitor.poll(), "그치지 않는다"
    cards.text = PI_CARDS_UNPLUGGED
    monitor.poll()
    assert caplog.text.count("카드 감시가") == 1 and [e.present for e in events] == [False]


def test_사건을_처리하다_터져도_감시는_이어_간다(caplog):
    cards = FakeCards()
    seen = []

    def boom(event):
        seen.append(event)
        raise RuntimeError("터졌다")

    monitor = CardMonitor(HINTS, boom, cards=cards)
    monitor.poll()
    cards.text = PI_CARDS_UNPLUGGED
    with caplog.at_level(logging.ERROR, logger="device.alsa_card"):
        assert monitor.poll()
    cards.text = PI_CARDS
    assert monitor.poll()
    assert [e.present for e in seen] == [False, True]
    assert "카드 사건을 처리하다 예외가 발생했다" in caplog.text


class Stepper:
    """감시 스레드를 시험이 한 번씩 읽게 한다 (CardMonitor 의 wait 자리). 실제 시간에 기대지 않는다.

    ⚠️ 처음에는 진짜 시간(0.25초 간격, 1초 안에 알았나, sleep 동안 몇 번 읽었나)으로 봤다. 동시 4 잡이 도는 CI 에서
       그런 시험이 흔들려서(!137 1차 파이프라인) 「몇 번째 읽기에서 무엇이 됐나」와 「읽을 때마다 얼마를 자라고 했나」로 바꿨다.

    ready()  띄운 뒤 첫 읽기(사건 처리 · on_tick 까지)가 끝나기를 기다린다
    step(n)  n 번 더 읽게 하고, 그 읽기가 끝나기를 기다린다
    periods  읽기 사이에 자라고 한 간격들. 멈춤 표가 서면 바로 돌아간다
    """

    def __init__(self):
        self._go = threading.Semaphore(0)
        self._done = threading.Semaphore(0)
        self.periods = []

    def wait(self, stop, seconds):
        self.periods.append(seconds)
        self._done.release()
        while not stop.is_set():
            if self._go.acquire(timeout=0.01):  # 멈춤 표를 보려고 짧게 끊어 기다린다. 읽기 박자는 step() 이 정한다
                return stop.is_set()
        return True

    def ready(self):
        assert self._done.acquire(timeout=STEP_S), "감시 스레드가 첫 읽기를 못 끝냈다"

    def step(self, n=1):
        for _ in range(n):
            self._go.release()
            assert self._done.acquire(timeout=STEP_S), "감시 스레드가 읽기를 못 끝냈다"


STEP_S = 10.0  # 한 걸음을 기다리는 한도. 시험이 기대는 값이 아니다 - 걸려 있는 시험을 만들지 않으려는 상한이다


def test_감시_스레드는_읽을_때마다_POLL_S_를_자고_빠짐을_다음_읽기에서_안다():
    """완료 조건 「1초 안에 감지」는 간격으로 선다 - 읽기 사이가 POLL_S(0.25초)이고 빠지면 **다음 읽기**에서 안다.
    추가 조건 「카드가 없는 동안 바쁜 고리 없음」 - 고리를 한 번 돌 때마다 반드시 POLL_S 를 자라고 한다. 빠진 채 20번도 같다.
    """
    cards = FakeCards()
    stepper = Stepper()
    events = []
    monitor = CardMonitor(HINTS, events.append, cards=cards, wait=stepper.wait)
    monitor.start()
    try:
        stepper.ready()
        cards.text = PI_CARDS_UNPLUGGED
        stepper.step()
        assert [e.present for e in events] == [False], "빠진 뒤 첫 읽기에서 안다"
        stepper.step(20)  # 카드가 없는 채 20번 읽는다
        assert len(events) == 1, "빠진 동안 또 알리지 않는다"
    finally:
        assert monitor.stop(timeout=STEP_S)

    assert C.POLL_S <= 0.25, "1초 안에 네 번은 본다"
    assert cards.reads == 22 and stepper.periods == [C.POLL_S] * 22, "읽기 한 번에 잠 한 번 - 자지 않고 도는 길이 없다"


# --- PortAudio 목록 다시 읽기 (S15P31E111-218) --------------------------------------


def _fake_sd(monkeypatch, names):
    calls = []
    module = types.ModuleType("sounddevice")
    module._initialized = 1
    module.query_devices = lambda: [{"name": n} for n in names]

    def _terminate():
        calls.append("terminate")
        module._initialized -= 1

    def _initialize():
        calls.append("initialize")
        module._initialized += 1

    module._terminate, module._initialize = _terminate, _initialize
    monkeypatch.setitem(sys.modules, "sounddevice", module)
    return module, calls


def test_목록이_그_번호의_카드를_아는지_본다(monkeypatch):
    _fake_sd(monkeypatch, ["vc4-hdmi-0: MAI PCM i2s-hifi-0 (hw:0,0)", "USB Audio Device: - (hw:2,0)"])
    pa = PortAudio()
    assert pa.knows(Card(2, "Device", "USB Audio Device"))
    assert not pa.knows(Card(3, "Device", "USB Audio Device")), "card3 으로 돌아왔는데 목록은 hw:2,0 이다"
    assert not pa.knows(Card(2, "EVOLVE20", "Jabra EVOLVE 20 MS")), "그 번호에 딴 카드"


def test_sounddevice_를_아직_안_들였으면_다시_읽을_것이_없다(monkeypatch):
    monkeypatch.delitem(sys.modules, "sounddevice", raising=False)
    pa = PortAudio()
    assert pa.knows(Card(3, "Device", "USB Audio Device"))
    assert pa.reload() is None


def test_열린_스트림이_있으면_다시_읽지_않는다(monkeypatch):
    """Pa_Terminate 는 열린 스트림을 다 닫는다 - 쥔 쪽이 풀린 포인터로 Pa_StopStream 을 부르게 된다 (alsa_card.py 머리)."""
    _, calls = _fake_sd(monkeypatch, [])
    pa = PortAudio()
    pa.opened()
    assert pa.reload() == "열린 스트림이 1개 남아 있다"
    assert calls == []
    pa.closed()
    assert pa.reload() is None
    assert calls == ["terminate", "initialize"]


def test_다시_켜기만_터졌으면_다음에는_끄지_않고_켜기만_한다(monkeypatch):
    module, calls = _fake_sd(monkeypatch, [])
    pa = PortAudio()

    def broken():
        calls.append("initialize 실패")
        raise OSError("Error initializing PortAudio")

    good, module._initialize = module._initialize, broken
    with pytest.raises(OSError):
        pa.reload()
    module._initialize = good
    assert pa.reload() is None
    assert calls == ["terminate", "initialize 실패", "initialize"], "꺼진 PortAudio 를 또 끄지 않는다"


def test_꺼진_PortAudio_는_모르는_것으로_치고_다음에_켜기만_한다(monkeypatch):
    """다시 켜기가 터져 PortAudio 가 꺼진 채다. 진짜 query_devices 는 그때 예외를 낸다 (sounddevice 0.5.6 Pa_GetDeviceCount).
    knows 가 예외를 올려 보내면 감시가 reload 까지 못 가 영영 꺼진 채 남는다 (!137 리뷰) - 모르는 것으로 쳐야 다음 reload 가 켠다."""
    module, calls = _fake_sd(monkeypatch, ["USB Audio Device: - (hw:3,0)"])
    pa = PortAudio()

    def query_devices():
        if module._initialized <= 0:
            raise OSError("Error querying device -1: PortAudio not initialized")
        return [{"name": "USB Audio Device: - (hw:3,0)"}]

    def broken():
        calls.append("initialize 실패")
        raise OSError("Error initializing PortAudio")

    module.query_devices = query_devices
    good, module._initialize = module._initialize, broken
    with pytest.raises(OSError):
        pa.reload()
    module._initialize = good
    card3 = Card(3, "Device", "USB Audio Device")
    assert not pa.knows(card3), "꺼진 채다 - 아는 척하지 않는다"
    assert pa.reload() is None and pa.knows(card3)
    assert calls == ["terminate", "initialize 실패", "initialize"]


def test_스트림을_만드는_동안에는_다시_읽기가_기다린다(monkeypatch):
    _, calls = _fake_sd(monkeypatch, [])
    pa = PortAudio()
    opening = threading.Event()
    release = threading.Event()

    def open_stream():
        with pa.lock:  # DeviceSink.open 이 쥐는 자리
            opening.set()
            release.wait(2.0)

    t = threading.Thread(target=open_stream)
    t.start()
    assert opening.wait(1.0)
    reloader = threading.Thread(target=pa.reload)
    reloader.start()
    time.sleep(0.05)
    assert calls == [], "여는 중에 Pa_Terminate 를 부르면 안 된다"
    release.set()
    t.join(1.0)
    reloader.join(1.0)
    assert calls == ["terminate", "initialize"]


# --- 입력 쪽까지 떴는지 본다 (S15P31E111-241) ---


def test_입력_쪽까지_보라면_입력_채널이_있어야_안다(monkeypatch):
    """꽂은 직후의 목록에는 재생 쪽만 있을 수 있다. 번호만 보면 그 목록을 「안다」고 친다."""
    module, _ = _fake_sd(monkeypatch, [])
    card = Card(2, "Device", "USB Audio Device")
    pa = PortAudio()

    module.query_devices = lambda: [{"name": "USB Audio Device: - (hw:2,0)", "max_input_channels": 0,
                                     "max_output_channels": 2}]
    assert pa.knows(card) and not pa.knows(card, capture=True)

    module.query_devices = lambda: [{"name": "USB Audio Device: - (hw:2,0)", "max_input_channels": 1,
                                     "max_output_channels": 2}]
    assert pa.knows(card) and pa.knows(card, capture=True)

    module.query_devices = lambda: [{"name": "USB Audio Device: - (hw:3,0)", "max_input_channels": 1}]
    assert not pa.knows(card, capture=True), "딴 번호의 입력은 안 친다"


def test_proc_에서_카드에_입력_쪽이_있는지_읽는다(monkeypatch, tmp_path):
    """ssafy-02 의 card2 에는 pcm0c · pcm0p 가 있고, HDMI(card0)에는 pcm0p 뿐이다 (11/13)."""
    (tmp_path / "card2" / "pcm0c").mkdir(parents=True)
    (tmp_path / "card2" / "pcm0p").mkdir()
    (tmp_path / "card0" / "pcm0p").mkdir(parents=True)
    monkeypatch.setattr(C, "CARDS_PATH", tmp_path / "cards")
    cards = C.ProcCards()
    assert cards.captures(2) and not cards.captures(0)
    assert not cards.captures(7), "없는 카드"
