# device_b.py: 단말 입출력 객체. A 가 부르는 B 쪽 입구다 (S15P31E111-160, -162)
#
# 계약이 정한 셋만 밖으로 낸다 (contract/events.py "B 객체" 절, MR !47 합의).
#   start(to_control)  처음 한 번. to_control 이 B → A 입구다
#   handle(event)      A → B 사건 하나. **받아서 큐에 넣고 바로 돌아온다**
#   close()            끝낼 때 한 번
# 셋 다 A 의 이벤트 루프 스레드에서 불린다. 그래서 handle 안에서 오래 걸리는 일을 하면
# 그동안 단말끼리 주고받는 메시지를 못 받는다.
#
# 돌려 보기 (backend/ 에서)
#   cd backend && python -m main --name ssafy-02 --mic                    # 진짜 마이크 → **단말에서**
#   cd backend && python -m main --name ssafy-02 --mic --mic-wav ko.wav   # 파일로 대신 → 노트북 WSL
#   cd backend && INTERP_PROFILE=pi python -m main --name ssafy-02 --mic --play   # + 받은 발화를 이어폰으로
#
# ⚠️ **윈도에서는 이 명령이 안 돈다.** 마이크 때문이 아니라 단말이 뜨는 자리에서 막힌다.
#    node.run 이 loop.add_signal_handler 를 조건 없이 부르는데(control/node.py:531), 윈도
#    asyncio 는 그 메서드를 안 갖는다 — windows_events.py 가 안 덮어써서 AbstractEventLoop 의
#    NotImplementedError 가 그대로 올라온다 (asyncio/events.py:598, CPython 3.13 원본 확인).
#    ℹ️ 윈도에서 **직접 돌려 본 것은 아니다.** 표준 라이브러리를 읽고 적는다.
#
# ⚠️ 그래서 **진짜 마이크는 단말(파이)에서 본다.** WSL 에서는 USB 오디오가 안 잡히고
#    윈도에서는 단말이 안 뜨므로, 노트북에서 할 수 있는 것은 --mic-wav 까지다.
#    윈도에서 마이크만 따로 보려면 단말 전체가 아니라 어댑터를 띄운다:
#      ..\.venv\Scripts\python -X utf8 -m device.audio_in     (audio_in.py 머리 참고)
#
# ---- -160 이 한 것 ----
#
#   마이크 열기 지시를 받으면 열고, 마이크 닫기 지시를 받으면 닫는다. 블록을 꺼내는 데까지다.
#
# ---- -162 가 하는 것: 재생 ----
#
#   받은 발화(재생 지시)를 옮기고 합성해 이어폰으로 낸다. 번역기·합성기는 밖(main.py --play)에서
#   만들어 받고, **재생 스레드**가 올린다 - 파이에서 합성 모델만 올리는 데 3.8초라(2026-11-04 실측)
#   루프에서 올리면 그동안 MQTT 를 못 받는다. 마이크 작업 스레드와도 따로 둔다: 재생 한 건이
#   6초쯤이라(같은 날 실측) 한 줄에 세우면 그동안 마이크 열기가 밀린다.
#   ⚠️ 모델을 못 올려도 단말은 뜬다. 오류로 적고, 받은 발화는 버린다 - 조용히 버리지 않는다
#
#   이어폰은 **모델을 올린 뒤에** 연다 (티켓 3-2). 표본율을 합성 모델이 정하는데(Supertonic 44100)
#   단말의 USB 카드는 44100·48000 만 받는다. 목 합성기(24000)는 노트북에서는 열리고 단말에서만
#   안 열린다 - 그때도 단말은 뜨고, 오류로 적는다.
#
#   재생 지시 하나는 이렇게 간다 (device/play.py. tools/e2e_demo/listener.py 가 돌려 본 모양이다, 티켓 2-4):
#     옮겨야 하면   번역 조각을 모은다 → 구가 둘 이상 되면 **앞 구를 바로 합성**한다 → 마지막 구는 남긴다
#     아니면        원문을 구로 나눠 합성한다
#     합성 조각마다 ear.write(조각, 발화 번호). **다 옮기기를 기다리지 않는다** - 그래서 첫 소리가 빨리 난다
#   ⚠️ 옮길지 말지는 지시(Play.translate)에 적힌 대로다. 여기서 언어를 견주지 않는다 (계약).
#   ⚠️ 틈(티켓 3-3): 첫 구가 짧으면(소리 1.3초 아래) 둘째 구를 만드는 동안 통이 비어 1.3초쯤 쉰다.
#      ②「쌓인 소리가 모자라면 하나 더 만들고 시작」과 ③「그냥 둔다」 중 사람이 정할 일로 남아 있다.
#      둘 다 play.py 의 Speaking 에 있고 fill_first 하나로 바꾼다. 지금 기본은 ② - 긴 첫 구에는 손해가
#      0 이고 짧을 때만 첫 소리 2.4초를 더 써서 1.3초 틈을 없앤다 (play.py 머리의 파이 실측). 정해지면 고친다
#   한 번에 하나씩이다. 재생 큐·적체 버리기·중단 지시(StopPlay)는 다음 스토리다.
#
# 여기서 안 하는 것 (각각 다른 스토리다)
#   받아 적기        블록을 ASR 에 넘기는 일. _deliver 가 그 자리다
#   무음 한도 도달    무음은 「지금 − 마지막 글자가 나온 시각」으로 재는데(2026-10-25 결정),
#                  글자를 만드는 것이 받아 적기다. 그전에 재면 사람이 말하는 중에 끊긴다.
#                  ⚠️ 그래서 **--mic 로 켠 판에서는 무음 반납이 안 된다.** 알고 간다 —
#                     그 판은 마이크를 보려고 켜는 판이고, 팀 시험은 깃발 없이 가짜 B 로 돈다
#   장치가 빠진 것을 알아채기   마이크는 조용히 죽는다(뽑아도 예외가 발생하지 않는다).
#                            여기서는 「블록 0개」를 경고로 남기는 데까지다
#   버튼 · LED       이 객체에 나중에 얹힌다
#
# ---- ⚠️ 마이크는 **작업 스레드**에서 연다 ----
#
# 계약(contract/events.py "B 객체")이 「느린 일은 B 가 제 스레드에서 한다」로 정했다.
# 2026-11-04 교육장 파이 실측(USB 카드, n=5): 처음 147.1 ms, 그 뒤 중앙값 30.0 ms.
# 루프에서 열면 발화마다 30 ms, 첫 발화에 147 ms 동안 MQTT 를 못 받는다.
#
# ⚠️ MicInput 은 open() 과 close() 를 **한 스레드에서만** 부르기로 되어 있다(락이 없다).
#    여기서는 그 한 스레드가 **작업 스레드**다 — 루프가 아니다. 루프 스레드는 큐에 넣기만 한다.
#
# ---- 지시가 지시를 따라잡는 자리 (조합표) ----
#
# 발언권이 승인되자마자 회수되면 열기와 닫기가 붙어서 온다. 지시 하나마다 스레드를 띄우면
# 그때 순서가 뒤집힌다 — 닫기가 먼저 끝나고 열기가 나중에 끝나면 **마이크가 열린 채로 남는다.**
# 그래서 작업 스레드는 **하나**이고 지시는 **FIFO 큐**로 간다. 루프가 넣은 순서가 그대로 선다.
#
#   먼저 온 지시        따라온 지시        끝난 자리
#   열기(1)           열기(1)           열림 1회. 같은 지시 두 번은 한 번과 같다 (멱등)
#   열기(1)           닫기              닫힘
#   열기(1)           닫기 · 열기(2)     열림(발언 2)
#   열기(1)           열기(2)           ⚠️ 1 을 닫고 2 로 다시 연다. A 는 닫기를 먼저 보내지만,
#                                      빠지더라도 두 발언이 한 개방을 나눠 쓰지 않게 한다
#   닫기              닫기              닫힌 채. 예외가 발생하지 않는다
#   (안 연 상태)       닫기              아무 일도 없다
#   열기(1)           close()           5초 안에 끝나고 마이크는 닫힌다 (아래 "끝내기")
#
# ---- 끝내기 ----
#
# 단말은 끝내라는 신호를 받고 **5초 안에** 스스로 끝나야 한다. 아니면 강제로 종료된다.
# close() 는 작업 스레드에 끝내라고 넣고 _JOIN_S 만큼 기다린다. 그 안에 안 끝나면
# **조용히 지나가지 않고 오류로 남긴다** — 마이크가 열린 채 남은 것을 모르면 안 된다.
# 작업 스레드는 데몬이다. join 이 시간 초과해도 프로세스가 그 스레드 때문에 멈춰 있지 않게.

