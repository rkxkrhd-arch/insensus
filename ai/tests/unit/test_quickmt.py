"""quickmt 엔진의 모델 없이 검사할 수 있는 부분: 용어 치환, 조각 풀어 쓰기, 모델 없을 때의 오류."""
import pytest

from interp import create_translator
from interp.common.errors import ModelLoadError
from interp.mt.quickmt import StreamDetokenizer, substitute_terms


def test_substitute_terms_longest_first_and_english_case_insensitive():
    terms = [("크레인", "crane"), ("타워크레인", "tower crane")]
    assert substitute_terms("타워크레인 아래 크레인", terms, "ko") == "tower crane 아래 crane"
    assert substitute_terms("Wear your Hard Hat.", [("hard hat", "안전모")], "en") == "Wear your 안전모."
    assert substitute_terms("그대로", [], "ko") == "그대로"


class _FakeSp:
    """SentencePiece 흉내: ▁ 는 띄어쓰기, 특수 조각은 없음."""

    def decode(self, pieces):
        return "".join(pieces).replace("▁", " ").strip()


def test_stream_detokenizer_emits_only_new_text_and_skips_specials():
    detok = StreamDetokenizer(_FakeSp())
    out = [detok.push(p) for p in ["<s>", "▁Please", "▁wear", "▁a", "▁hard", "▁hat", ".", "</s>"]]
    assert "".join(out) == "Please wear a hard hat." == detok.text
    assert out[0] == "" and out[-1] == ""
    assert out[1] == "Please" and out[2] == " wear"   # 조각마다 새로 늘어난 글자만


def test_missing_model_dir_raises_model_load_error(mock_config, tmp_path):
    cfg = mock_config.with_overrides({"mt": {"engine": "quickmt", "quickmt": {"model_dir": str(tmp_path / "none")}}})
    mt = create_translator(cfg)
    assert mt.name == "quickmt" and mt.max_input_tokens == 128
    with pytest.raises(ModelLoadError):
        mt.load()
