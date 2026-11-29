# fake_b.py: 가짜 백엔드 B. 표준 입력 → Spoken, Play → 표준 출력 (S15P31E111-99)
# 진짜 B(device/)가 붙기 전에 노트북·Pi 에서 손으로 시험할 때 쓴다. node.py 가 기본으로 붙인다.
#
#   표준 입력 한 줄  마이크가 열려 있으면 Spoken 하나, 닫혀 있으면 버린다(진짜 마이크와 같다)
#                  / 로 시작하면 명령. command 로 A 에 그대로 넘긴다. 진짜 B 의 버튼은 contract ButtonPress 로 넘어간다 (-167)
#   /screen …      화면 앱 흉내. 화면 조작 사건(Screen*)을 만들어 B → A 입구로 넘긴다 (-137)
#                  start · end · grant <단말> · revoke <단말> · toggle. toggle 은 마지막 FloorView.turn 을 싣는다
#   CommandResult  거부면 표준 오류에 한 줄 (진짜 B 는 화면에 사유를 보인다, IF-W07)
#   무음 한도       마지막 줄(없으면 연 때)부터 MicOpen.silence_limit_s 가 지나면 SilenceReached 한 번
#   Play           표준 출력에 [보낸 단말] 원문. 번역해야 하면 끝에 (번역 ko→en)
#   StopPlay       표준 오류에 한 줄
#   SessionStarted · SessionEnded  표준 오류에 한 줄 (세션 로그 B-10 자리)
#   버튼           buttons 가 있으면(main.py --gpio) 누름을 친 /btn 과 같은 길로 넘긴다
#   DeviceState    상태가 바뀌면 buttons.state_changed(). 바뀐 직후 누름을 안 받는다 (F-08-R8)
#
# 표준 입력은 따로 스레드에서 읽고 줄을 루프에 넘기기만 한다. 나머지는 루프 스레드에서 돈다.
#   루프 안에서 input() 을 부르면 루프가 멈춰 그동안 받은 발화를 못 찍는다.
#   asyncio.to_thread(input) 은 Ctrl+C 때 끝나지 않는 readline 을 기다리느라 종료가 걸린다
#   (asyncio.run 은 끝날 때 기본 실행기 스레드를 기다린다). 데몬 스레드는 프로세스와 같이 끝난다.
#   그래서 스레드가 루프보다 오래 살 수 있다. 루프가 닫힌 뒤에 온 줄·누름은 버린다(to_loop).

import asyncio
import sys
import threading
import uuid

from contract.events import (
    CommandResult,
    DeviceState,
    FloorView,
    MicClose,
    MicOpen,
    Play,
    ScreenGrant,
    ScreenRevoke,
    ScreenSessionEnd,
    ScreenSessionStart,
    ScreenToggle,
    SessionEnded,
    SessionStarted,
    SilenceReached,
    Spoken,
    StopPlay,
)

SCREEN_HELP = "/screen start · end · grant <단말> · revoke <단말> · toggle"


def err(line):
    print(line, file=sys.stderr, flush=True)


def play_line(play, my_lang):
    line = f"[{play.sender}] {play.text}"
    return f"{line} (번역 {play.lang}→{my_lang})" if play.translate else line


def to_loop(loop, fn, arg):
    """다른 스레드에서 루프 스레드로 넘긴다. 루프가 이미 닫혔으면 버린다. 받을 쪽이 없다 (S15P31E111-145)

    닫혀서 난 RuntimeError 만 버린다. 한 번 닫힌 루프는 다시 열리지 않아서, 예외가 난 뒤에 봐도 경합이 없다.
    """
    try:
        loop.call_soon_threadsafe(fn, arg)
    except RuntimeError:
        if not loop.is_closed():
            raise


