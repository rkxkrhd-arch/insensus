# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# demo_run.py: 단말 프로그램(control/node.py)을 데모 B 로 띄운다. 저장소 밖 데모용.
#   python demo_run.py --name ssafy-04 --role participant --lang ko --host 192.168.30.58 --speak-wav ko31.wav
#   python demo_run.py --name ssafy-03 --role participant --lang en --host 192.168.30.58
# --speak-wav 가 있으면 말하는 단말(STT), 없으면 듣는 단말(MT·TTS). 나머지 인자는 node.py 그대로다.
import argparse
import os
import asyncio
import logging
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
AI_SRC = os.environ.get("DEMO_AI_SRC", str(Path.home() / "ai_dev" / "ai" / "src"))  # 노트북 점검은 저장소 ai/src
sys.path[:0] = [str(HERE / "backend"), AI_SRC, str(HERE / "pylib")]

import control.node as node  # noqa: E402
from demo_b import make_demo_b  # noqa: E402

ap = argparse.ArgumentParser(add_help=False)
ap.add_argument("--speak-wav")
ap.add_argument("--out", default=str(HERE / "out"))
demo, rest = ap.parse_known_args()
logging.getLogger("interp").setLevel("WARNING")

node.FakeB = make_demo_b(demo.speak_wav, demo.out)  # run() 이 가짜 B 대신 이것을 만든다. 표준 입력 명령은 그대로
node.main(node.parse_args(rest))
