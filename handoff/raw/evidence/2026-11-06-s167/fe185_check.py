# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""FE -185 보고의 값과 이름을 백엔드 코드에 대조한다. 읽기만 한다.

FE 코드(bc561d5)는 못 읽는다. 그래서 「develop 의 화면 타입 + 보고서가 더했다는 값」을 백엔드 집합과 견준다.
"""
import re
import subprocess
import sys

sys.path[:0] = ["backend", "backend/control/tests"]

from contract.events import ButtonPress, DeviceFault, DeviceState, EndReason, FaultKind, FloorView, MicOpen, RejectReason  # noqa: E402
from control.node import FROM_B, TYPED, Node  # noqa: E402
from device.screen_ws import ScreenServer  # noqa: E402
from test_button_press import ME, MOD, cmd_from, moderator, press, run  # noqa: E402


def show(ref, path):
    return subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True, check=True).stdout


def union(text, name):
    body = re.search(rf"export type {name}\s*=(.*?);", text, re.S).group(1)
    return set(re.findall(r'"([a-z_]+)"', body))


protocol = show("origin/develop", "frontend/src/types/protocol.ts")
back_end = {r.value for r in EndReason}
back_rej = {r.value for r in RejectReason}
fe_end = union(protocol, "EndReason")
fe_rej = union(protocol, "RejectReason")

print("== 값 집합")
print("develop 화면 EndReason 에 없는 백엔드 값:", sorted(back_end - fe_end))
print("develop 화면 RejectReason 에 없는 백엔드 값:", sorted(back_rej - fe_rej))
print("보고서가 더한 뒤 EndReason 같음:", fe_end | {"device_fault"} == back_end)
print("보고서가 더한 뒤 RejectReason 같음:", fe_rej | {"wrong_state"} == back_rej)
report_table = {"device_fault", "timeout", "moderator", "barge_in", "disconnect", "self", "session_end"}
print("보고서 2절 표의 일곱 값 == 백엔드 EndReason:", report_table == back_end)

print("== 무음 상수 (보고서의 정규식)")
pattern = re.compile(r"^SILENCE_LIMIT_S\s*=\s*(\d+(?:\.\d+)?)", re.M)
for ref in ("HEAD", "origin/develop", "origin/be-fix/S15P31E111-168-floor-settings"):
    print(ref, pattern.search(show(ref, "backend/control/device_link.py")).group(1))
print("MicOpen 칸:", [f for f in MicOpen.__dataclass_fields__])


def replay(title, events):
    b, _ = run(moderator(), *events)
    screen = ScreenServer(MOD, "moderator", "ko")
    print(f"== {title}")
    last = None
    for event in b.got:
        screen.handle(event)
        if isinstance(event, (DeviceState, FloorView)):
            body = screen._floor_message()
            if body is None:
                continue
            speaker = (body["payload"].get("currentSpeaker") or {}).get("deviceNo")
            row = (speaker, body["payload"].get("lastEndReason"))
            if row != last:
                print(f"  currentSpeaker {row[0]} · lastEndReason {row[1]}")
                last = row


grant = [(TYPED, "/start"), cmd_from("floor_request"), (TYPED, f"/grant {ME}")]
replay("끼어들기 뒤 진행자 반납", [*grant, press(), press()])
replay("회수 뒤 다음 발언", [*grant, (TYPED, f"/revoke {ME}"), press()])
replay("장치 실패", [*grant, cmd_from("floor_release", turn=1, reason="device_fault")])
replay("진행자 자기 장치 실패", [(TYPED, "/start"), (TYPED, "/btn"), (FROM_B, DeviceFault(FaultKind.MIC_OPEN, 1))])
