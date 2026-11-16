# events.py: 백엔드 A·B 사이 사건 (S15P31E111-114)
#
# ---- 이 파일은 무엇인가 ----
#
# 한 단말(Pi 한 대) 안에서 A(control/, 상해)와 B(device/, 이정범)가 주고받는 사건의 이름과 모양이다.
# 둘은 같은 프로세스에서 돈다(-99 배경: 모델 래퍼도 같은 프로세스에서 라이브러리로 부른다).
# 그래서 이 사건은 네트워크를 타지 않는다. 단말끼리 오가는 MQTT 메시지는 control/ 이 따로 가진다.
#
# A 와 B 는 서로의 코드를 import 하지 않는다(control/__init__.py, device/__init__.py).
# 둘이 함께 보는 곳은 여기 하나다. 여기만 둘이 합의해서 고친다(분담안 7절).
#
# ---- 왜 문서가 아니라 코드인가 ----
#
# 말이나 문서로 합의하면 이름과 필드가 문서마다 조금씩 달라진다.
# 코드로 쓰면 A 와 B 가 같은 클래스를 import 한다. 이름이 틀리면 import 에서, 필드가 빠지면
# 만드는 자리에서 바로 터진다. 시험(tests/test_events.py)이 모양을 지킨다.
# MR 리뷰가 합의 자리다. 이정범이 승인하면 합의한 것이다. 이 파일의 주석이 합의 문서다.
# 첫 합의는 MR !41 에서 했다(10/28). 합의한 질문은 결론만 남겼다.
# S15P31E111-138 에서 세션 시작·종료와 FloorView.warnings 를 더했다.
#
# 출발점은 분담안(backend-split.md) 5절 "A와 B 사이의 계약" 열한 줄이다.
# docs 는 저장소에서 뺐다. `git show 80e99d8:docs/04-architecture/backend-split.md` 로 읽는다.
#
# ---- 들어 있는 열두 줄 ----
#
#   방향     5절의 줄              여기 이름
#   A → B   마이크 지시            MicOpen · MicClose
#   A → B   재생 지시              Play
#   A → B   중단 지시              StopPlay
#   A → B   단말 상태              DeviceState
#   A → B   화면용 발언권 정보      FloorView
#   A → B   세션 시작·종료          SessionStarted · SessionEnded
#   B → A   발화 텍스트(보낼 발화)  Spoken
#   B → A   무음 신호              SilenceReached
#   B → A   장치 실패(5절에 없음)   DeviceFault
#   B → A   화면 조작              ScreenGrant · ScreenRevoke · ScreenSessionStart · ScreenSessionEnd · ScreenToggle
#   B → A   버튼 Event             ButtonPress
#   B → A   설정 중 언어            LangChanged
#
# 여덟 줄은 !41 에서 넣었다.
# 셋은 -99 에 원래 있던 줄이다(보낼 발화, 중단 지시, 무음 한도 도달).
# 넷은 이정범이 10/28 에 "이것이 없으면 B 가 움직이지 못한다" 고 보낸 줄이다
# (재생 지시, 단말 상태, 화면용 발언권 정보, 화면 조작).
# 마이크 지시는 -99 안건 ⑤ 에서 같이 다뤘다. 보낼 발화와 무음 신호의 turn 이 여기서 나온다.
# 세션 시작·종료는 -138 에서 넣었다. !41 에서 뺀 셋 가운데 하나였다(B-10).
# 버튼 Event 와 장치 실패는 -167 에서 넣었다. 버튼 사건 하나로 받는 안은 이정범이 11/05 에 냈다.
#
# 설정 중 언어는 -203 에서 넣었다. 화면에서 고른 언어를 다시 띄우지 않고 A 에 건다.
#
# 남은 것은 설정의 나머지 둘이다. 이정범도 "지금 막고 있지 않다" 고 했다(10/28).
#   B → A   설정            단말 번호 · 역할 (D-33 설정 파일). 역할은 다시 띄워야 바뀐다 (device/rest_api.py 머리)
#
# ---- 스레드 ----
#
# 규칙은 node.py 머리 그림과 같다. 상태를 만지는 것은 asyncio 루프 스레드 하나뿐이다.
#
#   A → B   A 가 루프 스레드에서 만들어 B 에게 건넨다. B 는 루프 스레드에서 받는다.
#           그래서 B 는 받고 바로 돌아와야 한다. 오래 걸리는 일(MT · TTS)은 B 의 작업 스레드로 넘긴다.
#   B → A   B 가 제 스레드(ASR 작업 스레드, 무음 감시 스레드, 화면 서버)에서 만든다.
#           loop.call_soon_threadsafe 로 루프에 넘긴다. A 는 루프 스레드에서 받는다.
#           B 가 루프 스레드에서 만들었으면 그대로 넣는다.
#
# 건네는 방법(함수 호출인가, 큐인가)은 -99 가 정한다. 여기는 모양만 정한다.
#
# ---- 만드는 법 ----
#
# frozen dataclass 와 Enum 뿐이다. 로직도 값 검사도 없다. 검사는 만드는 쪽 몫이다.
# frozen: 루프 스레드와 B 의 스레드가 같은 사건을 볼 수 있다. 바꿀 수 없으면 락이 필요 없다.
# 필드에 기본값을 두지 않는다. 기본값이 있으면 만드는 쪽이 빠뜨려도 조용히 지나간다.
#   예외는 ButtonPress 하나다. 칸이 비어 있는 것이 뜻이다(intent 가 없으면 물리 버튼).
# 표준 라이브러리만 쓴다. 그래야 A 도 B 도 의존성을 더 들이지 않고 import 한다.
#
# ---- 패키지 배치와 실행 (안건 ⑥) ----
#
# backend/ 를 import 시작점으로 둔다.
# backend/ 에는 __init__.py 를 두지 않는다. 하위 패키지(control · device · contract)에는 둔다.
# control · device 를 함께 import 하는 시작점은 backend/main.py 하나다.
# 실행은 `cd backend && python -m main --name ssafy-01` 이다.

from dataclasses import dataclass
from enum import Enum


class EndReason(str, Enum):
    """발언이 끝난 사유. 반납 3개 + 회수 4개.

    MicClose 와 FloorView 가 쓴다. 값은 control/floor.py 의 Reason 과 같은 글자다.
    A 는 값으로 옮긴다: EndReason(reason.value).
    여기서 floor.py 를 import 하면 경계가 깨진다. 그래서 값을 옮겨 적었다.
    둘이 같은지는 control/tests/test_contract_reason.py 가 본다. 한쪽만 바꾸면 거기서 걸린다.
    """

    SELF = "self"  # 본인 반납
    TIMEOUT = "timeout"  # 시간 초과 (무음 한도)
    DEVICE_FAULT = "device_fault"  # 장치 실패 (마이크 · 받아 적는 모델)
    MODERATOR = "moderator"  # 진행자 회수
    BARGE_IN = "barge_in"  # 진행자 끼어들기
    DISCONNECT = "disconnect"  # 연결 끊김
    SESSION_END = "session_end"  # 세션 종료


