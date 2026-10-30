from metrics import keyword_hits, normalize_en, normalize_ko, score


def test_ko_ignores_spacing_and_punctuation():
    assert normalize_ko("안전모를 꼭, 착용하세요!") == "안전모를꼭착용하세요"
    assert score("ko", ["안전모를 꼭 착용하세요."], "안전모를꼭 착용하세요")["char_edits"] == 0


def test_ko_number_alternatives():
    refs = ["크레인은 10분 후에 작동을 시작합니다.", "크레인은 십 분 후에 작동을 시작합니다."]
    assert score("ko", refs, "크레인은 십분 후에 작동을 시작합니다")["char_edits"] == 0


def test_en_normalization():
    assert normalize_en("We're all done.") == ["we", "are", "all", "done"]
    assert normalize_en("Work starts at 9 a.m.") == ["work", "starts", "at", "9", "am"]
    assert normalize_en("1,000 meters") == ["1000", "meters"]
    assert normalize_en("7:30") == ["7", "30"]


def test_en_wer():
    r = score("en", ["Please stop for a moment."], "please stop for the moment")
    assert (r["word_edits"], r["word_len"]) == (1, 5)


def test_keywords():
    assert keyword_hits("ko", ["안전 교육"], "안전교육은 일곱 시 반에") == (1, [])
    assert keyword_hits("en", ["hard hat", "gloves"], "wear your hard hat") == (1, ["gloves"])
