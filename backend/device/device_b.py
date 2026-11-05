# device_b.py: 단말 입출력 객체. A 가 부르는 B 쪽 입구다 (S15P31E111-160 · -161 · -162 · -163)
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
#   INTERP_PROFILE=mock 을 붙이면 모델 없이 대본 문장이 나온다 (ai/src/interp/asr/mock.py)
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
# ---- -160·-161 이 하는 것: 마이크와 받아 적기 ----
#
#   마이크 열기 지시를 받으면 열고, 블록을 받아 적는 쪽에 먹이고, 문장이 확정될 때마다
#   Spoken 을 A 에 올린다. 무음이 한도에 닿으면 SilenceReached 를 한 번 올린다.
#   마이크 닫기 지시를 받으면 닫는다.
#
#   받아 적는 쪽은 device/asr_in.py, 무음을 재는 자리는 device/silence.py 다.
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
# ---- -163 이 하는 것: 화면 앱 ----
#
#   화면 앱(Chromium 키오스크)이 WebSocket 으로 붙는 자리를 들고 있는다. 안은
#   device/screen_ws.py 이고, 이 파일이 하는 일은 **들고 있다가 넘겨 주는 것**뿐이다.
#
#     A 에게서 받은 사건    handle() 이 하나도 빼지 않고 화면 서버에 넘긴다
#     받아 적은 문장        _on_text 가 A 에 올리면서 화면에도 올린다 (자기 발화 · 받아 적힌 글)
#     화면이 누른 것        화면 서버가 _send 로 올린다 - 받아 적은 문장과 **같은 입구**다
#     끝낼 때              close() 가 **맨 먼저** 화면을 닫는다 (아래 close 주석)
#
#   ⚠️ 스레드가 늘지 않는다. 화면 서버는 A 의 asyncio 루프 위에서 돈다.
#   ⚠️ 라우트(/ws)를 거는 것은 이 파일이 아니다. 화면 앱을 내주는 HTTP 서버가 main.py 에서
#      서므로 거기서 `device.screen.attach(app)` 로 단다.
#
# 여기서 안 하는 것 (각각 다른 스토리다)
#   재생 큐 · 중단 지시          한 번에 하나씩이다 (StopPlay 는 다음 스토리)
#   발화 번역문을 화면에          원문만 내린다 (screen_ws.py 머리 "빈 칸")
#   참여자가 화면에서 누른 것      계약에 사건이 없다. 누가 판정할지가 정해진 뒤다
#   빈 결과 거르기              받아 적는 쪽이 이미 한다 (asr_in.py 머리)
#   모델을 단말에 깔기           지금은 저장소의 ai/src 를 경로에 끼워 쓴다 (asr_in.py 머리)
#   장치가 빠진 것을 알아채기     마이크는 조용히 죽는다(뽑아도 예외가 발생하지 않는다).
#                            여기서는 「블록 0개」를 경고로 남기는 데까지다
#   버튼 · LED                 이 객체에 나중에 얹힌다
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
# ---- 스레드 여섯이 이 객체를 만진다 ----
#
#   루프 스레드        start · handle · close. 큐에 넣고 바로 돌아온다
#                    ⚠️ **화면 서버도 여기서 돈다** (-163) - WebSocket 처리기 · 화면마다 쓰는
#                      작업 · 1초 주기 전송. 스레드가 아니라 같은 루프 위의 작업들이다
#   작업 스레드        device-b. 받아 적는 모델 올리기 · 마이크 여닫기 · 받아 적는 쪽 start/stop
#   재생 스레드        device-b-play. 번역·합성 모델 올리기 · 이어폰 · 받은 발화 하나씩 (-162)
#   소스 스레드        _deliver - 블록 하나를 세고 받아 적는 쪽에 먹인다
#   받아 적는 쪽 스레드   _on_text - 문장 하나. 여기서 A 를 바로 부르면 안 된다
#   무음 재는 스레드     _on_silence - 한도에 닿았다 (device/silence.py)
#
# ⚠️ **작업 스레드와 재생 스레드를 갈라 둔 이유가 서로 다르다.** 작업 스레드는 마이크를 여닫는
#    한 스레드여야 해서(MicInput 에 락이 없다), 재생 스레드는 재생 한 건이 6초라 마이크 열기를
#    밀지 않으려고다. 둘을 합치면 양쪽 이유가 다 깨진다.
#
# 마지막 둘이 A 에 넘기는 길은 _send() 하나다. to_control 이 loop.call_soon_threadsafe 로
# 넘긴다 (contract/events.py "스레드", control/device_link.py entry).
# **화면 서버도 같은 _send() 를 쓴다** - 화면이 누른 것이 받아 적은 문장과 한 입구로 나간다.
# 그쪽은 이미 루프 스레드라 call_soon_threadsafe 가 한 바퀴 돌 뿐이다.
#
# ---- 모델은 **켤 때** 올린다 ----
#
# 올리는 데 파이에서 **3.6 ~ 8.9초**다 (2026-11-04 실측. 가상환경과 파일 캐시에 따라 갈린다 -
# asr_in.py 머리에 셋을 다 적었다). 처음 발언권을 받을 때 올리면 **첫 발언이 그만큼 늦는다.**
# 회의 중에 첫 발언만 먹통인 것보다 켜는 데 오래 걸리는 쪽이 낫다.
# start() 가 큐에 「모델 올리기」를 먼저 넣고, 작업 스레드가 그것부터 처리한다. 큐가 FIFO 라
# 그 9초 안에 들어온 마이크 열기 지시는 모델이 올라간 뒤에 선다.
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
# ⚠️ **축이 하나 더 있다 — 「열다 실패했나」.** 여는 데 실패하면 마이크는 안 열렸는데 받아
#    적는 쪽은 이미 돌고 있다(그쪽을 먼저 시작한다). 이 두 줄이 그 칸이고, 처음에 비어
#    있었다 (리뷰 1회차에서 나왔다).
#
#   열기(1) 실패       열기(2)           ⚠️ 1 을 **닫고** 2 로 연다. 안 닫으면 1 의 늦은 문장에
#                                      2 번이 붙는다 - 번호를 쥐고 있는 이유가 거꾸로 된다
#   열기(1) 실패       열기(1)           다시 열어 본다. 멱등은 **열려 있을 때** 무시하는 것이지
#                                      실패를 기억하는 것이 아니다
#
# ---- 조합표 ② : 재생 지시가 섞이는 자리 (-162 가 들어오며 생겼다) ----
#
# 위 표는 축이 **마이크 지시 하나**다. 재생 스레드가 생긴 뒤로 축이 둘이 됐는데 표가 안 늘었다.
# 그래서 먼저 **두 스레드가 무엇을 나눠 쓰나**를 셌다 — 필드 열둘을 훑어 보니 둘뿐이다.
#
#   _stopping   Event. close() 만 쓰고 두 스레드는 읽기만 한다
#   _lang       만들 때 정해지고 안 바뀐다. 마이크 쪽은 받아 적을 말의 언어, 재생 쪽은 도착 언어
#
# 큐도(_commands · _plays) 스레드도 갈라져 있다. _turn · _mic · _silence 는 마이크 쪽만,
# _ear · _mt · _tts 는 재생 쪽만 만진다 (close() 의 _interrupt 만 예외인데, 래퍼의 cancel 은
# 다른 스레드에서 불러도 되는 것이 계약이다).
#
# **그래서 겹치는 것은 상태가 아니라 시간 하나다 — 끝내기 시한.**
#
#   마이크 쪽            재생 쪽              끝난 자리
#   열기(1)             재생 중              둘 다 돈다. 서로 안 기다린다
#   열기 지시            모델 올리는 중        마이크가 먼저 열린다 (재생 모델 3.8초를 안 기다린다)
#   모델 올리는 중        재생 지시            재생이 먼저 간다 (받아 적는 모델 3.6초를 안 기다린다)
#   열기(1) + 재생 중     close()             ⚠️ **셋이 한 시한을 나눠 쓴다** (close 주석)
#   끝내는 중            재생 지시            안 튼다. 재생 스레드가 _stopping 을 보고 건너뛴다
#   (재생 꺼짐)          재생 지시            ⚠️ **아래** - 꺼내는 쪽이 없는데 큐에 쌓인다
#
# ⚠️ 마지막 칸은 **아직 안 고쳤다.** --play 없이 --mic 만 주면 재생 스레드가 안 서는데
#    handle() 은 Play 를 _plays 에 그대로 넣는다. 회의 내내 쌓이고 아무도 안 꺼낸다.
#    한 건이 작아 실제로 깨지는 자리는 아니고, -162 가 알고 적어 둔 것이다(그 줄 주석).
#    **-161 의 완료 조건 밖이라 여기서 안 고치고 -162 쪽에 넘긴다.** 고친다면 재생 스레드가
#    설 때만 넣는 한 줄이다.
#
# ---- 발언 번호는 A 가 준 것을 그대로 돌려준다 ----
#
# 마이크를 닫은 뒤에도 하던 문장 하나가 온다(D-32). asr.stop() 이 받아 적는 쪽의 작업
# 스레드를 기다리는 동안 A 가 다음 발언 상태를 받으면, **A 가 붙이는 번호가 다음 발언의
# 것이 된다.** MicOpen.turn 을 그대로 실어 보내면 이 일이 없다 (contract Spoken.turn).
# 그래서 _turn 은 asr.stop() 이 **돌아온 뒤에** 지운다 (_stop_mic).
#
# 그 늦은 문장을 보낼지 말지는 A 가 가린다 — 본인 반납·시간 초과면 보내고, 회수 넷(진행자
# 회수·끼어들기·끊김·세션 종료)이면 버린다 (D-32 · F-04-R4, control/device_link.py KEPT).
#
# ---- 끝내기 ----
#
# 단말은 끝내라는 신호를 받고 **5초 안에** 스스로 끝나야 한다. 아니면 강제로 종료된다.
# close() 는 작업 스레드에 끝내라고 넣고 _JOIN_S 만큼 기다린다. 그 안에 안 끝나면
# **조용히 지나가지 않고 오류로 남긴다** — 무엇을 하다 못 끝냈는지도 같이 적는다.
# 작업 스레드는 데몬이다. join 이 시간 초과해도 프로세스가 그 스레드 때문에 멈춰 있지 않게.
#
# ⚠️ 작업 스레드가 **모델을 올리는 중**이면 못 기다린다 (파이 3.6~8.9초 > _JOIN_S 2.0). 켠 직후
#    Ctrl+C 를 누르는 회차가 그것이다. 오류 한 줄을 남기고 나가고, 데몬이라 프로세스는 끝난다.