class DeviceStatus(str, Enum):
    """이 단말의 상태 5개 (floor-control §3 참여자 단말, 분담안 A-1).

    진행자 단말도 이 값을 쓴다. 대기열에 요청이 있는지는 DeviceState.has_requests 로 따로 준다.
    설정 오류·설정 화면은 B 가 이 값과 합쳐 보여 준다(안건 14, -117). A 는 모른다.
    """

    SESSION_WAIT = "session_wait"  # 세션 대기. 세션 시작 전
    IDLE = "idle"  # 대기
    REQUESTING = "requesting"  # 요청 중
    SPEAKING = "speaking"  # 발언 중
    DISCONNECTED = "disconnected"  # 연결 끊김. 진행자 단말과 끊겼다


class WarningKind(str, Enum):
    """진행자 단말이 거는 경고 2종 (S15P31E111-121, mqtt-protocol §4.2). FloorView.warnings 가 쓴다."""

    TWO_MODERATORS = "two_moderators"  # 진행자 역할로 접속한 단말이 둘 이상이다
    SAME_NUMBER = "same_number"  # 같은 단말 번호로 두 대가 번갈아 붙는다


@dataclass(frozen=True)
class DeviceWarning:
    """경고 하나. 사건이 아니라 FloorView 안에 드는 값이다. 방향이 없다.

    A(진행자 단말의 control/device_info.py Roster)가 만든다. 화면 문구는 B 가 정한다.
    -121 에서 control/device_info.py 에 두었다가 -138 에서 여기로 옮겼다.
    FloorView 가 이것을 담는데, contract 는 control 을 import 하지 않기 때문이다.
    """

    kind: WarningKind

    # 그 경고의 단말 번호들. 이름순이다.
    # TWO_MODERATORS 면 접속한 진행자 단말 전부(나 포함, 둘 이상).
    # SAME_NUMBER 면 겹친 번호들. 같은 번호 두 대는 이름이 같아 한 번만 들어간다.
    #   마지막으로 겹친 뒤 30초(device_info.CLASH_HOLD) 동안 남는다. 둘이 번갈아 붙는 동안은 겹칠 때마다 30초가 다시 시작된다.
    devices: tuple[str, ...]


# =====================================================================
# A → B
# =====================================================================


@dataclass(frozen=True)
class MicOpen:
    """마이크를 열어라. A → B. (5절 "마이크 지시", 안건 ⑤)

    누가    A 가 보내고 B(오디오 어댑터, 분담안 B-2)가 받는다.
    스레드  A 가 루프 스레드에서 보낸다. B 는 받아서 큐에 넣고 바로 돌아온다 - 여는 일은
            B 의 작업 스레드가 한다 (아래 "B 객체" 절, !47 합의).
            ⚠️ handle 이 돌아왔다고 마이크가 열린 것이 아니다. 파이에서 여는 데 처음 134 ms,
            그 뒤 41 ms 가 걸려(2026-11-04 교육장 실측) 루프에서 열면 그동안 MQTT 를 못 받는다.
            audio_in.py 의 MicInput 은 open · close 를 한 스레드에서만 부르기로 했다.
            그 한 스레드가 B 의 작업 스레드다 (device/device_b.py).
    언제    발언권 상태에서 "발언자 = 나" 를 받았을 때만 (F-07-R5).

    왜 필요한가
      마이크를 열지 말지는 발언권 규칙이다. 규칙은 A 에 있다.
      B 가 혼자 열면 승인 없이 두 단말이 동시에 말하게 된다(F-07 위반, floor-control §3).
      그래서 B 는 "열라면 연다" 까지만 한다. audio_in.py 가 이미 그렇게 되어 있다.
    """

    # 발언 번호. B 가 이 값을 쥐고 있다가 이번 개방의 Spoken · SilenceReached 에 그대로 싣는다.
    # 그래야 A 가 "이 문장과 신호가 몇 번째 발언의 것인가" 를 안다 (안건 ①).
    # 5절의 마이크 지시에는 없던 필드다. 안건 ① 을 따라 더했다.
    turn: int

    # 무음 한도(초). 지금은 10 (D-03: 진행자 발언에도 같이 쓴다).
    # 값을 A 가 쥐고 열 때마다 보낸다(D-30). 값이 바뀌어도 B 를 고치지 않는다.
    # float 이다. 시험에서는 0.2초처럼 짧게 줘서 빨리 돌린다.
    silence_limit_s: float


@dataclass(frozen=True)
class MicClose:
    """마이크를 닫아라. A → B. (5절 "마이크 지시")

    누가    A 가 보내고 B 가 받는다.
    스레드  A 가 루프 스레드에서 보낸다. B 는 받아서 큐에 넣고 바로 돌아온다 - 닫는 일은
            MicOpen 과 같은 작업 스레드가 한다. 그래서 열기와 닫기가 붙어서 와도 순서가
            뒤집히지 않는다 (device/device_b.py 머리의 조합표).
    언제    "발언자 = 나" 가 아닌 상태를 받았을 때 바로 (F-07-R5).
            반납 · 시간 초과 · 회수 · 연결 끊김 · 세션 종료 모두 이것 하나다.

    왜 필요한가
      발언권을 잃은 단말의 마이크가 열려 있으면 두 사람의 말이 섞인다(F-07-R5).
      닫은 뒤에도 하던 문장 하나는 Spoken 으로 넘어온다(D-32). 그 문장을 보낼지는 A 가 가린다.
    """

    # 왜 닫는가. B 는 이 값으로 규칙을 정하지 않는다. 로그(-55)에 남긴다.
    # 하던 문장을 보낼지는 A 가 가린다(Spoken.turn).
    reason: EndReason


