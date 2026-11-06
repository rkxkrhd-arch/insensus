# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""진행자 1 + 참여자 1 을 전용 mosquitto 에 실제로 붙여 ButtonPress · DeviceFault 를 B → A 입구로 넣어 본다.

저장소에 넣지 않는 1회용이다. 공유 브로커(1883)는 쓰지 않는다.
진행자 쪽 B 는 진짜 ScreenServer 에 사건을 그대로 넘겨, 화면에 내려갈 봉투(lastEndReason)까지 본다.
"""
import asyncio
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from contract.events import (
    ButtonIntent,
    ButtonPress,
    CommandResult,
    DeviceFault,
    DeviceState,
    DeviceStatus,
    FaultKind,
    FloorView,
    MicClose,
    MicOpen,
    RejectReason,
    ScreenGrant,
    ScreenSessionStart,
)
from control.device_link import DeviceLink
from control.floor_link import MODERATOR, PARTICIPANT
from control.node import FROM_B, Node, consume, make_client
from control.presence import prepare
from device.screen_ws import ScreenServer

MOD, PART = "ssafy-81", "ssafy-82"
T0 = time.monotonic()
failures = []


def line(text):
    print(f"[{time.monotonic() - T0:6.3f}] {text}", flush=True)


def check(what, ok, got=""):
    line(f"{'통과' if ok else '실패'}: {what} {got}")
    if not ok:
        failures.append(what)


class B:
    def __init__(self, name, screen=None):
        self.name, self.screen = name, screen
        self.got, self.to_control = [], None

    def start(self, to_control):
        self.to_control = to_control

    def handle(self, event):
        self.got.append(event)
        if self.screen is not None and isinstance(event, (DeviceState, FloorView)):
            self.screen.handle(event)

    def close(self):
        pass

    def of(self, *types):
        return [e for e in self.got if isinstance(e, types)]

    @property
    def status(self):
        states = self.of(DeviceState)
        return states[-1].status if states else None

    @property
    def view(self):
        views = self.of(FloorView)
        return views[-1] if views else None


async def until(what, cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            check(what, True)
            return
        await asyncio.sleep(0.005)
    check(what, False, "(시간 초과)")


async def settle():
    await asyncio.sleep(0.15)


async def device(name, role, b, port):
    loop = asyncio.get_running_loop()
    inbox = asyncio.Queue()

    def put(event):
        loop.call_soon_threadsafe(inbox.put_nowait, event)

    node = Node(name, role, "ko")
    client = make_client(name, put, role, "ko", (1, 2))
    props = prepare(client, name, 1, 30)
    client.connect("127.0.0.1", port, keepalive=5, properties=props)
    client.loop_start()
    link = DeviceLink(node, b)
    link.start(lambda event: put((FROM_B, event)))
    return node, client, asyncio.create_task(consume(inbox, node, client, link))


def rejected(b):
    return [r.reason for r in b.of(CommandResult)]


async def scenario(port):
    screen = ScreenServer(MOD, MODERATOR, "ko")
    mod_b, part_b = B(MOD, screen), B(PART)
    _, mod_client, mod_task = await device(MOD, MODERATOR, mod_b, port)
    await until("진행자 접속", lambda: mod_b.status == DeviceStatus.SESSION_WAIT)
    _, part_client, part_task = await device(PART, PARTICIPANT, part_b, port)
    await until("참여자 세션 대기", lambda: part_b.status == DeviceStatus.SESSION_WAIT)

    part_b.to_control(ButtonPress(ButtonIntent.REQUEST))
    await until("세션 전 화면 신청은 no_session", lambda: rejected(part_b) == [RejectReason.NO_SESSION])

    mod_b.to_control(ScreenSessionStart())
    await until("세션 시작, 참여자 대기", lambda: part_b.status == DeviceStatus.IDLE)

    part_b.to_control(ButtonPress(ButtonIntent.REQUEST))
    await until("화면 신청 → 진행자 대기열", lambda: mod_b.view.queue == (PART,))
    part_b.to_control(ButtonPress(ButtonIntent.REQUEST))
    await settle()
    check("화면 신청 두 번째는 wrong_state, 대기열 그대로", rejected(part_b)[-1] == RejectReason.WRONG_STATE and mod_b.view.queue == (PART,))

    part_b.to_control(ButtonPress(ButtonIntent.CANCEL))
    await until("화면 취소 → 대기열 비움", lambda: mod_b.view.queue == () and part_b.status == DeviceStatus.IDLE)
    part_b.to_control(ButtonPress(ButtonIntent.CANCEL))
    await settle()
    check("취소 두 번째는 wrong_state, 요청으로 뒤집히지 않음", rejected(part_b)[-1] == RejectReason.WRONG_STATE and mod_b.view.queue == ())

    before = len(part_b.of(CommandResult))
    part_b.to_control(ButtonPress())
    await until("물리 버튼 → 진행자 대기열", lambda: mod_b.view.queue == (PART,))
    check("물리 버튼에는 결과 없음", len(part_b.of(CommandResult)) == before)

    mod_b.to_control(ScreenGrant(PART))
    await until("승인 → 참여자 마이크 열림", lambda: part_b.status == DeviceStatus.SPEAKING and bool(part_b.of(MicOpen)))
    turn = part_b.of(MicOpen)[-1].turn

    part_b.to_control(ButtonPress(ButtonIntent.RELEASE, turn + 9))
    await settle()
    check("번호 다른 종료는 stale_turn, 발언 유지", rejected(part_b)[-1] == RejectReason.STALE_TURN and mod_b.view.speaker == PART)

    part_b.to_control(DeviceFault(FaultKind.STT_LOAD, None))
    await settle()
    check("번호 없는 장치 실패는 반납 안 함", mod_b.view.speaker == PART and not part_b.of(MicClose))

    part_b.to_control(DeviceFault(FaultKind.MIC_OPEN, turn))
    await until("장치 실패 → 진행자 화면 사유", lambda: mod_b.view.speaker is None and mod_b.view.reason is not None)
    check("사유 device_fault · 끝난 단말", (mod_b.view.ended, mod_b.view.reason.value) == (PART, "device_fault"))
    check("참여자 마이크 닫기 사유", part_b.of(MicClose)[-1].reason.value == "device_fault")
    body = screen._floor_message()
    check("화면 봉투 lastEndReason", body["payload"].get("lastEndReason") == "device_fault", repr(body["payload"].get("lastEndReason")))

    part_b.to_control(ButtonPress())
    await until("실패 뒤 다시 신청", lambda: mod_b.view.queue == (PART,))
    mod_b.to_control(ScreenGrant(PART))
    await until("다시 승인", lambda: part_b.status == DeviceStatus.SPEAKING)
    part_b.to_control(ButtonPress(ButtonIntent.CANCEL))
    await until("발언 중 화면 취소 → 반납", lambda: mod_b.view.speaker is None and mod_b.view.reason.value == "self")

    before = len(mod_b.of(CommandResult))
    mod_b.to_control(ButtonPress())
    await until("진행자 물리 버튼 → 진행자 발언", lambda: mod_b.view.speaker == MOD)
    check("진행자 물리 버튼에는 결과 없음", len(mod_b.of(CommandResult)) == before)
    mod_b.to_control(ButtonPress(ButtonIntent.REQUEST))
    await settle()
    check("진행자 화면 신청은 wrong_state", rejected(mod_b)[-1] == RejectReason.WRONG_STATE and mod_b.view.speaker == MOD)

    for client in (part_client, mod_client):
        client.loop_stop()
        client.disconnect()
    for task in (part_task, mod_task):
        task.cancel()
    await asyncio.gather(part_task, mod_task, return_exceptions=True)


def main():
    mosquitto = shutil.which("mosquitto", path="/usr/sbin:/usr/bin")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with tempfile.TemporaryDirectory() as tmp:
        conf = Path(tmp) / "m.conf"
        conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\n")
        proc = subprocess.Popen([mosquitto, "-c", str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(200):
                with socket.socket() as s:
                    if s.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.02)
            line(f"전용 mosquitto {port} (공유 1883 안 씀)")
            asyncio.run(scenario(port))
        finally:
            proc.terminate()
            proc.wait(timeout=3)
    print(f"---- 실패 {len(failures)}건: {failures}", flush=True)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