class FakeB:
    """command(줄): / 로 시작하는 줄을 A 에 넘긴다. 입력이 끝나면 None 으로 한 번 부른다. 루프 스레드에서 부른다.

    buttons(on_press=…): 핀 입력을 만든다(device/gpio_in.GpioInput). open·close·state_changed 는 루프 스레드에서 부른다.
    """

    def __init__(self, lang, stdin=None, command=None, buttons=None):
        self.lang = lang
        self._stdin = stdin
        self._command = command
        self._make_buttons = buttons
        self._buttons = None
        self._status = None  # 마지막으로 받은 DeviceState.status
        self._to_control = None
        self._turn = None  # 열린 마이크의 발언 번호
        self._limit = None
        self._timer = None
        self._view_turn = 0  # 마지막으로 받은 FloorView.turn. /screen toggle 이 싣는다

    def start(self, to_control):
        self._to_control = to_control
        if self._stdin is not None:
            loop = asyncio.get_running_loop()
            threading.Thread(target=self._read, args=(loop,), daemon=True).start()
        if self._make_buttons is not None:
            loop = asyncio.get_running_loop()
            # on_press 는 gpiozero 스레드에서 불린다. 표준 입력 줄처럼 루프에 넘기기만 한다
            self._buttons = self._make_buttons(on_press=lambda: to_loop(loop, self._command, "/btn"))
            self._buttons.open()  # 핀을 못 열어도 터지지 않고 버튼 없이 돈다 (F-08-R12)

    def handle(self, event):
        match event:
            case MicOpen(turn, limit):
                self._turn, self._limit = turn, limit
                self._wait()
            case MicClose():
                self._turn = None
                self._stop_timer()
            case Play():
                print(play_line(event, self.lang), flush=True)
            case StopPlay(sender):
                err(f"재생 멈춤: {sender}")
            case SessionStarted(session_id):
                err(f"세션 로그 시작: {session_id}")
            case SessionEnded(session_id):
                err(f"세션 로그 끝: {session_id}")
            case DeviceState(status):
                if status != self._status and self._buttons is not None:
                    self._buttons.state_changed()
                self._status = status
            case FloorView():
                self._view_turn = event.turn
            case CommandResult(command, False, reason):
                err(f"화면 조작 거부: {command!r} {reason.value}")

    def close(self):
        self._stop_timer()
        if self._buttons is not None:
            self._buttons.close()

    def _read(self, loop):
        for line in self._stdin:
            text = line.strip()
            if text:  # 빈 줄은 보내지 않는다 (F-01: 빈 결과는 넘기지 않는다)
                to_loop(loop, self._typed, text)
        to_loop(loop, self._command, None)

    def _typed(self, text):
        if text.split()[0] == "/screen":
            self._screen(text)
        elif text.startswith("/"):
            self._command(text)
        elif self._turn is None:
            err("못 보냄: 마이크 닫힘")
        else:
            self._to_control(Spoken(self._turn, self.lang, text, uuid.uuid4().hex, None))
            self._wait()

    def _screen(self, text):
        """/screen … 한 줄을 화면 조작 사건으로 B → A 입구에 넘긴다. 진짜 화면 앱(WebSocket)이 넘기는 길과 같다."""
        match text.split()[1:]:
            case ["start"]:
                event = ScreenSessionStart()
            case ["end"]:
                event = ScreenSessionEnd()
            case ["grant", device]:
                event = ScreenGrant(device)
            case ["revoke", device]:
                event = ScreenRevoke(device)
            case ["toggle"]:
                event = ScreenToggle(self._view_turn)
            case _:
                err(f"모르는 화면 조작: {text} ({SCREEN_HELP})")
                return
        self._to_control(event)

    def _wait(self):
        # 모델 래퍼 계약 v2: 무음 = 지금 − 마지막 글자 시각. 글자가 나올 때마다 처음부터 잰다
        self._stop_timer()
        self._timer = asyncio.get_running_loop().call_later(self._limit, self._silent, self._turn)

    def _silent(self, turn):
        self._timer = None
        if turn == self._turn:
            self._to_control(SilenceReached(turn))  # 개방 한 번에 한 번. 다시 재지 않는다

    def _stop_timer(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