@dataclass(frozen=True)
class Play:
    """이 발화를 재생해라. A → B. (5절 "재생 지시", SRS IF-C08, 이정범 요청 10/28)

    누가    A(수신 판정, 분담안 A-9)가 보내고 B(재생 큐 B-6)가 받는다.
    스레드  A 가 루프 스레드에서 보낸다. B 는 재생 큐에 넣고 바로 돌아온다.
            MT · TTS 는 B 의 재생 작업 스레드에서 돈다. 번역 한 번이 Pi 에서 2.8~3.2초라
            루프 스레드에서 돌리면 그동안 MQTT 도 버튼도 못 받는다(-99 배경).
    언제    받은 utterance 가 수신 판정(receive_filter.judge)에서 PLAY 일 때.
            node.py consume() 에서 지금 print() 로 내는 자리가 이것으로 바뀐다.

    왜 필요한가
      이것이 없으면 B 의 MT · TTS · 재생 큐가 시작할 곳이 없다(이정범 10/28).
      A-9 는 판정만 한다. 실제로 번역하고 소리를 내는 것은 B 다(분담안 3절 아래 문단).

    버린 대안
      보낸 시각을 싣는다 → 싣지 않는다. 단말끼리 시계가 안 맞는다(SRS A-05).
      너무 늦은 항목은 B 가 받은 시각(제 시계)으로 가린다(5절, D-35).
    """

    # 발신 단말 번호. StopPlay 가 오면 B 는 이 값이 같은 대기 발화를 버린다.
    # 화면에 "누가 말했나" 를 띄울 때도 쓴다.
    sender: str

    # 발언 번호. 같은 단말이 다음 발언에서 다시 말하면 이 값으로 둘을 가른다.
    turn: int

    # 발화 번호. 한 발언 안에서 1부터. 재생 큐가 한 발언 안의 순서를 지킬 때 쓴다(F-06-R1).
    index: int

    # 원문 언어. "ko" 또는 "en". MT 에 "무엇에서 무엇으로" 를 줄 때 쓴다.
    lang: str

    # 원문. translate 가 False 면 이것을 그대로 TTS 에 준다.
    text: str

    # 번역해서 재생하는가. 원문 언어와 내 언어가 다르면 True.
    # 정하는 것은 A 의 수신 판정이다(F-02, receive_filter.Judgement.translate). B 는 그대로 따른다.
    # B 가 다시 비교하지 않는다. 비교하는 곳이 둘이면 둘이 다른 답을 낼 수 있다.
    translate: bool

    # 말한 사람이 고른 합성 목소리 ("female" / "male", control/settings.py VOICES). utterance 의 voice 칸 그대로.
    # 없으면(옛 단말 · 안 고름) None - 기본값은 없다(계약 규칙), 만드는 쪽이 늘 넣는다. B 는 제 설정, 그것도 없으면 기본 목소리로 낸다 (device_b.py _speak).
    voice: str | None

    # 세션 ID 는 싣지 않는다. SRS IF-C08 에는 있고 5절에는 없다.
    # B 가 세션 로그에 쓸 세션 ID 는 SessionStarted 로 받는다.


@dataclass(frozen=True)
class StopPlay:
    """sender 의 소리를 멈춰라. A → B. (5절 "중단 지시", SRS IF-C09, D-31, 안건 ②)

    누가    A 가 보내고 B 가 받는다.
    스레드  A 가 루프 스레드에서 보낸다. B 는 바로 돌아와야 한다.
            B 는 mt.cancel() · tts.cancel() · EarOutput.stop() 을 부르고 sender 의 재생 대기 발화를 버린다.
            멈추는 데 시간이 걸리는 것은 B 의 작업 스레드에 맡긴다.
    언제    ① 발언권 상태에 "끼어들기로 회수, 대상 sender" 나 "진행자 회수, 대상 sender" 가 왔을 때 (STOPS)
            ② 이 단말이 든 세션이 끝날 때. 그 세션에 Play 를 넘긴 발신 단말마다 하나씩, SessionEnded 앞에 (heard)
            (control/device_link.py. 진행자 회수 · 세션 종료는 S15P31E111-242 부터).
            연결 끊김 · 반납(본인 · 무음 · 장치 실패) 때는 보내지 않는다. 남은 발화를 끝까지 재생한다(5절).

    왜 필요한가
      진행자가 끼어들면 회수된 사람의 소리가 바로 멎어야 한다(D-31).
      이것이 없으면 회수된 사람의 남은 문장이 진행자 말 위로 계속 나온다.
      진행자가 화면 앱에서 회수해도 같다. 11/16 ssafy-02(진행자)에서 회수 뒤 ssafy-03 의 소리가 11초 더 났다 (-242).
      EarOutput.stop() 만으로는 반만 멈춘다. TTS 에게도 멈추라고 해야 한다(audio_out.py stop() 독스트링).

    진행자 발화는 버리지 않는다(F-06-R8). 회수된 단말 자신은 이것이 아니라 MicClose 를 받는다.

    버린 대안
      회수 사유를 B 에 주고 B 가 끊을지 정한다 → 끊을지는 규칙이라 A 에 둔다.
      B 에 규칙이 들어가면 분담안 8절 검사("B가 규칙을 아는가")의 뜻이 깨진다.
    """

    # 재생을 멈출 발신 단말 번호. 끼어들기 · 진행자 회수 때는 회수된 단말, 세션 종료 때는 그 세션에 Play 를 넘긴 단말마다
    # 하나씩 보낸다 (-242). Play.sender 와 같은 값이면 B 가 버린다. 사건 하나에 발신 단말 하나인 모양은 원안(안건 ②) 그대로다.
    sender: str


@dataclass(frozen=True)
class DeviceState:
    """이 단말의 상태. A → B. (5절 "단말 상태", 분담안 A-5, 이정범 요청 10/28)

    누가    A 가 보내고 B(LED B-1, 화면)가 받는다.
    스레드  A 가 루프 스레드에서 보낸다. B 는 바로 돌아온다.
    언제    상태가 바뀔 때마다. 같은 값이 다시 와도 결과가 같게 받는다.
            요청 중은 버튼을 누르는 즉시 보낸다. 누른 사람이 반응을 바로 봐야 한다(ADR-0004).

    왜 필요한가
      LED 와 화면이 지금 상태를 보여 준다. 상태는 발언권 규칙에서 나오고 규칙은 A 에 있다.

    버린 대안
      A 가 LED 패턴(색 · 점멸)을 보낸다 → 상태만 보낸다. 패턴 결정은 B 몫이다(D-34).
      빨강 점멸처럼 아직 확인을 기다리는 패턴이 바뀌어도 A 는 고칠 것이 없다.
    """

    # 5상태 중 하나. LED 색과 화면 문구가 이것으로 정해진다(floor-control §3 표).
    status: DeviceStatus

    # 진행자 단말이고 대기열에 요청이 있으면 True. 참여자 단말은 늘 False.
    # 진행자 단말은 이것이 True 면 파랑 점등이다(D-34). 5상태만으로는 이것을 알 수 없어 따로 둔다.
    has_requests: bool

    # 진행자 단말 번호 (S15P31E111-198). 이 단말이 마지막으로 받아들인 floor_state 를 보낸 단말이다
    # (control/floor_link.py LocalFloor.moderator). 아직 하나도 못 받았으면 None. 진행자 단말에서는 제 번호다.
    # 화면이 「ssafy-01 세션 연결 중」처럼 띄운다. LED 는 이 칸을 안 본다.
    # ⚠️ 연결이 끊겨도 마지막 값을 그대로 둔다. status 가 DISCONNECTED 면 「이 진행자와 끊겼다」로 읽는다.
    # 기본값을 두지 않는다 (tests/test_events.py "계약에는 기본값을 두지 않는다"). A 가 빠뜨리면 바로 터진다.
    # 버린 대안: FloorView 에 싣는다 → A 는 단말 상태를 화면 정보보다 먼저 보낸다(device_link.sync).
    #   그러면 처음 연결될 때 화면에 「연결됨 · 진행자 모름」이 한 번 먼저 간다. 연결 상태와 상대를 한 사건에 둔다.
    moderator: str | None


