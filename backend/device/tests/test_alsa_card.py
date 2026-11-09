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
