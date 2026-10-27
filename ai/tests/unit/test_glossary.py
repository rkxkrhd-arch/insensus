from interp.mt.glossary import Glossary


def make_glossary(tmp_path):
    path = tmp_path / "glossary.yaml"
    path.write_text("- ko: 무전기\n  en: radio\n- ko: 타워크레인\n  en: tower crane\n- ko: 크레인\n  en: crane\n",
                    encoding="utf-8")
    return Glossary.load(path)


def test_find_returns_only_terms_in_text_longest_first(tmp_path):
    glossary = make_glossary(tmp_path)

    assert glossary.find("신호수는 무전기 채널을 확인해 주세요.", "ko", "en") == [("무전기", "radio")]
    assert glossary.find("타워크레인 조심", "ko", "en") == [("타워크레인", "tower crane"), ("크레인", "crane")]
    assert glossary.find("Check your Radio channel.", "en", "ko") == [("radio", "무전기")]


def test_select_limits_count(tmp_path):
    assert len(make_glossary(tmp_path).select("타워크레인 무전기", "ko", "en", limit=1)) == 1


def test_missing_reports_terms_not_in_translation(tmp_path):
    pairs = make_glossary(tmp_path).find("무전기를 켜 두세요.", "ko", "en")

    assert Glossary.missing("Keep your walkie-talkie on.", pairs) == ["radio"]
    assert Glossary.missing("Keep your radio on.", pairs) == []


def test_missing_file_gives_empty_glossary(tmp_path):
    assert len(Glossary.load(tmp_path / "none.yaml")) == 0