@dataclass(frozen=True)
class FloorView:
    """화면에 띄울 발언권 정보. A → B. (5절 "화면용 발언권 정보", 이정범 요청 10/28)

    누가    A 가 보내고 B 가 받는다. B 의 WebSocket 서버(B-8)가 화면 앱에 민다.
            WebSocket 사건 모양은 B 가 정한다. A 는 이 값을 채워 주기만 한다.
    스레드  A 가 루프 스레드에서 보낸다. B 는 바로 돌아온다.
    언제    발언권 상태나 단말 접속 현황이나 경고가 바뀔 때마다. 칸 하나라도 바뀌면 보낸다.

    왜 필요한가
      화면 앱이 세션 · 발언자 · 대기열 · 접속 현황 · 경고를 보여 준다. 그 값은 A 가 MQTT 로 받아 가진다.
      B 는 MQTT 를 보지 않는다(분담안 7절). 그래서 A 가 화면에 필요한 값만 골라 넘긴다.

    버린 대안
      MQTT floor_state 를 그대로 넘긴다 → 화면에 필요한 값만 담는다(5절).
      그대로 넘기면 MQTT 메시지 모양이 바뀔 때 B 도 고쳐야 한다.
      바뀐 칸만 보낸다 → 늘 전부를 담는다. 하나를 놓쳐도 다음 것이 화면을 바로잡는다.
      floor_state 를 retained 로 늘 전부 보내는 것과 같은 이유다.
    """

    # 지금 세션. 세션 전이면 None. 화면이 "세션 시작 전" 을 띄울지 이것으로 정한다.
    session_id: str | None

    # 지금 발언자 단말 번호. 없으면 None.
    speaker: str | None

    # 발언 번호. 화면의 진행자 발언 토글이 ScreenToggle 에 그대로 싣는다.
    # 같은 누름이 두 번 와도 A 가 한 번만 바꾸려면 화면이 지금 번호를 알아야 한다.
    # 5절의 화면용 발언권 정보에는 없던 필드다. ScreenToggle 때문에 더했다.
    turn: int

    # 대기열. 도착 순서. 진행자가 누구를 승인할지 고르는 목록이다(A-3).
    queue: tuple[str, ...]

    # 단말별 연결 상태. 연결된 단말과 끊긴 단말을 따로 담는다(A-8 단말 접속 현황).
    # 끊긴 단말은 승인되지 않는다(floor-control §4). 화면이 이것을 보고 미리 알려 줄 수 있다.
    # (단말, 상태) 쌍의 묶음이 아니라 이 두 묶음으로 준다.
    online: tuple[str, ...]
    offline: tuple[str, ...]

    # 이탈 경고가 뜬 단말(A-8 범위 이탈 판정). 진행자가 화면에서 보고 그 사람에게 알린다.
    # leaving 은 online 의 부분집합이다 (접속은 되어 있고 경고만 뜬 상태). 화면은 한 단말을 한 번만 그린다(안건 15).
    # 범위 이탈 판정(A-8)이 생기기 전까지 A 는 늘 () 를 보낸다. 이 () 는 "이탈 없음" 이 아니다.
    #   판정이 생기면 이 주석을 고친다. 그때까지 화면은 이 칸으로 "모두 범위 안" 이라고 띄우지 않는다.
    leaving: tuple[str, ...]

    # 진행자 둘 · 단말 번호 겹침 경고(-121, !49 리뷰). 진행자가 화면에서 보고 단말을 정리한다.
    # 진행자 단말만 채운다. device_info 는 진행자 단말만 구독한다(control/node.py subscriptions).
    #   진행자 단말에서 () 는 "경고 없음" 이다. 경고가 풀리면 () 가 다시 온다.
    # 참여자 단말은 늘 () 이고, 그때 () 는 "경고 없음" 이 아니다. 참여자 화면은 이 칸으로 무엇도 정하지 않는다.
    # 순서는 TWO_MODERATORS 다음 SAME_NUMBER 다. 종류마다 많아야 하나다.
    # 버린 대안: 참여자 단말은 None 을 보낸다 → () 를 보낸다. leaving 과 모양을 맞추고, 받는 쪽에 None 검사를 늘리지 않는다.
    warnings: tuple[DeviceWarning, ...]

    # 방금 발언이 끝난 단말과 그 사유. 화면이 "ssafy-02 발언 끝: 시간 초과" 처럼 띄운다.
    # 반납 · 회수가 아닌 변화(요청, 승인 등)면 둘 다 None 이다.
    ended: str | None
    reason: EndReason | None


# ---- 세션 시작 · 종료 (-138, 분담안 B-10) ----
#
# 두 사건이 아래를 같이 쓴다.
#
#   누가    A 가 보내고 B(세션 로그, B-10)가 받는다. 진행자 단말도 참여자 단말도 보낸다.
#   스레드  A 가 루프 스레드에서 보낸다. B 는 바로 돌아온다. 로그 파일을 열고 닫는 일은 B 의 작업 스레드로 넘긴다.
#   언제    이 단말이 아는 세션 ID(floor_state 의 session_id)가 바뀔 때 한 번씩.
#             없음 → X   SessionStarted(X)
#             X → 없음   SessionEnded(X)
#             X → Y      SessionEnded(X) 뒤 SessionStarted(Y)
#           프로그램이 처음 떠서 retained floor_state 로 이미 세션 중이면 SessionStarted 한 번이다.
#           같은 세션의 floor_state 가 다시 와도(resync, 재접속) 다시 보내지 않는다.
#           연결이 끊겨도 보내지 않는다. 세션 ID 는 다음 floor_state 까지 그대로다.
#           진행자가 다시 켜져 세션이 없어진 floor_state 가 오면 그때 SessionEnded 다.
#           이 단말 프로그램이 세션 중에 끝날 때도 SessionEnded 를 보내지 않는다. A 는 close() 만 부른다.
#             열린 세션 로그는 B 가 close() 에서 닫는다. 다시 켜지면 retained floor_state 로 SessionStarted 가 또 온다.
#   순서    SessionEnded 는 그 세션의 MicClose 뒤에, SessionStarted 는 새 세션의 MicOpen 앞에 온다.
#           그래서 마이크 사건은 늘 제 세션 안에 든다. 같은 변화의 FloorView 보다도 앞이다.
#           SessionEnded 앞에 그 세션에서 Play 를 넘긴 발신 단말마다 StopPlay 가 온다(StopPlay "언제" ②, -242).
#           그래서 끝난 세션의 발화는 B 의 재생 큐에 남지 않는다. 그 전에 들린 것을 어느 세션 로그에 쓸지는 B 가 정한다.
#
# 왜 필요한가
#   B 가 세션 로그를 세션 단위로 나눈다(B-10). Play 에는 세션 ID 를 싣지 않았다(Play 끝 주석).
#
# 버린 대안
#   B 가 FloorView.session_id 가 바뀌는 것을 보고 스스로 가른다 → A 가 따로 보낸다.
#     FloorView 는 화면용이다. 화면 서버와 세션 로그가 같은 비교를 따로 하게 되고,
#     X → Y 를 끝과 시작 둘로 푸는 일도 B 에 들어간다.
#   SessionChanged(전, 후) 하나 → 둘로 나눈다. 로그를 닫는 일과 여는 일이 따로라 match 로 바로 가른다.
#   끝난 사유를 싣는다 → 싣지 않는다. 참여자 단말은 진행자가 끝냈는지, 진행자가 다시 켜져 세션이 없어졌는지 모른다.


