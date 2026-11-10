"""사용자가 고른 오인식 교정을 의심 단어 사전에 되먹인다 (S15P31E111-208)."""
import pytest

from interp.asr.suggest import Suggester, load_suggester


def _top(suggester, text):
    """문장에서 의심 단어 하나의 (들은 말, 1등 후보, 거리). 밑줄이 없으면 None."""
    found = suggester.suggest(text)
    if not found:
        return None
    assert len(found) == 1, found
    u = found[0]
    return u.heard, u.candidates[0].term, u.candidates[0].distance


def test_add_misheard_underlines_a_far_word_with_distance_zero():
    s = Suggester("ko", ["크레인"])
    assert _top(s, "사다리가 옵니다.") is None  # 소리가 멀어 밑줄이 없다

    s.add_misheard("사다리", "크레인")

    assert _top(s, "사다리가 옵니다.") == ("사다리", "크레인", 0.0)


def test_add_misheard_with_a_term_not_in_the_glossary_offers_it():
    s = Suggester("ko", ["크레인"])

    s.add_misheard("우전기", "운전기사")

    assert _top(s, "우전기가 왔습니다.") == ("우전기", "운전기사", 0.0)
    assert "운전기사" in s.terms


def test_add_misheard_same_pair_twice_offers_one_candidate():
    s = Suggester("ko", ["크레인"])
    s.add_misheard("사다리", "크레인")
    s.add_misheard("사다리", "크레인")

    [u] = s.suggest("사다리가 옵니다.")
    assert [c.term for c in u.candidates] == ["크레인"]


def test_add_misheard_ignores_blank_input():
    s = Suggester("ko", ["크레인"])
    s.add_misheard("", "크레인")
    s.add_misheard("사다리", " ")
    assert _top(s, "사다리가 옵니다.") is None


def test_load_suggester_extra_misheard_is_active_from_the_start(tmp_path):
    glossary = tmp_path / "glossary.yaml"
    glossary.write_text("- ko: 크레인\n  en: crane\n", encoding="utf-8")

    s = load_suggester("ko", [glossary], extra_misheard=[("사다리", "크레인"), ("우전기", "운전기사")])

    assert _top(s, "사다리가 옵니다.") == ("사다리", "크레인", 0.0)
    assert _top(s, "우전기가 왔습니다.") == ("우전기", "운전기사", 0.0)


@pytest.mark.parametrize("text", ["크레인이 옵니다.", "안전모를 쓰세요."])
def test_add_misheard_does_not_touch_other_sentences(text):
    s = Suggester("ko", ["크레인", "안전모"])
    s.add_misheard("사다리", "크레인")
    assert s.suggest(text) == []


def test_a_pick_keeps_the_glossary_context_after_a_restart_too(tmp_path):
    """misheard_ctx 로 뜬 후보를 골라도 문맥 조건은 남는다. 실행 중(add_misheard)과 다시 켠 뒤(extra_misheard)가 같다."""
    glossary = tmp_path / "glossary.yaml"
    glossary.write_text("- ko: 자재\n  misheard_ctx: [자세]\n  context: [옮기]\n", encoding="utf-8")
    live = load_suggester("ko", [glossary])
    live.add_misheard("자세", "자재")
    boot = load_suggester("ko", [glossary], extra_misheard=[("자세", "자재")])

    for s in (live, boot):
        assert _top(s, "자세 옮기세요.") == ("자세", "자재", 0.0)
        assert s.suggest("자세를 낮추세요.") == []


def test_add_misheard_matches_a_heard_span_with_a_space():
    """picked 로 오는 들은 말은 text[start:end] 그대로라 띄어쓰기가 들어 있을 수 있다 ("수신 호")."""
    s = Suggester("ko", ["크레인"])
    s.add_misheard("사 다리", "크레인")
    assert _top(s, "사 다리가 옵니다.") == ("사 다리", "크레인", 0.0)


def test_a_new_term_from_add_misheard_is_also_a_distance_candidate():
    """사전에 없던 용어는 후보 색인에도 들어간다. 비슷하게 들린 다른 말에도 후보로 뜬다."""
    s = Suggester("ko", ["크레인"])
    s.add_misheard("우전기", "운전기사")
    assert [(u.heard, u.candidates[0].term) for u in s.suggest("운전기서가 왔습니다.")] == [("운전기서", "운전기사")]
