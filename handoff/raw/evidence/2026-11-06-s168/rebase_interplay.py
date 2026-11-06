# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# rebase 뒤 -167 입구와 !87 동작이 만나는 곳을 돌려 본다. 저장소 밖. 시험이 아니라 관찰 기록이다.
# 돌려 보기: 워크트리에서 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=backend:backend/control/tests .venv/bin/python <이 파일>
import contextlib
import io

import test_button_press as t
from contract.events import ButtonPress, CommandResult, DeviceFault, FaultKind, MicClose, MicOpen, ScreenSessionStart, SilenceReached
from control.floor_link import FLOOR_STATE, MODERATOR
from control.node import FROM_B, LINK_UP, TYPED, Node


class PreConnect(Node):
    """켜진 직후의 단말. 시험 도우미 run() 이 넣는 link_down=False 한 번만 무시한다."""

    def __setattr__(self, name, value):
        if name == "link_down":
            writes = self.__dict__.get("_writes", 0)
            object.__setattr__(self, "_writes", writes + 1)
            if writes == 1:
                return  # 0번째는 __init__ 의 True, 1번째는 run() 의 False
        object.__setattr__(self, name, value)


def show(title, node, *events):
    out = io.StringIO()
    with contextlib.redirect_stderr(out):
        b, client = t.run(node, *events)
    print(f"[{title}]")
    print("  link_down 끝:", node.link_down)
    print("  보낸 명령:", t.cmds(client), "· floor_state:", len(client.sent(FLOOR_STATE)))
    print("  결과:", t.results(b))
    print("  마이크:", [type(e).__name__ for e in b.of(MicOpen, MicClose)])
    print("  stderr:", [l for l in out.getvalue().splitlines() if l.startswith("그대로")])


print("## 첫 접속 전 (link_down 초기값이 살아 있다)")
show("참여자 화면 신청, 접속 전", PreConnect(t.ME), t.press(t.REQUEST))
show("참여자 물리 버튼, 접속 전", PreConnect(t.ME), t.press())
show("참여자 floor_state 는 왔지만 LINK_UP 전", PreConnect(t.ME), t.IDLE, t.press(t.REQUEST))
show("참여자 LINK_UP 뒤 화면 신청", PreConnect(t.ME), (LINK_UP, "Success"), t.IDLE, t.press(t.REQUEST))
mod = lambda: PreConnect(t.MOD, role=MODERATOR, epoch=t.EPOCH)
show("진행자 물리 버튼, 접속 전", mod(), t.press())
show("진행자 화면 세션 시작, 접속 전", mod(), (FROM_B, ScreenSessionStart()))
show("진행자 LINK_UP 뒤 화면 세션 시작", mod(), (LINK_UP, "Success"), (FROM_B, ScreenSessionStart()))

print("\n## 반납 뒤, 반납이 닿기 전에 낸 floor_state (seq 2, 아직 나를 발언자로 둔다)")
stale = t.state(2, speaker=t.ME)
show("물리 버튼 반납", Node(t.ME), t.SPEAKING, t.press(), stale)
show("화면 반납", Node(t.ME), t.SPEAKING, t.press(t.RELEASE), stale)
show("화면 취소로 반납", Node(t.ME), t.SPEAKING, t.press(t.CANCEL), stale)
show("무음 반납 (!87 이 고치지 않은 경로)", Node(t.ME), t.SPEAKING, (FROM_B, SilenceReached(5)), stale)
show("장치 실패 반납 (-167 이 더한 경로)", Node(t.ME), t.SPEAKING, (FROM_B, DeviceFault(FaultKind.MIC_OPEN, 5)), stale)