@dataclass(frozen=True)
class SessionStarted:
    """세션이 시작됐다. A → B. 위 "세션 시작 · 종료" 절."""

    # 새 세션 ID. floor_state 의 session_id 그대로다(예: "s-e0000001-1"). None 은 오지 않는다. 세션이 없으면 보내지 않는다.
    session_id: str


@dataclass(frozen=True)
class SessionEnded:
    """세션이 끝났다. A → B. 위 "세션 시작 · 종료" 절."""

    # 끝난 세션 ID. 바로 앞 SessionStarted 의 session_id 와 같다.
    # B 가 지금 세션을 따로 기억하지 않아도 어느 로그를 닫는지 안다.
    session_id: str


# =====================================================================
# B → A
# =====================================================================


@dataclass(frozen=True)
class Spoken:
    """보낼 발화. 쉼마다 하나. B → A. (5절 "발화 텍스트", SRS IF-C03, 안건 ①)

    누가    B(ASR 어댑터 B-3)가 보내고 A 가 받는다. A 가 보낼지 정하고 MQTT utterance 로 보낸다.
    스레드  B 는 ASR 작업 스레드에서 만든다(목 ASR 이면 마이크 콜백 스레드). call_soon_threadsafe 로 넘긴다.
            A 는 루프 스레드에서 받는다.
    언제    ASR 이 문장 하나를 확정했을 때. 빈 결과나 걸러진 것은 보내지 않는다(B-3).
            마이크를 닫은 뒤에도 하던 문장 하나가 온다(D-32).

    왜 필요한가
      말을 글로 받아 적는 것은 B(ASR)이고, MQTT 로 다른 단말에 보내는 것은 A 다.
      그 사이를 잇는 것이 이 사건이다. -99 의 node.py 는 표준 입력 대신 이것을 받아 보낸다.

    index · msg_id · session_id · sender 는 A 가 붙인다. B 는 모른다.
    MQTT 메시지 모양이 바뀌어도 B 는 고칠 것이 없다.
    """

    # D-98(STT 확인 화면)을 "임시 발행 + 재생 보류" 로 바꾸면
    # 여기에 "임시" 와 "취소" 가 더해질 수 있다. D-98 이 정해진 뒤 다시 본다.

    # 발언 번호. MicOpen 에서 받은 값을 그대로 싣는다.
    # 마이크를 닫은 뒤에 늦게 온 문장에 새 발언 번호가 붙지 않게 한다(안건 ①).
    # A 는 이 값과 닫은 사유로 이 문장을 보낼지 가린다.
    # 반납(본인 · 시간 초과 · 장치 실패)이면 보내고, 회수 네 가지면 버린다(D-32, F-04-R4).
    # 버린 대안: A 가 보낼 때 지금 발언 번호를 붙인다 → asr.stop() 이 작업 스레드를 기다리는 동안
    #   A 가 다음 발언 상태를 받으면, 앞 발언의 마지막 문장에 다음 발언의 번호가 붙는다.
    # SRS IF-C03 원안에는 없던 필드다. 안건 ① 을 따라 더했다.
    turn: int

    # 이 문장의 언어. "ko" 또는 "en". 받는 단말의 A 가 번역할지 정할 때 쓴다(F-02).
    lang: str

    # 받아 적은 원문. A 는 이것을 고치지 않고 MQTT utterance 의 text 로 보낸다.
    text: str

    # B 가 매기는 이 발화의 이름. 단말 안에서 겹치지 않는다(예: uuid4().hex).
    # B 의 로그 줄(asr_done 등)과 A 의 MQTT 발행 줄(mqtt_pub)을 잇는다(-55).
    # msg_id 는 A 가 보낼 때 만들어서 B 쪽 줄에는 없다. 그래서 B 가 먼저 이름을 붙인다.
    # 이번에는 local_id 를 싣는 것만 한다(안건 ④). 로그 함수 모양과 stage 이름은 contract/ 에,
    # 파일 쓰기는 B 쪽에 두는 쪽으로 -55 에서 정한다.
    local_id: str

    # 이 단말 사용자가 설정 화면에서 고른 합성 목소리 ("female" / "male"). 듣는 단말이 이 목소리로 낸다.
    # 안 골랐으면 None. A 는 고치지 않고 utterance 의 voice 칸에 싣는다 (None 이면 칸을 안 만든다, pub.py).
    voice: str | None


