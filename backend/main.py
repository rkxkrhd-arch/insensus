# main.py: 단말 시작점. control · device 를 함께 import 하는 곳은 여기 하나다 (contract/events.py "패키지 배치와 실행")
#
# 돌려 보기 (backend/ 에서)
#   cd backend && ~/e111/venv-backend/bin/python -m main --name ssafy-02 --gpio
#   --gpio 가 없으면 python -m control.node 와 같다. 나머지 인자도 같다
#
# --gpio: 아케이드 버튼(device/gpio_in.py)을 가짜 B 에 붙인다. 누름은 친 /btn 과 같은 길로 간다(fake_b.py). 기본은 꺼짐
# ⚠️ 핀 공장(lgpio)이 venv 에 없으면 버튼 없이 돈다 (requirements.txt gpiozero 주석). 노트북도 같다

import argparse

from control import node
from device.gpio_in import GpioInput


def parse_args(argv=None):
    gpio = argparse.ArgumentParser(add_help=False)
    gpio.add_argument("--gpio", action="store_true", help="아케이드 버튼을 붙인다. 기본은 꺼짐")
    return node.parse_args(argv, parents=[gpio])


def main():
    args = parse_args()
    node.main(args, GpioInput if args.gpio else None)


if __name__ == "__main__":
    main()
