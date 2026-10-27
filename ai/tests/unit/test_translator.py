"""MT 래퍼가 계약 v2 3절의 모양대로 도는지 (목 엔진 + 토큰 예산 + 실제 엔진 객체의 상태)."""
import threading
import time

import pytest

from interp import Glossary, NotReady, create_translator
from interp.common.errors import InvalidInputError
from interp.mt.prompt import PROMPT_VERSION, build_prompt, fit_prompt


def test_mock_streams_pieces_that_join(mock_config):
    mt = create_translator(mock_config)
    mt.load()
    pieces = list(mt.translate("안전모를 꼭 착용하세요.", "ko", "en"))

    assert len(pieces) > 1
    assert "".join(pieces) == "[en] 안전모를 꼭 착용하세요."
    assert mt.translate_text("안전모를 꼭 착용하세요.", "ko", "en") == "[en] 안전모를 꼭 착용하세요."


def test_not_ready_and_empty_input(mock_config):
    mt = create_translator(mock_config)
    with pytest.raises(NotReady):
        list(mt.translate("x", "ko", "en"))
    mt.load()
    with pytest.raises(InvalidInputError):
        list(mt.translate("   ", "ko", "en"))


def test_cancel_from_another_thread_stops_stream(mock_config):
    mt = create_translator(mock_config.with_overrides({"mt": {"mock": {"latency_s": 0.05}}}))
    mt.load()
    got = []
    text = " ".join(["word"] * 40)  # 조각 40개 × 0.05초 = 2초짜리
    th = threading.Thread(target=lambda: got.extend(mt.translate(text, "en", "ko")))
    th.start()
    time.sleep(0.2)
    mt.cancel()
    th.join(timeout=2)

    assert not th.is_alive() and 0 < len(got) < 40
    assert mt.translate_text("again", "en", "ko") == "[ko] again"  # 같은 래퍼를 이어서 쓸 수 있다


def test_reports_token_limit_and_counts(mock_config):
    mt = create_translator(mock_config)
    mt.load()

    assert mt.max_input_tokens == 128
    assert mt.count_tokens("안전모를 꼭 착용하세요.", "ko", "en") > 0


def test_glossary_terms_go_into_prompt_longest_first_max_five(tmp_path, mock_config):
    path = tmp_path / "g.yaml"
    path.write_text("".join(f"- ko: 용어{i}\n  en: term{i}\n" for i in range(7)) + "- ko: 타워크레인\n  en: tower crane\n",
                    encoding="utf-8")
    mt = create_translator(mock_config)
    mt.load()
    text = "타워크레인 " + " ".join(f"용어{i}" for i in range(7))
    terms = mt.select_terms(text, "ko", "en", Glossary.load(path))

    assert len(terms) == 5 and terms[0] == ("타워크레인", "tower crane")  # 긴 것 우선, 최대 5개
    prompt = build_prompt(text, "ko", "en", terms)
    assert "Terms: 타워크레인 -> tower crane; " in prompt
    assert PROMPT_VERSION == "v2"


def test_prompt_without_terms_equals_v1():
    assert build_prompt("안녕", "ko", "en") == "Translate the following Korean text into English.\nOutput only the translation.\n\n안녕"


def test_fit_prompt_drops_shortest_terms_until_within_budget():
    terms = [("타워크레인", "tower crane"), ("무전기", "radio"), ("비계", "scaffolding")]
    count = lambda p: len(p)  # 글자 수를 토큰 수로 친다
    full = len(build_prompt("x", "ko", "en", terms))

    _prompt, kept, n = fit_prompt("x", "ko", "en", terms, count, limit=full)
    assert kept == terms and n == full                       # 예산 안이면 그대로

    _prompt, kept, n = fit_prompt("x", "ko", "en", terms, count, limit=full - 1)
    assert kept == terms[:2] and n < full                    # 짧은 것(비계)부터 뺀다

    _prompt, kept, n = fit_prompt("x", "ko", "en", terms, count, limit=10)
    assert kept == [] and n > 10                             # 다 빼도 넘으면 그대로 간다


def test_gemma_object_without_model(mock_config):
    mt = create_translator(mock_config.with_overrides({"mt": {"engine": "gemma"}}))

    assert mt.name == "gemma" and mt.max_input_tokens == 128 and mt.is_ready is False
    with pytest.raises(NotReady):
        list(mt.translate("x", "ko", "en"))
    mt.cancel()  # 생성 중이 아니면 아무 일도 없다