@dataclass(frozen=True)
class SilenceReached:
    """무음이 한도에 닿았다. 개방 한 번에 한 번. B → A. (5절 "무음 신호", SRS IF-C04, D-30, 안건 ③)

    누가    B(오디오 어댑터 B-2)가 보내고 A 가 받는다. A 는 floor.Release(나, turn, TIMEOUT) 을 만든다.
    스레드  B 는 마이크 상태를 가진 작업 스레드에서 잰다. call_soon_threadsafe 로 넘긴다.
            A 는 루프 스레드에서 받는다.
    언제    "지금 − 마지막으로 들은 시각" 이 MicOpen.silence_limit_s 에 닿았을 때(모델 래퍼 계약 v2).
            들은 시각 = 마지막 글자, 글자가 아직 없으면 연 시각. 그리고 말소리(VAD 가 말로 보고
            소리가 문턱 이상)도 시계를 다시 센다. 단 말소리만으로는 마지막 글자 + 한도 + 20초를
            넘기지 않는다 (S15P31E111-197, device/silence.py).

    왜 필요한가
      무음 한도 동안 말이 없으면 발언권을 돌려받아야 다른 사람이 말할 수 있다(D-03).
      말이 있는지는 ASR 이 글자를 낸 시각과 VAD 말소리 시각으로 안다. 둘 다 B 에 있다.
      "닿으면 반납" 은 규칙이라 A 에 있다. 그래서 B 가 재고 A 가 반납한다(D-30).

    버린 대안
      A 가 루프에서 loop.call_later 로 잰다 → B 가 재고 한 번만 알린다(D-30 유지).
        A 가 재면 이 사건 하나와 B 의 감시 스레드 하나는 준다. 하지만 D-30 을 뒤집어야 한다.
        또 화면의 "무음 n초 / 무음 한도" 는 B 가 만드는데, 그 경과 초를 A 가 B 에 따로 줘야 한다.
      마이크 콜백 안에서 잰다 → 콜백 밖에서 잰다.
        장치가 블록을 안 주면 콜백이 안 불려 검사가 돌지 않는다. 그러면 발언권이 안 풀린다.
    """

    # 발언 번호. MicOpen 에서 받은 값을 그대로 싣는다.
    # 지금 내 발언 번호가 아니면 A 는 버린다. 다음 발언이 시작된 뒤에 늦게 온 신호다.
    # floor.py 의 Release 도 turn 이 다르면 상태를 다시 알리기만 한다.
    turn: int


class FaultKind(str, Enum):
    """무엇이 실패했나. DeviceFault 가 쓴다. A 는 로그에만 적고 이 값으로 규칙을 정하지 않는다."""

    MIC_OPEN = "mic_open"  # 마이크를 못 열었다
    STT_LOAD = "stt_load"  # 받아 적는 모델을 못 올렸다
    MIC_LOST = "mic_lost"  # 발언 중에 오디오 장치(USB 카드)가 빠졌다 (S15P31E111-218). 반납은 위 둘과 같다


@dataclass(frozen=True)
class DeviceFault:
    """마이크나 받아 적는 모델이 실패했다. B → A. (S15P31E111-167)

    누가    B 가 보내고 A 가 받는다. 지금 발언의 실패면 A 는 floor.Release(나, turn, DEVICE_FAULT) 를 만든다.
    스레드  B 는 작업 스레드에서 만든다. to_control 이 루프로 넘긴다. A 는 루프 스레드에서 받는다.
    언제    마이크를 열다 실패했을 때, 받아 적는 모델을 올리다 실패했을 때, 발언 중에 오디오 장치가 빠졌을 때(-218).

    왜 필요한가
      실패해도 A 는 마이크가 열린 줄로 안다. 아무도 말하지 못하는데 무음 한도까지 발언 중으로 남는다.
      실패는 B 만 알고, "실패하면 반납" 은 규칙이라 A 에 있다. SilenceReached 와 같은 나눔이다.
      사유를 진행자 화면에 내려 보내면 진행자가 그 단말을 살필 수 있다 (FloorView.reason).

    버린 대안
      SilenceReached 로 대신 알린다 → 따로 둔다. 진행자 화면에서 말이 없는 것과 장치가 죽은 것을 못 가른다.
      A 가 kind 로 반납할지 정한다 → turn 으로만 정한다. 어느 장치든 그 발언은 이어 갈 수 없다.
    """

    kind: FaultKind

    # 그 실패가 걸린 발언 번호. MicOpen 에서 받은 값을 그대로 싣는다.
    # A 는 지금 열린 마이크의 번호일 때만 반납한다. 그 밖에는 로그만 남긴다.
    # None 은 걸린 발언이 없다는 뜻이다(켤 때 모델을 올리다 실패했다). A 는 반납하지 않는다.
    turn: int | None


# =====================================================================
# B → A: 화면 조작 (5절 "화면 조작", 분담안 B-8, 이정범 요청 10/28)
# =====================================================================
#
# 진행자 화면 앱 → B(WebSocket 서버) → A. 다섯 사건이 아래를 같이 쓴다.
#
#   누가    B 가 화면 앱에서 받아 그대로 넘긴다. 거르지 않는다. 받을지는 A 가 판정한다(floor.step).
#   스레드  B 의 화면 서버가 제 스레드에서 돌면 call_soon_threadsafe 로 넘긴다.
#           같은 루프에서 돌면 그대로 넣는다. A 는 루프 스레드에서 받는다.
#   언제    진행자가 화면 앱에서 누를 때마다. 두 번 눌려도 A 가 한 번만 반영한다.
#
# 왜 필요한가
#   승인 · 회수 · 세션 시작 · 종료는 진행자 단말 안에서 바로 들어오는 발언권 사건이다(D-06).
#   진행자는 화면 앱에서 누르고, 화면 앱과 이어진 것은 B 다. 그래서 B 가 받아 A 에 넘긴다.
#
# 이름
#   floor.py 의 사건(Grant · Revoke · SessionStart · SessionEnd)과 같은 이름을 쓰지 않는다.
#   A 는 둘을 함께 import 한다. 이름이 같으면 한쪽을 별칭으로 불러야 하고, 읽을 때 헷갈린다.
#   그래서 앞에 Screen 을 붙였다. A 가 받아서 floor.py 사건으로 옮긴다.
#
#   -104 는 floor.py 에 ScreenToggle(turn) 을 새로 만들지 않는다. 여기의 ScreenToggle 을 그대로 받는다.
#   이름이 겹치지 않게 하려는 것이다. control 이 contract 를 import 하는 것은 허용된 방향이다.


@dataclass(frozen=True)
class ScreenGrant:
    """승인. B → A. device 에게 발언권을 준다. A 는 floor.Grant(device) 로 옮긴다."""

    # 대상 단말 번호. 5절 "승인(X)" 의 X 다.
    # 이정범이 10/28 에 "대상 단말 번호로 읽었다" 고 물었다. 맞다. floor.Grant(device) 도 그렇다.
    # 대기열에 없거나 끊긴 단말이면 A 가 거부한다(floor-control §4).
    device: str


@dataclass(frozen=True)
class ScreenRevoke:
    """회수. B → A. A 는 floor.Revoke(device) 로 옮긴다."""

    # 대상 = 화면이 누를 때 본 지금 발언자.
    # 대상을 실어야 두 번 눌렸을 때 다음 발언자까지 회수되지 않는다.
    # 첫 누름으로 회수되고 다른 사람이 승인된 뒤에 둘째 누름이 오면, 대상이 달라 A 가 무시한다.
    device: str


