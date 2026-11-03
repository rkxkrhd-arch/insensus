# main.py: 단말 시작점. control · device 를 함께 import 하는 곳은 여기 하나다 (contract/events.py "패키지 배치와 실행")
#
# 돌려 보기 (backend/ 에서)
#   cd backend && ~/e111/venv-backend/bin/python -m main --name ssafy-02 --gpio
#   화면 앱 서버(httpd.py)가 여기서 같이 뜬다. 그래서 python -m control.node 와 같지 않다
#
# --gpio: 아케이드 버튼(device/gpio_in.py)을 가짜 B 에 붙인다. 누름은 친 /btn 과 같은 길로 간다(fake_b.py). 기본은 꺼짐
# --bundle: 화면 앱 번들 폴더. 기본은 저장소의 frontend/dist (httpd.py BUNDLE)
# --http-port: 화면 앱 서버 포트. 없으면 공통 설정 backend.port, 거기도 없으면 8000.
#   ⚠️ 노트북에서 단말 여러 개를 띄울 때는 이것을 달리 준다. 안 그러면 둘째가 8000 에서 터진다
# ⚠️ 핀 공장(lgpio)이 venv 에 없으면 버튼 없이 돈다 (requirements.txt gpiozero 주석). 노트북도 같다
#
# 루프는 여기가 쥔다. 서버와 node.run 이 한 루프 위에서 번갈아 돈다 (S15P31E111-158)

import argparse
import asyncio
from pathlib import Path

import httpd
from control import node
from device.gpio_in import GpioInput


def parse_args(argv=None):
    extra = argparse.ArgumentParser(add_help=False)
    extra.add_argument("--gpio", action="store_true", help="아케이드 버튼을 붙인다. 기본은 꺼짐")
    extra.add_argument("--bundle", type=Path, default=httpd.BUNDLE, help="화면 앱 번들(frontend 를 빌드한 dist) 폴더")
    # 기본값을 여기서 안 준다. 없으면 공통 설정이 채운다 (control/settings.py COMMON, --host·--port 와 같은 방식)
    extra.add_argument("--http-port", type=int, help="화면 앱 서버 포트. 기본은 공통 설정 backend.port")
    return node.parse_args(argv, parents=[extra])


async def _run(args):
    # 서버를 node.run 보다 먼저 띄운다. 브로커에 못 붙어도 /healthz 는 답한다
    # ⚠️ 단, 브로커 주소가 SYN 을 떨구면 node.run 안의 client.connect 가 같은 루프를 막는다
    #    (paho 기본 연결 제한 5초). 그동안은 /healthz 도 안 답한다 — 노트북 실측 5.14초,
    #    대조군(붙는 주소) 0.13초. 키오스크는 1초마다 20초를 다시 보므로 결국 넘어온다.
    #    푸는 자리는 control/node.py 의 client.connect 다
    server = await httpd.start(args.bundle, args.http_port, args.healthz, device_id=args.name)
    try:
        await node.run(args, buttons=GpioInput if args.gpio else None)
    finally:
        await server.cleanup()  # node 가 끝난 뒤에 닫는다


def main():
    args = parse_args()
    try:
        asyncio.run(_run(args))
    except KeyboardInterrupt:
        pass  # 신호 처리기를 달기 전(시작 직후)의 Ctrl+C. control/node.py main() 과 같다
    node.err("끝")


if __name__ == "__main__":
    main()
