# configured.py: 화면에 보내는 device.info 의 configured(설정을 마쳤나)를 판정한다 (S15P31E111-190)
#
# 판정: role 과 lang 이 **각각** 명령 인자나 설정 파일 중 한 곳에서 왔으면 true.
#       둘 중 하나라도 기본값(participant · ko)으로 채워졌으면 false.
#       계약상 false 는 「설정 화면을 띄워라」다 (frontend/src/types/protocol.ts:17).
#       ⚠️ 지금 화면 앱은 이 값을 받아 두기만 하고 화면을 고르는 데 안 쓴다 (App.tsx 는 phase 로만 고른다)
#
# ⚠️ 인자와 파일을 합친 뒤(control/settings.py apply_config)에는 기본값으로 채운 것과 구분이 안 된다.
#    그래서 합치기 **전** 값 둘을 받는다 - 명령 인자 목록(argv)과 설정 파일을 읽은 결과.
# ⚠️ 이 파일은 control/ 을 import 하지 않는다 (contract/events.py 「패키지 배치와 실행」).
#    설정 파일은 main.py 가 control/settings.py 의 read_config() 로 읽어 그 결과 사전을 넘긴다.
#    깨진 파일 · 값이 틀린 파일이면 read_config 가 빈 사전을 주므로, 파일 쪽은 없는 것으로 본다.
#
# 왜 파일만 안 보나
#   노트북 시험은 --role · --lang 인자로 띄운다. 파이도 e111 role 명령은 파일에 role 만 쓰고,
#   언어는 backend.env 의 --lang 인자로 줄 수 있다 (infra/scripts/e111, infra/systemd/e111-backend.service)

import argparse

NEEDED = ("role", "lang")  # 둘 다 어딘가에서 와야 설정된 단말이다


def given_args(argv):
    """argv 에 --role · --lang 이 있었으면 그 이름들을 돌려준다. 값은 안 본다 - 틀린 값이면 control/node.py 의 파서가 먼저 멈춘다.

    ⚠️ 글자를 직접 찾지 않고 argparse 로 읽는다. 진짜 파서처럼 `--lang=en` · `--la en`(줄임) 도 받아야 해서다.
    """
    parser = argparse.ArgumentParser(add_help=False)
    for name in NEEDED:
        parser.add_argument(f"--{name}")
    known, _ = parser.parse_known_args(argv)
    return {name for name in NEEDED if getattr(known, name) is not None}


def is_configured(argv, from_file):
    """from_file 은 read_config() 가 준 {인자 이름: 값} 사전이다 (깨진 파일이면 빈 사전)."""
    given = given_args(argv)
    return all(name in given or name in from_file for name in NEEDED)