@dataclass(frozen=True)
class ScreenSessionStart:
    """세션 시작. B → A. A 는 floor.SessionStart(새 ID) 로 옮긴다.

    필드가 없다. 세션 ID 는 A 가 만든다(분담안 A-10). 화면은 시작하라고만 한다.
    """


@dataclass(frozen=True)
class ScreenSessionEnd:
    """세션 종료. B → A. A 는 floor.SessionEnd() 로 옮긴다.

    필드가 없다. 진행자 단말에는 세션이 하나뿐이라 어느 세션인지 말할 필요가 없다.
    """


@dataclass(frozen=True)
class ScreenToggle:
    """진행자 발언 토글(D-87 ②). B → A.

    진행자가 화면에서 자기 발언을 켜고 끈다. 누를 때 상태에 따라 무엇이 되는지는 A 가 판정한다.
    """

    # 화면이 누를 때 본 FloorView.turn.
    # 토글은 두 번 오면 원래대로 돌아간다. 같은 누름이 두 번 와도 A 가 이 값으로 한 번만 바꾼다.
    turn: int


# =====================================================================
# B → A: 버튼 Event (S15P31E111-167, 이정범 제안 11/05)
# =====================================================================


class ButtonIntent(str, Enum):
    """화면 버튼에 적힌 뜻. ButtonPress.intent 가 쓴다. 물리 버튼에는 없다."""

    REQUEST = "request"  # 신청
    CANCEL = "cancel"  # 취소
    RELEASE = "release"  # 종료


@dataclass(frozen=True)
class ButtonPress:
    """버튼을 한 번 눌렀다. 물리 버튼과 참여자 화면 버튼이 같이 쓴다. B → A.

    누가    B 가 보내고 A 가 받는다. 거르지 않는다. 받을지는 A 가 판정한다(control/node.py on_button).
    스레드  물리 버튼은 gpiozero 스레드, 화면 버튼은 루프 스레드에서 만든다. to_control 이 루프로 넘긴다.
            A 는 루프 스레드에서 받는다.
    언제    누를 때마다 하나.

    왜 필요한가
      물리 버튼 한 번의 뜻(요청 · 취소 · 반납)은 발언권 상태로 정해진다. 그 상태는 A 에 있다.
      화면 버튼은 글자를 보고 누른다. 상태만으로 뜻을 정하면, 취소를 눌렀는데 이미 대기일 때 요청으로 뒤집힌다.
      그래서 화면 버튼은 적힌 뜻을 싣고, A 는 지금 상태와 맞을 때만 받는다.

    판정 (참여자 단말)
      끊겼으면 disconnected, 세션 전이면 no_session 이다. 물리 버튼도 여기서 멈춘다.
      intent 없음   대기 → 요청, 요청 중 → 취소, 발언 중 → 반납 (floor_link.LocalFloor.button)
      REQUEST      대기일 때만
      CANCEL       요청 중이면 취소, 발언 중이면 반납 (ADR-0004)
      RELEASE      발언 중일 때만
      상태가 안 맞으면 wrong_state 다. RELEASE 는 turn 이 있고 지금과 다르면 stale_turn 이다.

    판정 (진행자 단말)
      intent 없음은 floor.ModeratorButton 이다. intent 가 있으면 wrong_state 다.
      진행자 화면은 이 사건을 쓰지 않는다. 진행자 발언은 ScreenToggle 이다.

    결과
      intent 가 있을 때만 CommandResult 를 하나 돌려준다. 물리 버튼에는 돌려주지 않는다.
      돌려줄 화면이 없다. 거부된 물리 버튼은 A 의 로그에만 남는다.

    버린 대안
      사건 넷(물리 하나 + 화면 셋) → 하나로 한다. 계약과 B 코드가 늘고, turn 때문에 화면 앱도 고쳐야 한다.
      사건 하나에 뜻 없음 → 화면 버튼은 뜻을 싣는다. 엇갈리면 뜻이 뒤집힌다.
    """

    # 화면 버튼에 적힌 뜻. None 이면 물리 버튼이다.
    intent: ButtonIntent | None = None

    # 화면이 누를 때 본 FloorView.turn. 선택이다. 지금 화면 앱은 안 싣는다.
    # RELEASE 에서만 본다. 신청과 취소 사이에는 발언 번호가 바뀌지 않아 걸러 낼 것이 없다.
    # ⚠️ 안 실으면 종료가 닿기 전에 반납 · 재요청 · 재승인이 끝난 경우를 못 거른다. 그 종료는 새 발언을 끝낸다.
    turn: int | None = None


class RejectReason(str, Enum):
    """화면 조작을 받지 않은 사유. CommandResult 가 쓴다. (SRS IF-W07 사유 코드, -137)

    A 가 판정에서 정한다(control/floor.py refusal, control/node.py press_refusal). B 는 화면 문구로 바꿔 보인다(F-09-R5).
    not_speaker · stale_turn 은 IF-W07 에 없다. 화면 조작이 대상과 발언 번호를 싣기 때문에 생긴 사유다.
    wrong_state 는 -167 에서 더했다. 화면 버튼이 뜻을 싣기 때문에 생긴 사유다.
    """

    NOT_MODERATOR = "not_moderator"  # 진행자 조작(Screen* 다섯)이 참여자 단말에 왔다. ButtonPress 에는 쓰지 않는다
    WRONG_STATE = "wrong_state"  # 화면 버튼의 뜻이 지금 상태와 안 맞는다 (ButtonPress)
    DISCONNECTED = "disconnected"  # 이 단말이 자기 브로커와 끊긴 동안이다 (D-91)
    NO_SESSION = "no_session"  # 세션 전이다
    SESSION_ACTIVE = "session_active"  # 이미 세션 중이다
    SPEAKER_BUSY = "speaker_busy"  # 누군가 발언 중이다. 먼저 회수한다 (F-07-R8)
    DEVICE_DISCONNECTED = "device_disconnected"  # 승인 대상이 끊겼다 (처리표 #7)
    NOT_IN_QUEUE = "not_in_queue"  # 승인 대상이 대기열에 없다
    NO_SPEAKER = "no_speaker"  # 회수할 발언자가 없다
    NOT_SPEAKER = "not_speaker"  # 회수 대상이 지금 발언자가 아니다 (두 번 누름)
    MODERATOR_SPEAKING = "moderator_speaking"  # 진행자 발언은 회수하지 않는다. 토글로 반납한다
    STALE_TURN = "stale_turn"  # 토글이 본 발언 번호가 지금과 다르다 (늦게 온 누름)


