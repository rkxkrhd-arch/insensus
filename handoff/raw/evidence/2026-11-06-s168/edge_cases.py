# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""-168 경계 동작을 실제 코드로 돌려 값을 찍는다. 저장소에 넣지 않는다."""
from contract.events import DeviceStatus, EndReason
from control.device_link import DeviceLink
from control.floor import Disconnect, Grant, Reason as FR, Reconnect, Release, Request, Revoke
from control.floor_link import LocalFloor, Moderator
from control.node import Node
from control.pub import make_utterance
from control.receive_filter import Deduper, Turns, judge

MOD, ME, X = "ssafy-01", "ssafy-02", "ssafy-03"


def scene_release_lost():
    """반납 명령이 진행자에게 닿지 않은 경우. 풀리는 길을 본다."""
    print("[A] 본인 반납 명령이 사라짐")
    mod = Moderator(MOD, "e0000001")
    view = LocalFloor(ME)
    view.apply(mod.handle(mod.session_start()))
    mod.handle(Request(ME))
    view.apply(mod.handle(Grant(ME)))
    print("   승인 뒤:", view.status.value)
    print("   버튼 (명령은 사라짐):", view.button()[0], "->", view.status.value)
    view.apply(mod.handle(Request(X)))  # 진행자는 여전히 나를 발언자로 본다
    print("   다른 단말 요청 알림 뒤:", view.status.value, "/ 진행자가 보는 발언자:", mod.floor.speaker)

    cmd = view.button()
    print("   버튼 2:", cmd[0], "->", view.status.value)
    view.apply(mod.handle(Request(ME)))  # 발언자의 요청 = resync
    print("   재요청 처리 뒤:", view.status.value, "/ 진행자가 보는 발언자:", mod.floor.speaker)
    cmd = view.button()
    print("   버튼 3:", cmd[0], "->", view.status.value)
    from control.floor import Cancel
    view.apply(mod.handle(Cancel(ME)))
    print("   취소 처리 뒤:", view.status.value, "/ 진행자가 보는 발언자:", mod.floor.speaker)

    print("   -- 진행자 회수로 푸는 길")
    mod2 = Moderator(MOD, "e0000002")
    v2 = LocalFloor(ME)
    v2.apply(mod2.handle(mod2.session_start()))
    mod2.handle(Request(ME))
    v2.apply(mod2.handle(Grant(ME)))
    v2.button()
    v2.apply(mod2.handle(Revoke(ME)))
    print("   회수 뒤:", v2.status.value, "/ 진행자가 보는 발언자:", mod2.floor.speaker)


def hear(view, turns, deduper, sender, turn, index):
    data = make_utterance(sender, view.session_id, turn, index, "ko", "x")
    got = judge(data, my_device=ME, session_id=view.session_id, deduper=deduper, turns=turns)
    return got.verdict.value, got.reason.value


def scene_receiver_missed_revoke():
    """받는 단말도 같이 끊겨 회수 알림을 못 받고 스냅숏만 받은 경우."""
    print("[B] 받는 단말도 끊겨 회수 알림을 못 받음")
    mod = Moderator(MOD, "e0000001")
    view = LocalFloor(ME)
    turns, deduper = Turns(view), Deduper()

    def take(msg):
        if view.apply(msg):
            deduper.start_session(view.session_id)
            turns.update()

    take(mod.handle(mod.session_start()))
    mod.handle(Request(X))
    take(mod.handle(Grant(X)))
    print("   승인 뒤 X 문장 1:", hear(view, turns, deduper, X, 1, 1))
    view.link_lost()
    mod.handle(Disconnect(X))  # 받는 단말은 이 알림을 못 받는다
    mod.handle(Reconnect(X))
    take(mod.snapshot())
    print("   기억:", turns.get(1), "/ change:", view.change["kind"])
    print("   재접속 뒤 X 문장 2:", hear(view, turns, deduper, X, 1, 2))


def scene_timeout_side():
    """시간 초과 반납은 다음 floor_state 에 마이크를 다시 연다. 본인 반납과 다르다."""
    print("[C] 시간 초과 반납 뒤 같은 발언의 floor_state")

    class B:
        got = []

        def start(self, to_control):
            pass

        def handle(self, event):
            self.got.append(type(event).__name__)

    from contract.events import SilenceReached
    node = Node(ME)
    mod = Moderator(MOD, "e0000001")
    node.take_state(mod.handle(mod.session_start()))
    mod.handle(Request(ME))
    node.take_state(mod.handle(Grant(ME)))
    b = B()
    link = DeviceLink(node, b)
    link.start(lambda e: None)
    link.timeout(SilenceReached(1))
    link.sync()
    node.take_state(mod.handle(Request(X)))  # 반납이 닿기 전 진행자가 낸 상태
    link.sync()
    print("   마이크 사건:", [e for e in b.got if e.startswith("Mic")], "/ 상태:", link.status().value)


scene_release_lost()
scene_receiver_missed_revoke()
scene_timeout_side()