import logging
import queue
import threading
import time
import uuid

from contract.events import MicClose, MicOpen, Play, SilenceReached, Spoken
from device.asr_in import AsrInput
from device.audio_in import BLOCK_BYTES, DeviceSource, MicInput
from device.audio_out import DeviceSink, EarOutput
from device.log_gate import LogGate
from device.play import Speaking, stream_clauses
from device.screen_ws import ScreenServer
from device.silence import SilenceWatch

_log = logging.getLogger(__name__)

# 작업 스레드가 끝나기를 기다리는 시간. 단말에 주어진 5초 안에 든다.
# 파이 실측 2026-11-04: 마이크를 연 채로 끝내도 0.06초다.
_JOIN_S = 2.0
# 두 스레드를 합쳐 기다리는 시한. 따로 주면 합이 단말에 주어진 5초에 닿는다.
# ⚠️ 재생 스레드: Supertonic 은 cancel() 을 받아도 **지금 만들던 구는 끝까지 만든다**
# (2026-11-04 2호기: 구 하나 1.0~1.4초. 래퍼의 콜백 중단이 안 먹는다 - ai 쪽에서 볼 일). 그래서 구 사이에서
# 멈추는데, 긴 구(60자, 소리 3초쯤)는 CPU 가 붐빌 때 2초를 넘길 수 있다.
# 끊을 때 PUBACK 을 기다리는 1초(node.run)를 더해도 5초 안이다.
_PLAY_JOIN_S = 3.5
# 무음 재는 스레드 몫. Event 앞에 서 있어 바로 끝나지만, on_reached 안에서 막히면 여기까지다.
# ⚠️ 이 값을 안 두고 「남은 시한 전부」를 주면, 그 스레드가 막혔을 때 **작업 스레드가 0초를
#    받는다** - 마이크를 안 기다리고 나가는데 로그는 2.0초 기다린 것처럼 적힌다
_SILENCE_JOIN_S = 1.0
# ⚠️ 0.06초는 **받아 적는 쪽이 없던 때** 값이라 다시 쟀다. 지금은 끝내면서 asr.stop() 이
#    남은 구간을 확정한다. 2026-11-04 교육장 파이(sensevoice): 말하는 중 close() 가
#    **0.07초 · 0.20초**, 진짜 마이크를 연 채로 **0.00초**. _JOIN_S(2.0) 안에 넉넉히 든다.
#    ⚠️ **안 재 본 자리가 아직 남았다** - 쉬지 않고 15초를 넘겨 말해 음성 인식이 긴 구간을
#       확정하는 중에 끝내는 경우다. 그때 asr.stop() 이 얼마나 잡는지는 모른다 (같은 날 노트북에서
#       그 구간 인식에 2.5초가 걸린 적이 있다). 넘으면 오류 한 줄이 남고 재생 스레드 몫이 준다.


