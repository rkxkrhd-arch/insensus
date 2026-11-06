#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""한 줄 변이. 사본의 파일을 한 곳 바꾸고 시험이 fail 하는지 본다. 저장소는 건드리지 않는다.

쓰는 법: python mutations.py <저장소 뿌리> <사본 폴더> <venv python>
브로커 시험까지 돌린다. 단위 시험이 먼저 잡으면 -x 로 멈춘다.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT, COPY, PY = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]

FL = "backend/control/floor_link.py"
FLOOR = "backend/control/floor.py"
NODE = "backend/control/node.py"

MUTATIONS = [
    ("floor: 끊김 회수로 알리지 않고 반납으로 알림", FLOOR,
     "kind = Kind.REVOKE if reason == Reason.DISCONNECT else Kind.RELEASE", "kind = Kind.RELEASE"),
    ("floor_link: disconnect 반납을 안 받음", FL,
     "RELEASE_REASONS = (Reason.SELF.value, Reason.TIMEOUT.value, Reason.DISCONNECT.value)",
     "RELEASE_REASONS = (Reason.SELF.value, Reason.TIMEOUT.value)"),
    ("floor_link: 끊긴 사이 새 승인도 내놓음", FL,
     'held = self.epoch is None or (self.session_id, self.turn) == (data["session_id"], data["turn"])',
     "held = True"),
    ("floor_link: 다시 켠 경우만 내놓음 (연결 끊김은 이어 감)", FL,
     'held = self.epoch is None or (self.session_id, self.turn) == (data["session_id"], data["turn"])',
     "held = self.epoch is None"),
    ("floor_link: 연결 끊김만 내놓음 (다시 켠 경우는 이어 감)", FL,
     'held = self.epoch is None or (self.session_id, self.turn) == (data["session_id"], data["turn"])',
     'held = (self.session_id, self.turn) == (data["session_id"], data["turn"])'),
    ("floor_link: 세션을 안 보고 발언 번호만 비교", FL,
     'held = self.epoch is None or (self.session_id, self.turn) == (data["session_id"], data["turn"])',
     'held = self.epoch is None or self.turn == data["turn"]'),
    ("floor_link: 첫 상태 표시를 안 지움", FL,
     "        self._link_new = False\n        self.epoch = data",
     "        self.epoch = data"),
    ("floor_link: 내놓아도 마이크를 엶", FL,
     "return DeviceStatus.IDLE if given_back else DeviceStatus.SPEAKING", "return DeviceStatus.SPEAKING"),
    ("floor_link: 내놓기 명령을 매번 줌", FL,
     "        self._give_back_unsent = False\n        return RELEASE", "        return RELEASE"),
    ("floor_link: 사유를 self 로 보냄", FL,
     "return RELEASE, self.turn, Reason.DISCONNECT.value", "return RELEASE, self.turn, Reason.SELF.value"),
    ("floor_link: 발언자 검사를 뺌", FL,
     'if self._link_new and held and data["speaker"] == self.me:', "if self._link_new and held:"),
    ("node: 참여자 link_up 을 안 부름", NODE,
     "            else:\n                node.view.link_up()\n", ""),
    ("node: 진행자도 link_up 을 부름", NODE,
     "            else:\n                node.view.link_up()\n", "            node.view.link_up()\n"),
    ("node: 진행자 snapshot 쪽으로만 부름 (참여자 안 부름)", NODE,
     "            else:\n                node.view.link_up()\n",
     "                node.view.link_up()\n"),
    ("node: 내놓기 명령을 안 보냄", NODE,
     "    cmd = node.view.give_back()\n    if cmd:", "    cmd = node.view.give_back()\n    if False:"),
    ("node: 내놓기 명령을 QoS 0 으로 보냄", NODE,
     'client.publish(CMD_FMT.format(node.name), json.dumps(msg, ensure_ascii=False), qos=1)\n        err(f"보냄: {type_} {reason}")',
     'client.publish(CMD_FMT.format(node.name), json.dumps(msg, ensure_ascii=False), qos=0)\n        err(f"보냄: {type_} {reason}")'),
]

TESTS = [
    "backend/control/tests/test_floor.py",
    "backend/control/tests/test_floor_link.py",
    "backend/control/tests/test_device_link.py",
    "backend/control/tests/test_node.py",
]
BROKER = ["backend/control/tests/test_speaker_return_broker.py"]


def fresh():
    if COPY.exists():
        shutil.rmtree(COPY)
    COPY.mkdir(parents=True)
    tar = subprocess.Popen(["tar", "-C", str(ROOT), "--exclude=__pycache__", "-cf", "-", "backend", "infra/scripts/mosquitto"],
                           stdout=subprocess.PIPE)
    subprocess.run(["tar", "-C", str(COPY), "-xf", "-"], stdin=tar.stdout, check=True)
    tar.wait()


def run(paths):
    done = subprocess.run([PY, "-m", "pytest", *paths, "-q", "-x", "--tb=no", "-p", "no:cacheprovider"],
                          cwd=COPY, capture_output=True, text=True)
    lines = [l for l in done.stdout.splitlines() if l.startswith("FAILED") or " passed" in l or " failed" in l or "error" in l.lower()]
    return done.returncode, lines


fresh()
code, lines = run(TESTS + BROKER)
print(f"변이 없음: 종료 코드 {code} {lines[-1:]}", flush=True)
assert code == 0

missed = 0
for name, path, old, new in MUTATIONS:
    fresh()
    target = COPY / path
    text = target.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{name}: 원문 {text.count(old)}곳"
    target.write_text(text.replace(old, new), encoding="utf-8")
    code, lines = run(TESTS)
    where = "단위"
    if code == 0:
        code, lines = run(BROKER)
        where = "브로커"
    caught = code != 0
    missed += not caught
    first = next((l for l in lines if l.startswith("FAILED")), "")
    first = first.replace("FAILED backend/control/tests/", "")[:110]
    print(f"{'잡음' if caught else '못 잡음'} [{where}] {name} :: {first}", flush=True)
print(f"결과: {len(MUTATIONS)}건 중 {len(MUTATIONS) - missed}건 잡음")
