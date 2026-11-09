# test_configured.py: device.info 의 configured 판정 (device/configured.py, S15P31E111-190)
#
# 파일 쪽은 read_config() 결과 사전을 그대로 넣는다. 진짜 파일로 도는 조합표는 tests/test_main.py 에 있다

import pytest

from device.configured import given_args, is_configured


@pytest.mark.parametrize("argv, given", [
    ([], set()),
    (["--name", "ssafy-03"], set()),
    (["--role", "moderator"], {"role"}),
    (["--lang", "en"], {"lang"}),
    (["--role", "moderator", "--lang", "en"], {"role", "lang"}),
    (["--lang=en"], {"lang"}),  # = 로 붙여 쓴 것
    (["--la", "en", "--ro", "participant"], {"role", "lang"}),  # 진짜 파서도 줄임을 받는다
    (["--name", "ssafy-03", "--mic", "--mic-wav", "a.wav", "--log", "--lang", "ko"], {"lang"}),  # 다른 깃발 사이
])
def test_given_args_sees_role_and_lang_only_when_passed(argv, given):
    assert given_args(argv) == given


@pytest.mark.parametrize("argv, from_file, expected", [
    ([], {}, False),
    ([], {"role": "moderator"}, False),
    ([], {"lang": "en"}, False),
    ([], {"name": "ssafy-03", "role": "moderator", "lang": "en"}, True),
    (["--role", "moderator"], {}, False),
    (["--role", "moderator"], {"lang": "en"}, True),
    (["--lang", "en"], {"role": "participant"}, True),  # e111 role 이 role 만 쓰고 언어는 인자로
    (["--role", "moderator", "--lang", "en"], {}, True),
    ([], {"name": "ssafy-03"}, False),  # 단말 번호만으로는 설정된 것이 아니다
])
def test_configured_needs_role_and_lang_each_from_somewhere(argv, from_file, expected):
    assert is_configured(argv, from_file) is expected
