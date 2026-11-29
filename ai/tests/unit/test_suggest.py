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


# ---- 고른 후보를 앞에 (S15P31E111-239) ----
# 「트레인」 은 세 용어와 다 가깝다. 거리순으로는 크레인 · 타워크레인 · 포크레인 이다.

CRANES = ["크레인", "타워크레인", "포크레인"]


def _cands(suggester, text):
    found = suggester.suggest(text)
    assert len(found) == 1, found
    return [c.term for c in found[0].candidates]


def _wide():
    return Suggester("ko", CRANES, theta=0.5, cand_slack=0.5)   # 세 용어가 다 후보에 들게 넉넉히


def test_before_any_pick_the_candidates_come_in_distance_order():
    order = _cands(_wide(), "트레인 작업을 시작합니다.")
    assert order[0] == "크레인" and set(order) == set(CRANES)


def test_a_picked_candidate_comes_first_the_next_time_the_same_word_is_underlined():
    s = _wide()
    before = _cands(s, "트레인 작업을 시작합니다.")
    last = before[-1]

    s.add_pick("트레인", last)

    after = _cands(s, "트레인 작업을 마칩니다.")
    assert after[0] == last                                  # 지난번에 고른 것이 맨 앞
    assert after[1:] == [t for t in before if t != last]      # 나머지는 원래 순서 그대로


def test_the_one_picked_more_often_comes_before_the_one_picked_less():
    s = _wide()
    s.add_pick("트레인", "포크레인")
    s.add_pick("트레인", "타워크레인")
    s.add_pick("트레인", "타워크레인")
    assert _cands(s, "트레인 작업을 시작합니다.")[:2] == ["타워크레인", "포크레인"]


def test_a_pick_changes_only_the_order_not_which_words_are_underlined():
    """밑줄이 늘면 문장이 보류된다. 고른 기록은 밑줄을 만들지도 없애지도 않고, 후보의 거리도 그대로 둔다."""
    s = _wide()
    texts = ["트레인 작업을 시작합니다.", "사다리가 옵니다.", "크레인이 옵니다.", "트레인과 사다리"]
    before = [[(u.start, u.end, sorted((c.term, c.distance) for c in u.candidates)) for u in s.suggest(t)] for t in texts]

    s.add_pick("트레인", "포크레인")
    s.add_pick("사다리", "크레인")       # 밑줄이 없던 말을 골랐다고 해도 (있을 수 없지만) 밑줄이 생기지 않는다

    after = [[(u.start, u.end, sorted((c.term, c.distance) for c in u.candidates)) for u in s.suggest(t)] for t in texts]
    assert after == before


def test_a_pick_for_one_word_does_not_reorder_another_word():
    s = Suggester("ko", CRANES, theta=0.5, cand_slack=0.5)
    other_before = _cands(s, "트래인 작업을 시작합니다.")
    s.add_pick("트레인", "포크레인")
    assert _cands(s, "트래인 작업을 시작합니다.") == other_before   # 「같은 말」 일 때만이다


def test_picks_given_at_load_are_remembered_and_blank_or_zero_ones_are_ignored(tmp_path):
    glossary = tmp_path / "glossary.yaml"
    glossary.write_text("".join(f"- ko: {t}\n" for t in CRANES), encoding="utf-8")
    fresh = load_suggester("ko", [glossary], theta=0.5, cand_slack=0.5)
    last = _cands(fresh, "트레인 작업을 시작합니다.")[-1]

    again = load_suggester("ko", [glossary], theta=0.5, cand_slack=0.5,
                           picks=[("트레인", last, 3), ("", "크레인", 1), ("트레인", "", 1), ("트레인", "크레인", 0)])

    assert _cands(again, "트레인 작업을 시작합니다.")[0] == last