import logging
import queue
import threading
import time

from contract.events import MicClose, MicOpen, Play
from device.audio_in import BLOCK_BYTES, DeviceSource, MicInput
from device.audio_out import DeviceSink, EarOutput
from device.log_gate import LogGate
from device.play import Speaking, stream_clauses

_log = logging.getLogger(__name__)

# 작업 스레드가 끝나기를 기다리는 시간. 단말에 주어진 5초 안에 넉넉히 든다.
# 파이 실측 2026-11-04: 마이크를 연 채로 끝내도 0.06초다.
_JOIN_S = 2.0
# 재생 스레드는 더 기다린다. ⚠️ Supertonic 은 cancel() 을 받아도 **지금 만들던 구는 끝까지 만든다**
# (2026-11-04 2호기: 구 하나 1.0~1.4초. 래퍼의 콜백 중단이 안 먹는다 - ai 쪽에서 볼 일). 그래서 구 사이에서
# 멈추는데, 긴 구(60자, 소리 3초쯤)는 CPU 가 붐빌 때 2초를 넘길 수 있다. 마이크 스레드(0.06초)에 이어 재고,
# 끊을 때 PUBACK 을 기다리는 1초(node.run)를 더해도 5초 안이다.
_PLAY_JOIN_S = 3.5

_STOP = object()  # 작업 스레드에게 끝내라고 넣는 표. 사건과 섞이지 않게 사건이 아닌 것으로 둔다