@dataclass(frozen=True)
class CommandResult:
    """화면 조작 하나의 결과. A → B. (SRS IF-C12 "명령 결과", -137)

    누가    A 가 보내고 B(WebSocket 서버 B-8)가 받는다. 거부면 B 가 화면에 사유를 보인다(IF-W07, F-09-R5).
    스레드  A 가 루프 스레드에서 보낸다. B 는 바로 돌아온다.
    언제    화면 조작을 하나 받을 때마다 하나. A 가 받은 순서대로. 받아들였어도 거부했어도 보낸다.
            참여자 단말에 온 진행자 조작(Screen* 다섯)은 not_moderator 로 돌려준다.
            참여자 화면 버튼(intent 가 있는 ButtonPress)은 참여자 단말이 판정해 돌려준다.
            물리 버튼(intent 가 없는 ButtonPress)에는 돌려주지 않는다.

    왜 필요한가
      거부는 A 가 판정한다. 화면 앱이 버튼을 막아도 A 가 다시 검사한다(F-09-R4).
      상태가 그대로라서 FloorView 로는 거부를 알 수 없다. 그래서 따로 돌려준다.

    버린 대안
      거부일 때만 보낸다 → 조작마다 보낸다. 화면 조작에는 cmd_id 가 없다.
        B 가 기다리는 cmd_id 를 언제 지울지 알려면 받아들인 것도 알아야 한다.
      화면 조작 다섯에 cmd_id 를 더한다 → command 에 받은 사건을 그대로 싣는다. 같은 프로세스라서
        B 는 넘긴 사건과 `is` 로 맞춰 제 cmd_id 를 찾는다. 다섯의 모양은 MR !41 합의 그대로다.
        ⚠️ 사건을 사전 키로 쓰지 않는다. 다섯은 frozen dataclass 라 값이 같으면 해시도 같다.
        같은 단말에 승인을 두 번 누르면 두 사건이 한 키가 되어 첫 cmd_id 가 남는다. ButtonPress 도 같다.
    """

    # 받은 화면 조작. B 가 넘긴 객체 그대로다.
    command: ScreenGrant | ScreenRevoke | ScreenSessionStart | ScreenSessionEnd | ScreenToggle | ButtonPress

    # 받아들였나. True 면 발언권 상태가 바뀌었다. 바뀐 값은 FloorView 로 따로 온다.
    accepted: bool

    # 거부 사유. 받아들였으면 None.
    reason: RejectReason | None


# =====================================================================
# B → A: 설정 중 언어 (S15P31E111-203)
# =====================================================================


@dataclass(frozen=True)
class LangChanged:
    """이 단말 언어가 바뀌었다. 다시 띄우지 않고 건다. B → A.

    누가    B 가 보내고 A 가 받는다. A 는 받은 발화의 번역 판정(receive_filter #7)에 쓸 내 언어를 바꾼다.
    스레드  B 는 루프 스레드에서 만든다(화면 앱의 PUT /api/config, device/rest_api.py). to_control 이 루프로 넘긴다.
            A 는 루프 스레드에서 받는다.
    언제    화면에서 고른 언어를 설정 파일에 저장했고, 그 값이 지금 돌고 있는 언어와 다를 때 한 번.
            같은 값을 다시 저장하면 보내지 않는다.

    왜 필요한가
      받은 발화를 옮길지는 A 가 내 언어로 판정한다(Play.translate). 옮기는 일과 받아 적는 일은 B 가 한다.
      화면 설정은 B 가 받는다. 그래서 B 가 제 쪽을 바꾸고 A 에 알린다.
      2026-11-09 17:02 실기기에서 화면 언어가 백엔드에 안 닿아, 한국어 발화가 en 꼬리표로 나가고
      받은 쪽은 en→ko 로 「옮겨」 한국어를 그대로 냈다 (S15P31E111-203 배경).

    순서
      B 는 이것을 보내기 전에 제 쪽을 바꾼다. 받아 적기 언어는 다음 MicOpen 부터, 옮길 도착 언어는
      다음에 받는 Play 부터다. 이미 열린 발언과 이미 받은 Play 는 옛 언어 그대로 끝난다.
      ⚠️ A 가 이것을 받기 전에 루프 큐에 이미 들어 있던 발화는 A 가 옛 언어로 판정한다. 그 발화에 한해
         B 의 도착 언어와 어긋난다. 언어는 Join 때 바꾸므로 그 틈에 발화가 끼는 일은 드물다고 보고 막지 않았다.

    버린 대안
      A 가 화면 명령으로 직접 받는다 → B 가 받는다. 화면 앱과 이어진 것이 B 다(화면 조작과 같다).
      설정 사건 하나(단말 번호 · 역할 · 언어) → 언어만. 역할은 발언권 판정과 브로커 구독이 통째로 달라져
        다시 띄워야 한다(device/rest_api.py 머리). 단말 번호도 같다. 다시 띄우지 않고 걸 수 있는 것은 언어뿐이다.
      Play 에 도착 언어를 싣는다 → 싣지 않는다. Play 를 만드는 자리(A · 가짜 B · 시험)가 다 바뀐다.
    """

    # 새 언어. "ko" 또는 "en". 값 검사는 만드는 쪽(B 의 PUT /api/config)이 한다.
    lang: str


# =====================================================================
# B 객체 (A 가 B 를 부르는 길, MR !47 에서 합의)
# =====================================================================
#
# B 는 control/ 을 import 하지 않는다. 이름만 맞춘다. 셋 다 A 의 루프 스레드에서 부른다.
#   start(to_control)  처음 한 번. to_control 이 B → A 입구다. B 는 제 스레드에서 불러도 된다
#   handle(event)      A → B 사건 하나 (ToDevice)
#   close()            끝낼 때 한 번
#
# handle 은 받아서 큐에 넣고 돌아온다. 느린 일(마이크 열기 · 재생)은 B 가 제 스레드에서 한다.
#   마이크 열기는 Pi 에서 처음 100.2 ms, 그 뒤 38.1 ms 걸린다(!36 실측). 루프에서 하면 그동안 MQTT 를 못 받는다.
# 버튼 입력의 state_changed() 는 DeviceState.status 가 바뀔 때만 부른다. has_requests(대기열) · moderator(진행자)만
#   바뀐 것은 보지 않는다. A 는 그 둘만 바뀌어도 DeviceState 를 다시 보낸다. 그때마다 부르면 버튼이 settle_s(0.3초)씩 계속 막힌다.


# 방향별 묶음. 받는 쪽이 match · isinstance 로 가를 때 쓴다.
# 사건을 더하면 여기에도 넣는다. 안 넣으면 tests/test_events.py 가 잡는다.
ToDevice = MicOpen | MicClose | Play | StopPlay | DeviceState | FloorView | CommandResult | SessionStarted | SessionEnded  # A → B
ToControl = (  # B → A
    Spoken
    | SilenceReached
    | DeviceFault
    | ScreenGrant
    | ScreenRevoke
    | ScreenSessionStart
    | ScreenSessionEnd
    | ScreenToggle
    | ButtonPress
    | LangChanged
)