class _Signal:
    """작업 스레드에 보내는 표. 사건과 섞이지 않게 사건이 아닌 것으로 둔다.

    repr 을 이름으로 둔다 — 작업 스레드가 예외를 적을 때 「무엇을 하다」가 보이게.
    """

    def __init__(self, name):
        self._name = name

    def __repr__(self):
        return self._name


_STOP = _Signal("끝내기")
_LOAD = _Signal("모델 올리기")


class DeviceB:
    """단말 입출력. A 가 start · handle · close 셋으로만 부른다.

    source 를 안 주면 실제 마이크(DeviceSource)다. 노트북 시험에서는 WavSource 를 준다.
    transcriber 를 안 주면 **받아 적지 않는다** — 마이크만 보는 회차다. 단말을 띄우는
    main.py 는 늘 준다 (device/asr_in.py make_transcriber).
    sink 는 표본율을 받아 AudioSink 를 돌려주는 함수다. 안 주면 실제 이어폰(DeviceSink)이다.
    노트북 시험에서는 WavSink 를 만드는 함수를 준다. 함수인 이유: 표본율을 합성 모델을 올린 뒤에야 안다.
    lang 은 이 단말 사용자의 언어다. **두 쪽이 같이 쓴다** - 받아 적는 쪽에 넘기는 말의 언어이고
    (Spoken.lang 으로 돌아온다), 받은 발화를 옮길 때는 도착 언어다 (설정 파일 D-33, main.py 가 준다).
    """

    def __init__(self, source=None, *, transcriber=None, lang=None, mt=None, tts=None, glossary=None,
                 split=None, sink=None, fill_first=True, device_no=None, role=None):
        self._source = source if source is not None else DeviceSource()
        self._fill_first = fill_first  # 첫 소리 시작 규칙. 참이면 티켓 3-3 의 ②, 거짓이면 ③ (play.py)
        self._lang = lang  # 이 단말 사용자의 언어. 받아 적을 때도 옮길 때도 이것이다 (독스트링)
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
        self._asr = AsrInput(transcriber) if transcriber is not None else None
        # 무음을 재나. ⚠️ **_asr 로 가르면 안 된다** - _asr 를 비우는 자리가 **둘** 있는데
        #    (start() 가 언어를 못 받았을 때 · 모델을 못 올렸을 때) 그 둘은 마이크가 돌면서
        #    글자만 안 나오는 회차라 **무음 신호를 보내야** 한다. 안 보내면 A 가 발언권을
        #    회수할 근거가 없어서, 그 사람이 발언권을 쥔 채 회의가 멈춘다.
        #    여기서 가르는 것은 「애초에 받아 적을 생각이 없는 회차인가」다 - 마이크만 보는
        #    진단 회차(transcriber 를 안 준다)에서는 글자가 날 수 없어, 걸면 한도마다 신호가
        #    나가 말하는 중에 발언권을 뺏는다. -160 도 그 회차에서는 무음 반납을 안 했다.
        #    그래서 **만들 때 정해지고 안 바뀐다.**
        self._watch_silence = transcriber is not None
        self._silence = SilenceWatch(self._on_silence)
        self._commands = queue.Queue()
        self._thread = None
        self._stopping = threading.Event()
        self._doing = None  # 작업 스레드가 지금 하는 일. close() 가 시간 초과 때 적는다
        # B → A 입구. 받아 적은 문장(Spoken)과 무음 신호(SilenceReached)가 이리로 나간다.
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
        # 「루프가 닫혀 못 넘겼다」를 누르는 LogGate. 끝내는 중에는 남은 문장이 여럿 올 수 있다
        self._send_gate = LogGate()
        # 「화면에 알리다 터졌다」를 누르는 LogGate. 한 번 터지면 사건마다 터질 수 있다
        self._screen_gate = LogGate()
        # 화면 앱이 붙는 자리 (S15P31E111-163). **B 가 들고만 있고** 안은 device/screen_ws.py 다.
        # ⚠️ 라우트(/ws)를 다는 것은 밖이다 - 화면 앱을 내주는 HTTP 서버가 main.py 에서 서므로,
        #    거기서 `device.screen.attach(app)` 로 단다. A 는 이 칸을 모른다 (계약은 셋뿐이다)
        self.screen = ScreenServer(device_no, role, lang, silence_elapsed=lambda: self._silence.elapsed_s)

    # ---- 계약이 정한 셋 (A 의 루프 스레드에서 불린다) ----

    def start(self, to_control):
        """처음 한 번. 작업 스레드를 띄우고 모델을 올리라고 넣는다."""
        self._to_control = to_control
        self.screen.start(self._send)  # 화면이 누른 것은 받아 적은 문장과 **같은 입구**로 A 에 간다
        if self._thread is not None:
            return  # 두 번 불러도 스레드는 하나다
        if self._asr is not None and self._lang is None:
            # 받아 적는 쪽에 넘길 언어가 없다. 그대로 두면 발언마다 래퍼가 예외를 일으킨다.
            # ⚠️ 여기서 멈추지는 않는다 - 마이크와 재생은 멀쩡하다. 끄고 한 번 크게 적는다
            _log.error(
                "언어(lang)를 안 받아서 받아 적기를 끈다. 마이크는 돌지만 글자가 안 나오므로 "
                "무음 한도마다 발언권이 반납된다 - main.py 가 주는 값이다"
            )
            self._asr = None
        self._silence.start()
        if self._asr is not None:
            # ⚠️ 스레드를 띄우기 **전에** 넣는다. 큐가 FIFO 라, 이 뒤에 루프가 넣는 마이크
            #    열기 지시는 모델이 올라간 뒤에 선다 (머리 "모델은 켤 때 올린다")
            self._commands.put(_LOAD)
        self._thread = threading.Thread(target=self._work, name="device-b", daemon=True)
        self._thread.start()
        if self._mt is not None and self._tts is not None:
            self._play_thread = threading.Thread(target=self._play_work, name="device-b-play", daemon=True)
            self._play_thread.start()

    def handle(self, event):
        """A → B 사건 하나. 큐에 넣고 바로 돌아온다. 여는 일은 작업 스레드가 한다.

        ⚠️ **사건을 하나도 빼지 않고 화면 서버에도 넘긴다.** 거기서 가리는 쪽이 낫다 -
           화면에 무엇이 필요한지를 두 자리(여기와 screen_ws)에서 따로 세면 한쪽만 늘어난다.
           화면과 상관없는 것(마이크 지시 · 재생 중단)은 거기서 조용히 지나간다.

        ⚠️ **화면 쪽 예외를 여기서 막는다.** -162 까지 이 메서드는 큐에 넣기만 해서 예외가 날
           수 없었는데, 화면 서버가 들어오면서 **보낼 값을 만드는 일**이 이 안에서 돌게 됐다.
           A 쪽에는 이것을 감싸는 자리가 없어서(control/node.py consume), 그대로 올려 보내면
           화면 하나 때문에 **루프가 끝나고 MQTT·마이크·발언권이 같이 죽는다.**
           화면이 안 그려지는 것과 단말이 꺼지는 것은 다르다.
        """
        match event:
            case MicOpen() | MicClose():
                self._commands.put(event)
            case Play():
                self._plays.put(event)  # 재생 스레드가 꺼내 간다. 재생 스레드가 없으면(모델 없음) 거기 쌓일 뿐이다
            case _:
                pass  # 중단 지시는 아직 다른 스토리다. 나머지는 아래 화면 서버가 받는다
        try:
            self.screen.handle(event)
        except Exception:
            # 큐에 넣는 일은 위에서 이미 끝났다. 여기서 막아도 마이크·재생은 그대로 간다
            if self._screen_gate.fail():
                _log.exception("화면에 알리다 예외가 발생했다: %r", event)

    def close(self):
        """끝낼 때 한 번. 작업 스레드를 세우고 마이크를 닫는다. 재생 스레드가 있으면 그것도 세우고 모델을 닫는다."""
        # ⚠️ **화면부터 닫는다.** 붙어 있는 WebSocket 처리기가 살아 있으면 뒤에서 서버를
        #    내릴 때(main.py 의 runner.cleanup) 그것을 기다린다 - 단말에 주어진 시간은 5초다.
        #    기다리지 않고 걸어만 두므로 아래 시한을 안 먹는다 (2026-11-04 실측 7 ms)
        try:
            self.screen.close()
        except Exception:
            # ⚠️ handle() 과 **같은 까닭**으로 막는다. 여기가 close() 의 첫 줄이라, 터지면
            #    아래가 통째로 안 돈다 - 마이크가 열린 채 남고 두 스레드도 안 선다.
            #    1회차 리뷰에서 handle() 에만 경계를 세우고 여기를 안 봤다
            _log.exception("화면을 닫다 예외가 발생했다")
        thread, self._thread = self._thread, None
        play_thread, self._play_thread = self._play_thread, None
        # ⚠️ **세 스레드가 한 시한을 나눠 쓴다.** 각자 제 시한을 쓰면 합이 단말에 주어진 5초에
        #    닿는다 - 무음 재는 스레드 1.0 + 작업 2.0 + 재생 3.5 에 PUBACK 1초를 더하면 넘는다
        deadline = time.monotonic() + _PLAY_JOIN_S

        def left_s():
            return max(0.0, deadline - time.monotonic())

        # 무음 재는 스레드를 먼저 세운다. 끝내는 중에 신호가 나가지 않게.
        # ⚠️ **제 몫만** 준다. 남은 전부를 주면 뒤의 둘이 굶는다
        self._silence.stop(timeout=min(_SILENCE_JOIN_S, left_s()))
        if thread is None:
            return  # start() 전이거나 이미 닫았다
        self._stopping.set()  # 큐에 남은 열기·재생 지시를 두 스레드가 건너뛰게
        self._commands.put(_STOP)
        if play_thread is not None:
            self._plays.put(_STOP)
            self._interrupt()  # 합성 중이면 거기서 멈추게. 안 하면 발화 하나(6초)를 다 만들고야 끝난다
        waited_s = min(_JOIN_S, left_s())
        thread.join(timeout=waited_s)
        if thread.is_alive():
            # 조용히 지나가면 마이크가 열린 채 남은 것을 아무도 모른다.
            # 「하던 일」을 같이 적는다 - 모델 올리기(파이 3.6~8.9초 > _JOIN_S 2.0)면 못 기다린 것이 맞다
            _log.error(
                # ⚠️ 상수가 아니라 **실제로 기다린 값**을 적는다. 앞 스레드가 시한을 먹으면
                #    여기가 0초가 될 수 있는데, 그때 「2.0초 기다렸다」로 적으면 거짓이다
                "작업 스레드가 %.1f초 안에 안 끝났다 (하던 일: %r). 마이크가 열린 채 남았을 수 있다",
                waited_s, self._doing,
            )
        if play_thread is not None:
            play_left_s = left_s()
            play_thread.join(timeout=play_left_s)
            if play_thread.is_alive():
                # ⚠️ 이 채로 프로세스가 끝나면 onnxruntime 스레드가 죽으면서 abort 가 난다 (2호기에서 봤다)
                _log.error("재생 스레드가 %.1f초 안에 안 끝났다. 모델을 올리는 중이거나 합성 중일 수 있다", play_left_s)

    # ---- 작업 스레드 ----

    def _work(self):
        try:
            while True:
                command = self._commands.get()
                if command is _STOP:
                    return
                if self._stopping.is_set():
                    continue  # 끝내는 중에 들어온 지시로 마이크를 다시 열지 않는다
                self._doing = command
                try:
                    self._apply(command)
                except Exception:
                    # 한 번 실패했다고 스레드를 죽이지 않는다. 장치가 잠깐 점유되면
                    # 여기서 예외가 발생하는데, 다음 발언권에서 다시 열어야 한다.
                    _log.exception("지시를 처리하다 예외가 발생했다: %r", command)
                finally:
                    self._doing = None
        finally:
            # 어떤 길로 나가든 마이크는 닫고 나간다. 여기서 예외를 올려 보내면 스레드가
            # 통째로 터지면서 「끝났다」와 구별이 안 된다 — 적어 두고 조용히 나간다
            self._doing = _STOP
            try:
                self._stop_mic("끝내기")
            except Exception:
                _log.exception("끝내면서 마이크를 닫다 예외가 발생했다")

    def _apply(self, command):
        if command is _LOAD:
            try:
                self._asr.load()  # 오래 걸린다. 걸린 시간은 AsrInput 이 적는다
            except Exception:
                # ⚠️ **끄고 간다.** 안 끄면 발언마다 start() 가 예외를 일으키는데, 그 줄이
                #    마이크 여는 줄보다 **앞**이라 마이크가 영영 안 열린다. 그러면 장치 쪽
                #    자국(기본 장치로 떨어졌나 · 블록 0개)이 한 줄도 안 남아, 모델 탓인데
                #    하드웨어부터 의심하게 된다. 언어를 못 받은 회차와 같은 자리로 모은다 -
                #    _watch_silence 는 그대로라 발언권은 한도마다 풀린다
                _log.exception("받아 적는 모델을 못 올렸다. 받아 적기를 끈다 - 마이크는 돌고 "
                               "무음 한도마다 발언권이 반납된다")
                self._asr = None
            return
        match command:
            case MicOpen(turn, silence_limit_s):
                self._open_mic(turn, silence_limit_s)
            case MicClose(reason):
                self._stop_mic(reason.value)

    def _open_mic(self, turn, silence_limit_s):
        # ⚠️ 가르는 축은 **「마이크가 열려 있나」가 아니라 「발언을 쥐고 있나」**다.
        #    여는 데 실패하면 마이크는 안 열렸는데 받아 적는 쪽은 돌고 있다(그쪽을 먼저 시작한다).
        #    is_open 으로 가르면 그 회차에서 앞 개방을 안 닫고 _turn 만 덮어써서, 앞 발언의
        #    늦은 문장(D-32)에 **다음 발언 번호**가 붙는다 - 번호를 쥐고 있는 이유가 거꾸로 된다.
        if self._turn is not None:
            if turn == self._turn and self._mic.is_open:
                return  # 같은 지시가 두 번 왔고 열려 있다. 발언권은 멱등이다
            # ⚠️ 닫는 사유를 「끝내기」로 적으면 안 된다 - 끝나는 것이 아니라 다음 발언이다.
            #    번호가 같으면 **다시 여는 것**이다 (앞서 열다 실패한 회차). 멱등은 열려 있을
            #    때 무시하는 것이지 실패를 기억하는 것이 아니다
            self._stop_mic(f"새 발언 {turn}" if turn != self._turn else f"발언 {turn} 다시 열기")
        self._turn = turn
        self._blocks = 0
        self._opened_at = None  # 여는 데 실패했을 때 지난 개방의 시각으로 재지 않게
        self._block_gate.clear()  # 지난 개방의 자국이 이번 개방을 누르지 않게
        # ⚠️ 무음 재기를 **제일 먼저** 건다. 아래에서 예외가 발생해 마이크가 안 열려도,
        #    A 는 열린 줄로 알고 발언권을 쥐고 있다. 걸어 두지 않으면 그 발언권이 영영
        #    안 풀린다. 글자가 아직 없으면 이 순간부터 잰다 (contract SilenceReached)
        if self._watch_silence:
            self._silence.open(turn, silence_limit_s)
        # ⚠️ 받아 적는 쪽을 **마이크보다 먼저** 시작한다. 반대로 하면 첫 블록이 start() 전에
        #    도착해 버려진다 (AsrInput.feed)
        if self._asr is not None:
            self._asr.start(self._lang, self._on_text)
        started = time.monotonic()
        try:
            self._mic.open()  # 실패하면 예외가 올라간다. _work 가 받아 적는다
            self._opened_at = time.monotonic()
            _log.info("마이크 열림 (발언 %d, %.0fms)", turn, (self._opened_at - started) * 1000)
        finally:
            # ⚠️ **열다 예외가 발생해도 적는다.** 카드가 빠진 회차에서 파이는 기본 입력 장치가
            #    아예 없어서(-1) 여는 자리에서 예외가 발생한다 — 2026-11-04 교육장 대조군.
            #    이 줄을 open() 뒤에만 두면, 하필 이 줄이 필요한 바로 그 경우에 안 적힌다.
            #    고른 장치 이름은 여는 데 실패해도 남는다 (DeviceSource 독스트링).
            #
            # ⚠️ **카드가 없는 회차가 둘인데 여기서 나오는 줄이 다르다** (2026-11-04 교육장 실측).
            #    띄울 때 이미 없다   fell_back=True · 이름 None → 「입력 장치가 하나도 없을 수 있다」
            #    도는 중에 빠졌다    fell_back=**False** · 이름은 낡은 값 그대로 → **이 줄이 아무
            #                      말도 안 한다.** PortAudio 목록이 프로세스 동안 안 바뀌어
            #                      고르는 데는 성공하고 여는 데서 터지기 때문이다. 그 회차에
            #                      남는 단서는 AudioFormatError 하나뿐이다
            self._note_device()

    def _stop_mic(self, why):
        """마이크를 닫는다. why 는 로그에 그대로 적는 글자다 — 닫기 사유 · 끝내기 · 새 발언."""
        self._silence.close()
        was_open = self._mic.is_open
        # ⚠️ 쥔 시간을 **여기서** 잰다. 아래 _stop_asr() 은 남은 구간을 확정하느라 막히는데
        #    (긴 발언에서 노트북 2.5초) 그 뒤에 재면 0.3초 연 마이크가 2.8초로 찍힌다.
        #    같은 값이 「블록 0개」 경고에도 들어가서 「몇 초 동안 0개인가」를 길게 읽게 된다
        held = time.monotonic() - self._opened_at if self._opened_at is not None else 0.0
        if was_open:
            self._mic.close()  # 블록은 이 순간 끊긴다
        # ⚠️ 마이크를 닫은 **뒤에** 멈춘다. 남은 구간을 확정하면서 문장 하나가 더 올 수 있고
        #    (D-32), 그 문장에는 **이번** 발언 번호가 붙어야 한다. 그래서 _turn 은 아래에서
        #    지운다 - 이 줄이 돌아오면 받아 적는 쪽의 작업 스레드는 끝나 있다
        self._stop_asr()
        turn, self._turn = self._turn, None
        if not was_open:
            return  # 안 열렸는데 닫으라는 지시. 적을 것이 없다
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

    def _stop_asr(self):
        """받아 적는 쪽을 멈춘다. 남은 문장 하나가 이 안에서 _on_text 로 온다 (D-32).

        ⚠️ 예외를 올려 보내지 않는다. 여기서 올려 보내면 _stop_mic 이 중간에 끊겨 _turn 이
           안 지워지고, 다음 개방이 「같은 발언이 두 번 왔다」로 읽혀 마이크가 안 열린다.
        """
        if self._asr is None:
            return
        try:
            self._asr.stop()
        except Exception:
            _log.exception("받아 적는 쪽을 멈추다 예외가 발생했다")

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
           126개만 왔다(31회 흘림). 넘기면 늦게 오는 게 아니라 **잃는다.** 그래서 여기서
           하는 일은 세기 · 길이 확인 · 받아 적는 쪽에 먹이기 셋뿐이다. 먹이는 데 드는 값은
           노트북 중앙값 0.04 ms · 파이 0.01 ms 로 예산의 0.2% 라 큐를 따로 두지 않는다
           (asr_in.py 머리).

        ⚠️ 이 스레드에서 close() 를 부르면 안 된다 — 소스를 멈추는 일이 바로 이 스레드가
           끝나기를 기다린다. MicInput 이 MicContractError 로 알려 준다. 닫는 일은 작업
           스레드가 한다.
        """
        self._blocks += 1
        if len(pcm) != BLOCK_BYTES and self._block_gate.fail():
            _log.warning("블록 길이가 %d바이트가 아니다: %d바이트", BLOCK_BYTES, len(pcm))
        if self._asr is not None:
            # 예외가 발생하면 MicInput 이 받아 이 블록만 버리고 마이크는 계속 돈다
            # (audio_in.py MicInput._deliver). 그 횟수는 MicInput.consumer_errors 에 쌓인다
            self._asr.feed(pcm)

    # ---- 받아 적는 쪽 스레드 · 무음 재는 스레드 ----

    def _on_text(self, text, lang):
        """문장 하나가 확정됐다. **받아 적는 쪽의 작업 스레드**에서 불린다.

        ⚠️ 여기서 A 를 바로 부르면 안 된다. _send 가 to_control 로 넘기고, to_control 이
           loop.call_soon_threadsafe 로 루프에 넘긴다 (contract/events.py "스레드").
        """
        turn = self._turn
        if turn is None:
            # 열린 개방이 없다. _turn 은 asr.stop() 이 돌아온 뒤에 지우므로 늦은 문장도
            # 번호를 받는다 - 그래도 나면 번호 없이 보낼 수는 없어 버리고 적는다
            _log.warning("발언 번호가 없는데 문장이 왔다. 버린다: %r", text)
            return
        self._silence.mark()  # 글자가 나왔다. 무음을 처음부터 다시 잰다
        self._send(Spoken(turn=turn, lang=lang, text=text, local_id=uuid.uuid4().hex))
        # 화면에도 올린다. ⚠️ 자기 발화는 **MQTT 를 돌아오지 않는다** - A 가 제 발화를 재생
        # 쪽으로 안 보내므로, 이 단말 화면에 띄울 길은 여기뿐이다 (계약 §5-4)
        self.screen.spoken(turn, lang, text)

    def _on_silence(self, turn):
        """무음이 한도에 닿았다. **무음을 재는 스레드**에서 불린다. 개방 한 번에 한 번이다."""
        _log.info("무음이 한도에 닿았다 (발언 %s). A 에 알린다", turn)
        self._send(SilenceReached(turn))

    def _send(self, event):
        """B → A. 어느 스레드에서 불러도 된다 - to_control 이 루프에 넘긴다."""
        to_control = self._to_control
        if to_control is None:
            # start() 전이다. 계약대로면 날 수 없는 자리라 버리고 적는다
            _log.warning("A 쪽 입구가 아직 없다. 버린다: %r", event)
            return
        try:
            to_control(event)
        except RuntimeError:
            # ⚠️ 루프가 이미 닫혔다. 끝내는 중에 마지막 문장이 오는 자리다 (D-32).
            #    올려 보내면 받아 적는 쪽의 작업 스레드가 통째로 죽는다. 그 스레드는
            #    asr.stop() 이 기다리는 스레드라, 죽으면 끝내기가 _JOIN_S 를 다 쓴다
            if self._send_gate.fail():
                _log.warning("루프가 닫혀 A 에 못 넘겼다: %r", event)