class DeviceB:
    """단말 입출력. A 가 start · handle · close 셋으로만 부른다.

    source 를 안 주면 실제 마이크(DeviceSource)다. 노트북 시험에서는 WavSource 를 준다.
    sink 는 표본율을 받아 AudioSink 를 돌려주는 함수다. 안 주면 실제 이어폰(DeviceSink)이다.
    노트북 시험에서는 WavSink 를 만드는 함수를 준다. 함수인 이유: 표본율을 합성 모델을 올린 뒤에야 안다.
    """

    def __init__(self, source=None, *, lang=None, mt=None, tts=None, glossary=None, split=None, sink=None,
                 fill_first=True):
        self._source = source if source is not None else DeviceSource()
        self._fill_first = fill_first  # 첫 소리 시작 규칙. 참이면 티켓 3-3 의 ②, 거짓이면 ③ (play.py)
        self._lang = lang  # 이 단말 사용자의 언어. 옮길 때 도착 언어다 (설정 파일 D-33, main.py 가 준다)
        self._split = split  # 글을 구로 나누는 함수 (interp.tts.split_clauses). 번역 조각을 모아 끊을 때 쓴다
        self._make_sink = sink if sink is not None else DeviceSink
        self._ear = None  # 재생 스레드만 건드린다. 모델을 올린 뒤 _open_ear 가 채운다
        # 재생 (S15P31E111-162). 번역기·합성기 둘 다 있어야 재생 스레드가 선다. 올리는 것은 그 스레드다.
        # 안 주면(--play 없는 판) 재생은 꺼진다 - main.py 가 그것을 띄울 때 한 줄 알린다
        self._mt, self._tts, self._glossary = mt, tts, glossary
        self._plays = queue.Queue()
        self._play_thread = None
        self._drop_gate = LogGate()  # 「모델·이어폰이 없어 재생 지시를 버린다」를 누른다. 발화마다 쌓이지 않게
        self._mic = MicInput(self._source, self._deliver)
        self._commands = queue.Queue()
        self._thread = None
        self._stopping = threading.Event()
        # B → A 입구. 이번 스토리에서는 보낼 것이 없다(받아 적기·무음 한도가 다음 스토리다).
        # 계약이 start 에서 받으라고 정했으므로 받아 둔다.
        self._to_control = None
        # --- 아래는 작업 스레드와 소스 스레드만 건드린다 ---
        self._turn = None  # 열려 있는 개방의 발언 번호. 닫혀 있으면 None
        self._opened_at = None
        self._blocks = 0  # 이번 개방에서 받은 블록 수. 누계가 아니다
        # ⚠️ steps=(1,) · every=0 으로 좁힌다. 이 LogGate 는 소리를 읽는 콜백 안에서 쓰인다.
        #    1·10·100 으로 벌리면 그 I/O 가 다시 입력을 흘린다 (MicInput._consumer_gate 와 같은 자리).
        self._block_gate = LogGate(steps=(1,), every=0)
        # 「USB 사운드카드를 못 찾았다」를 누르는 LogGate. 마이크는 발화마다 여닫으므로
        # 안 누르면 카드가 빠진 채 회의가 도는 동안 발화 한 번에 한 줄씩 쌓인다.
        #
        # ⚠️ 카드가 빠지면 **줄이 둘** 나간다 — DeviceSource 도 제 LogGate 로 「이름 조각에
        #    걸리는 장치가 없다」를 적는다(audio_in.py). 겹치는 것을 알고 둔다. 둘이 말하는
        #    것이 다르기 때문이다: 저쪽은 **고르다 못 찾았다**, 이쪽은 **그래서 무엇으로
        #    열렸나**(이름, 또는 이름조차 못 읽어 입력 장치가 아예 없다). 교육장에서 카드를
        #    뽑고 보니 저쪽 줄만으로는 「기본 입력 장치로 연다」로 읽혀, 없는 장치가 있는 것처럼
        #    보였다 (2026-11-04 대조군). 한 줄로 합치려면 audio_in 쪽을 고쳐야 하는데
        #    그건 이 티켓이 아니다.
        self._device_gate = LogGate()

    # ---- 계약이 정한 셋 (A 의 루프 스레드에서 불린다) ----

    def start(self, to_control):
        """처음 한 번. 작업 스레드를 띄운다."""
        self._to_control = to_control
        if self._thread is not None:
            return  # 두 번 불러도 스레드는 하나다
        self._thread = threading.Thread(target=self._work, name="device-b", daemon=True)
        self._thread.start()
        if self._mt is not None and self._tts is not None:
            self._play_thread = threading.Thread(target=self._play_work, name="device-b-play", daemon=True)
            self._play_thread.start()

    def handle(self, event):
        """A → B 사건 하나. 큐에 넣고 바로 돌아온다. 여는 일은 작업 스레드가 한다."""
        match event:
            case MicOpen() | MicClose():
                self._commands.put(event)
            case Play():
                self._plays.put(event)  # 재생 스레드가 꺼내 간다. 재생 스레드가 없으면(모델 없음) 거기 쌓일 뿐이다
            case _:
                pass  # 나머지(중단 · 단말 상태 · 화면용 발언권 정보 · 명령 결과 · 세션)는 다른 스토리다

    def close(self):
        """끝낼 때 한 번. 작업 스레드를 세우고 마이크를 닫는다. 재생 스레드가 있으면 그것도 세우고 모델을 닫는다."""
        thread, self._thread = self._thread, None
        play_thread, self._play_thread = self._play_thread, None
        if thread is None:
            return  # start() 전이거나 이미 닫았다
        self._stopping.set()  # 큐에 남은 열기·재생 지시를 두 스레드가 건너뛰게
        self._commands.put(_STOP)
        if play_thread is not None:
            self._plays.put(_STOP)
            self._interrupt()  # 합성 중이면 거기서 멈추게. 안 하면 발화 하나(6초)를 다 만들고야 끝난다
        # 둘을 **한 시한**으로 기다린다. 따로 주면 합이 단말에 주어진 5초에 닿는다
        deadline = time.monotonic() + _PLAY_JOIN_S
        thread.join(timeout=_JOIN_S)
        if thread.is_alive():
            # 조용히 지나가면 마이크가 열린 채 남은 것을 아무도 모른다.
            _log.error("작업 스레드가 %.1f초 안에 안 끝났다. 마이크가 열린 채 남았을 수 있다", _JOIN_S)
        if play_thread is not None:
            play_thread.join(timeout=max(0.0, deadline - time.monotonic()))
            if play_thread.is_alive():
                # ⚠️ 이 채로 프로세스가 끝나면 onnxruntime 스레드가 죽으면서 abort 가 난다 (2호기에서 봤다)
                _log.error("재생 스레드가 %.1f초 안에 안 끝났다. 모델을 올리는 중이거나 합성 중일 수 있다", _PLAY_JOIN_S)

    # ---- 작업 스레드 ----

    def _work(self):
        try:
            while True:
                command = self._commands.get()
                if command is _STOP:
                    return
                if self._stopping.is_set():
                    continue  # 끝내는 중에 들어온 지시로 마이크를 다시 열지 않는다
                try:
                    self._apply(command)
                except Exception:
                    # 한 번 실패했다고 스레드를 죽이지 않는다. 장치가 잠깐 점유되면
                    # 여기서 예외가 발생하는데, 다음 발언권에서 다시 열어야 한다.
                    _log.exception("마이크 지시를 처리하다 예외가 발생했다: %r", command)
        finally:
            # 어떤 길로 나가든 마이크는 닫고 나간다. 여기서 예외를 올려 보내면 스레드가
            # 통째로 터지면서 「끝났다」와 구별이 안 된다 — 적어 두고 조용히 나간다
            try:
                self._stop_mic("끝내기")
            except Exception:
                _log.exception("끝내면서 마이크를 닫다 예외가 발생했다")

    def _apply(self, command):
        match command:
            case MicOpen(turn, _):
                self._open_mic(turn)
            case MicClose(reason):
                self._stop_mic(reason.value)

    def _open_mic(self, turn):
        if self._mic.is_open:
            if turn == self._turn:
                return  # 같은 지시가 두 번 왔다. 발언권은 멱등이다
            # 번호가 다르다. 두 발언이 한 개방을 나눠 쓰지 않게 닫고 연다.
            # ⚠️ 닫는 사유를 「끝내기」로 적으면 안 된다 - 끝나는 것이 아니라 다음 발언이다
            self._stop_mic(f"새 발언 {turn}")
        self._turn = turn
        self._blocks = 0
        self._block_gate.clear()  # 지난 개방의 자국이 이번 개방을 누르지 않게
        started = time.monotonic()
        try:
            self._mic.open()  # 실패하면 예외가 올라간다. _work 가 받아 적는다
            self._opened_at = time.monotonic()
            _log.info("마이크 열림 (발언 %d, %.0fms)", turn, (self._opened_at - started) * 1000)
        finally:
            # ⚠️ **열다 예외가 발생해도 적는다.** 카드가 빠진 판에서 파이는 기본 입력 장치가
            #    아예 없어서(-1) 여는 자리에서 예외가 발생한다 — 2026-11-04 교육장 대조군.
            #    이 줄을 open() 뒤에만 두면, 하필 이 줄이 필요한 바로 그 경우에 안 적힌다.
            #    고른 장치 이름은 여는 데 실패해도 남는다 (DeviceSource 독스트링).
            self._note_device()

    def _stop_mic(self, why):
        """마이크를 닫는다. why 는 로그에 그대로 적는 글자다 — 닫기 사유 · 끝내기 · 새 발언."""
        if not self._mic.is_open:
            self._turn = None
            return  # 안 열렸는데 닫으라는 지시. 아무 일도 없다
        turn, self._turn = self._turn, None
        held = time.monotonic() - self._opened_at if self._opened_at is not None else 0.0
        self._mic.close()
        blocks = self._blocks
        if blocks:
            _log.info(
                "마이크 닫힘 (발언 %s, 사유 %s): %.1f초 동안 블록 %d개 · %d바이트",
                turn, why, held, blocks, BLOCK_BYTES,
            )
        else:
            # ⚠️ 「0개」를 성공으로 읽으면 안 된다. 마이크는 뽑혀도 예외가 발생하지 않고
            #    플래그도 안 선다 — 빠진 마이크와 조용한 방이 여기서는 구별되지 않는다.
            #    그래서 0 은 info 가 아니라 경고로 낸다.
            _log.warning(
                "마이크 닫힘 (발언 %s, 사유 %s): %.1f초 동안 블록을 **하나도 못 받았다** "
                "- 마이크가 빠졌거나 다른 장치로 열렸을 수 있다",
                turn, why, held,
            )

    def _note_device(self):
        """USB 사운드카드를 못 찾아 기본 장치로 떨어졌나. 그 값을 읽는 곳이 여기다.

        ⚠️ ok() 가 아니라 clear() 다. ok() 는 settle_s 동안 이어서 멀쩡해야 구간을 닫는데,
        그 값은 1초 watchdog 을 전제로 고른 것이다. 여는 일은 watchdog 이 아니라 **발화마다**
        불려서 10초가 차는 때가 다음 발화로 밀린다 (DeviceSource.start 의 같은 자리).
        """
        fell_back = getattr(self._source, "fell_back_to_default", False)
        name = getattr(self._source, "device_name", None)
        if fell_back:
            if self._device_gate.fail():
                # ⚠️ 「열었다」로 적지 않는다. 이 줄은 여는 데 실패했을 때도 적힌다.
                if name is None:
                    # 이름조차 못 읽었다. 파이에서 카드를 뽑으면 기본 입력 장치가 아예 없어서
                    # (-1) 이 자리가 난다 — 2026-11-04 교육장 대조군. 「이름이 다른 카드가
                    # 잡혔다」와 「입력 장치가 하나도 없다」는 손을 대는 자리가 다르다
                    _log.warning(
                        "USB 사운드카드를 이름으로 못 찾았고 기본 입력 장치의 이름도 못 읽었다 "
                        "- 입력 장치가 하나도 없을 수 있다 (카드가 빠졌나)"
                    )
                else:
                    _log.warning("USB 사운드카드가 아닌 기본 입력 장치를 골랐다: %s", name)
        elif self._device_gate.clear():
            _log.info("USB 사운드카드를 다시 찾았다: %s", name)

    def _interrupt(self):
        """하던 번역·합성을 멈추고 통을 비운다. 루프 스레드에서 부른다 - 래퍼의 cancel() 은 그래도 된다 (계약).

        끝내기와 (다음 스토리의) 중단 지시가 같은 자리다. 이미 장치 손에 넘어간 한 블록은 더 들린다.
        """
        for model in (self._mt, self._tts):
            try:
                model.cancel()
            except Exception:
                _log.exception("멈추라는 말을 못 전했다: %s", model.name)
        ear = self._ear
        if ear is not None:
            ear.stop()

    # ---- 재생 스레드 (S15P31E111-162) ----

    def _play_work(self):
        try:
            if self._load_models():
                self._open_ear()
            while True:
                item = self._plays.get()
                if item is _STOP:
                    return
                if self._stopping.is_set():
                    continue  # 끝내는 중에 들어온 재생 지시는 안 튼다
                try:
                    self._play(item)
                except Exception:
                    # 한 발화가 실패했다고 스레드를 죽이지 않는다. 다음 발화는 받는다
                    _log.exception("재생하다 예외가 발생했다: [%s] %s", item.sender, item.text)
        finally:
            self._close_ear()
            self._close_models()

    def _load_models(self):
        started = time.monotonic()
        try:
            self._mt.load()
            self._tts.load()
        except Exception:
            # 단말은 뜬다. 마이크는 돌고 받은 발화만 소리로 안 난다 - 그것을 아무도 모르면 안 되니 오류로 적는다
            _log.exception("번역·합성 모델을 못 올렸다. 받은 발화는 소리로 안 난다")
            return False
        _log.info("모델 올림 (%s·%s, %dHz, %.1f초)", self._mt.name, self._tts.name, self._tts.samplerate,
                  time.monotonic() - started)
        return True

    def _open_ear(self):
        """이어폰을 연다. 표본율은 합성 모델이 알려 준 값이다."""
        rate = self._tts.samplerate
        sink = self._make_sink(rate)
        ear = EarOutput(sink)
        try:
            ear.open()
        except Exception:
            # 단말에서 목 합성기(24000)로 띄우면 여기서 난다 (USB 카드가 그 값을 안 받는다).
            # 단말은 뜨고 받은 발화만 소리로 안 난다 - 오류로 적는다
            _log.exception("이어폰을 못 열었다 (%dHz). 받은 발화는 소리로 안 난다", rate)
            return
        self._ear = ear
        name = getattr(sink, "device_name", None)  # DeviceSink 만 있다. WavSink 에는 없다
        if getattr(sink, "fell_back_to_default", False):
            # DeviceSink 도 한 줄 적지만(「이름 조각에 걸리는 장치가 없다」) 그 줄만으로는 어디로
            # 열렸는지 모른다. 단말에서 그 길은 HDMI 다 - 끊김 0회로 멀쩡하게 끝나면서 소리만 안 들린다
            _log.warning("USB 사운드카드가 아닌 기본 출력 장치로 열렸다: %s - 단말이면 HDMI 라 이어폰에서 안 들린다", name)
        _log.info("이어폰 열림 (%dHz, %s)", rate, name or type(sink).__name__)

    def _play(self, play):
        """재생 지시 하나. 옮기고(지시에 적힌 대로) 합성해 이어폰 통에 넣는다. 다 넣으면 돌아온다 - 다 들린 것은 아니다."""
        ear = self._ear
        if ear is None or not (self._mt.is_ready and self._tts.is_ready):
            if self._drop_gate.fail():
                _log.warning("재생 지시를 버린다 - 모델이나 이어폰이 안 열렸다 (위 오류): [%s] %s", play.sender, play.text)
            return
        self._drop_gate.clear()
        # 도착 언어. 옮기면 내 언어, 안 옮기면 원문 언어 그대로 (같은 말이라 A 가 translate=False 로 줬다)
        lang = self._lang if play.translate else play.lang
        if lang is None:
            _log.error("내 언어를 모른다 (lang 을 안 받았다). 옮겨야 하는 발화를 버린다: [%s] %s", play.sender, play.text)
            return
        # 발화 번호를 **여기서 받아 쥐고** write 마다 준다. 중단된 발화의 늦은 조각이 이 번호로 걸러진다 (audio_out.py)
        utterance = ear.begin()
        received = time.monotonic()
        speaking = Speaking(lambda clause: self._tts.synthesize(clause, lang), lambda pcm: ear.write(pcm, utterance),
                            self._tts.samplerate, fill_first=self._fill_first)
        pieces = self._mt.translate(play.text, play.lang, lang, self._glossary) if play.translate else [play.text]
        said = []
        try:
            for clause in stream_clauses(pieces, self._split):
                if self._stopping.is_set():
                    break  # 끝내는 중이다. 래퍼의 cancel() 만으로는 다음 구로 넘어가 버린다 (_PLAY_JOIN_S 주석)
                said.append(clause)
                speaking.say(clause)
            speaking.end()
        finally:
            ear.finish()  # 터져도 「여기까지」를 알린다. 안 하면 뒤의 조용함이 끊김으로 세어진다
        made = time.monotonic() - received
        _log.info(
            "재생 [%s] 발언 %d-%d (%s→%s, %s): 구 %d개 (시작 전 쌓은 구 %d개) · 첫 조각 %s · 소리 %.1f초 · "
            "만드는 데 %.2f초 · 끊김 %d회 · %s",
            play.sender, play.turn, play.index, play.lang, lang, "옮김" if play.translate else "그대로",
            speaking.clauses, speaking.held_before_start,
            f"{speaking.started_at - received:.2f}초" if speaking.started_at is not None else "없음",
            speaking.audio_bytes / 2 / self._tts.samplerate, made, ear.playback.starved, " ".join(said),
        )

    def _close_ear(self):
        ear, self._ear = self._ear, None
        if ear is None:
            return
        try:
            ear.close()  # 통을 비우고 장치를 닫는다. 끊긴 횟수는 EarOutput 이 적는다
        except Exception:
            _log.exception("이어폰을 닫다 예외가 발생했다")

    def _close_models(self):
        # close() 는 래퍼 계약(mt/base.py · tts/base.py)에 없다. 가진 엔진(quickmt · gemma)만 부른다
        for model in (self._mt, self._tts):
            close = getattr(model, "close", None)
            if close is None:
                continue
            try:
                close()
            except Exception:
                _log.exception("모델을 닫다 예외가 발생했다: %s", model.name)

    # ---- 소스 스레드 (블록이 오는 자리) ----

    def _deliver(self, pcm):
        """블록 하나. **소스 스레드**에서 불린다.

        ⚠️ 예산은 블록당 20 ms 다. 파이 실측 2026-11-04: 받는 쪽이 25 ms 를 쓰면 199개 중
           126개만 왔다(31회 흘림). 넘기면 늦게 오는 게 아니라 **잃는다.** 그래서 여기서는
           세는 것과 길이 확인만 한다. 받아 적기는 다음 스토리이고, 그것도 여기서 바로
           하지 않고 제 스레드로 넘긴다.

        ⚠️ 이 스레드에서 close() 를 부르면 안 된다 — 소스를 멈추는 일이 바로 이 스레드가
           끝나기를 기다린다. MicInput 이 MicContractError 로 알려 준다. 닫는 일은 작업
           스레드가 한다.
        """
        self._blocks += 1
        if len(pcm) != BLOCK_BYTES and self._block_gate.fail():
            _log.warning("블록 길이가 %d바이트가 아니다: %d바이트", BLOCK_BYTES, len(pcm))
