# receive_filter.py: 받은 발화 원문 거르기 (S15P31E111-44, #7 은 -98, #4·#5 는 -120)
#
# 정본: docs/04-architecture/mqtt-protocol.md §6 "수신 검증" 표 = SRS §5.1.6.
#
#   #1 스키마가 맞는가 (lang 이 ko·en 인가 포함)     → 아니면 DROP (schema)
#   #2 session_id 가 지금 세션인가                  → 아니면 DROP (other_session)   F-04-R9
#   #3 (session_id, turn, sender, index)를 받았나   → 받았으면 DROP (duplicate)      F-04-R5
#   #4 sender 가 그 turn 의 발언자였나              → 아니면 DROP (not_speaker)       D-08
#                                                     그 turn 을 모르면 DROP (unknown_turn)
#   #5 그 turn 이 끼어들기로 끝났나                 → 그렇면 DROP (barge_in)         F-06-R8, F-07-R13
#      그 turn 이 진행자 회수로 끝났나              → 그렇면 DROP (moderator)        S15P31E111-242
#      그 turn 이 끊김 회수로 끝났나                → 그렇면 DROP (disconnect)       S15P31E111-168
#      본인 반납·시간 초과로 끝났으면 통과한다
#      ⚠️ 끼어들기 · 진행자 회수는 받아 둔 발화의 재생도 멈춘다 (device_link.py STOPS). 여기서 늦은 것을 통과시키면
#         멈춘 소리 뒤에 그 사람 문장이 다시 들린다
#   #6 sender 가 나인가                             → 나면 SELF, 재생 안 함          F-05-R1·R2
#   통과                                            → PLAY
#   #7 lang 이 내 언어와 다른가                     → PLAY 에 translate 를 붙인다    F-02, F-04-R7
#
# #4·#5 는 Turns(최근 발언 기억)로 본다. Turns 는 LocalFloor 가 floor_state 를 받을 때마다 채운다.
#
# 순수 로직이다. MQTT·시계·파일을 쓰지 않는다. 그래서 브로커 없이 pytest 로 시험한다.
# 시험은 tests/test_receive_filter.py.

from dataclasses import dataclass
from enum import Enum

from contract.events import EndReason
from control.floor import Kind

MAX_TEXT = 500  # 발화 원문 최대 글자 수. ⚠️ 잠정값 (mqtt-protocol §4.6)
KEEP_TURNS = 8  # 기억할 최근 발언 수. ⚠️ 우리가 정한 값. 늦게 오는 발화는 바로 앞 발언 것이다

# 받을 수 있는 언어. 모델 래퍼 계약 v2 와 같다: ai/src/interp/common/types.py:9 LANGS = ("ko", "en")
# backend 는 ai 패키지를 import 하지 않는다(파트 경계). 그래서 값을 옮겨 적었다. 계약이 바뀌면 함께 고친다 (-98)
LANGS = ("ko", "en")

# utterance 필수 필드와 타입 (mqtt-protocol §4.1 공통 + §4.6). 모르는 필드는 버리지 않고 무시한다(§4.1)
REQUIRED = {
    "v": int,
    "type": str,
    "msg_id": str,
    "sender": str,
    "sent_at_ms": int,
    "session_id": str,
    "turn": int,
    "index": int,
    "lang": str,
    "text": str,
}


class Verdict(str, Enum):
    """판정. 재생 쪽(백엔드 B)에 무엇을 할지."""

    PLAY = "play"  # 재생 쪽으로 넘긴다 (#7 은 Judgement.translate)
    DROP = "drop"  # 버린다
    SELF = "self"  # 내 발화. 재생하지 않는다. 화면에 보일지는 D-10


class Reason(str, Enum):
    """판정 이유. 로그(N-02 stage 표, -55)에 그대로 남긴다."""

    OK = "ok"
    SCHEMA = "schema"  # #1
    OTHER_SESSION = "other_session"  # #2
    DUPLICATE = "duplicate"  # #3
    NOT_SPEAKER = "not_speaker"  # #4
    UNKNOWN_TURN = "unknown_turn"  # #4. 그 발언의 floor_state 를 못 받았다 (재접속, 오래됨)
    BARGE_IN = "barge_in"  # #5. 화면 원문은 남긴다(mqtt-protocol §6)
    MODERATOR = "moderator"  # #5. 진행자가 회수한 발언의 늦은 문장 (S15P31E111-242)
    DISCONNECT = "disconnect"  # #5. 끊겨 회수된 발언의 문장. 다시 붙을 때 QoS 1 로 온다
    SELF = "self"  # #6


@dataclass(frozen=True)
class Judgement:
    verdict: Verdict
    reason: Reason
    detail: str = ""  # 로그용 한 줄. #1 은 check_utterance 의 이유, #4 는 그 발언의 발언자나 먼저 온 표시
    translate: bool = False  # #7. PLAY 이고 발화 언어 ≠ 내 언어면 True. SELF·DROP 은 늘 False


def check_utterance(data):
    """#1 스키마. 문제가 있으면 이유(str)를, 없으면 None 을 돌려준다.

    -20 에서 sub.py 에 만든 것을 그대로 옮겼다. sub.py 는 이것을 import 한다.
    그래서 sub.py 는 backend/ 에서 `python -m control.sub` 로 실행한다 (10/27 결정 A).
    """
    if not isinstance(data, dict):
        return "dict 아님"

    if data.get("type") != "utterance":
        return "utterance 아님"

    for key, typ in REQUIRED.items():
        if key not in data:
            return f"{key} 없음"

        # 파이썬에서 bool은 int의 자식이라 isinstance(True, int)가 True다. true/false를 먼저 거른다
        if isinstance(data[key], bool):
            return f"{key} 타입 틀림"

        if not isinstance(data[key], typ):
            return f"{key} 타입 틀림"

    # 여기부터는 필드가 있고 타입이 맞다는 게 보장되므로 data["키"]로 바로 꺼낸다
    if data["v"] != 1:
        return "v가 1이 아님"

    if not data["text"].strip():
        return "text 빔"

    for key in ("turn", "index"):
        if data[key] < 1:
            return f"{key} 값이 1보다 작음"

    if len(data["text"]) > MAX_TEXT:
        return "text가 너무 김"

    if data["lang"] not in LANGS:
        return "lang 값이 ko·en이 아님"

    return None


class Deduper:
    """#3 중복 기억. 키 = (session_id, turn, sender, index). 세션이 바뀌면 비운다.

    QoS 1 은 "적어도 한 번" 이라 같은 발화가 두 번 올 수 있다(F-04-R5).
    키를 msg_id 가 아니라 위 네 값으로 잡는 것은 mqtt-protocol §6 #3 을 따른 것이다.
    """

    def __init__(self):
        self._session_id = None  # 지금 세션 id
        self._keys = set()  # 이 세션에서 본 키들

    def start_session(self, session_id):
        """새 세션을 시작한다. 이전 세션의 기억을 비운다 (mqtt-protocol §6 끝 줄).

        같은 id 로 다시 부르면 비우지 않는다. 비우는 것은 "세션이 바뀌면"이다.
        """
        if session_id == self._session_id:
            return
        self._session_id = session_id
        self._keys.clear()

    def seen(self, key):
        """처음 본 키면 기억하고 False, 이미 본 키면 True 를 돌려준다.

        ⚠️ 한 세션에서 기억이 끝없이 늘어난다. 상한(예: 최근 N개)이 필요한지는 실측 뒤.
        """
        if key in self._keys:
            return True
        self._keys.add(key)
        return False


class Turns:
    """#4·#5 에 쓰는 최근 발언 기억. 발언 번호 → (발언자, EndReason 또는 아직 발언 중이면 None).

    지금 세션·발언 번호는 LocalFloor 에서 읽는다. 여기에는 LocalFloor 에 없는 지난 발언만 둔다.
    세션이 바뀌면 비운다. 지금 발언 번호보다 keep 이상 앞선 발언은 잊는다.
    """

    def __init__(self, view, keep=KEEP_TURNS):
        self.view = view  # floor_link.LocalFloor
        self._session_id = None
        self._turns = {}
        self._keep = keep

    @property
    def last(self):
        return self.view.turn

    def update(self):
        """LocalFloor 가 floor_state 하나를 받아들인 뒤 부른다."""
        view = self.view
        if view.session_id != self._session_id:
            self._session_id = view.session_id
            self._turns.clear()
        if view.speaker is not None:
            self._turns.setdefault(view.turn, (view.speaker, None))  # 끝난 이유를 지우지 않는다

        # 반납·회수 알림의 device 가 끝난 발언의 발언자다. 승인 알림을 못 받았어도 여기서 채워진다
        change = view.change
        if change["kind"] in (Kind.RELEASE, Kind.REVOKE) and change.get("device"):
            reason = _end_reason(change.get("reason"))
            # 끼어들기만 같은 알림에서 진행자 발언을 연다(turn + 1). 끝난 발언은 그 앞이다 (floor._moderator_button)
            ended = view.turn - 1 if reason == EndReason.BARGE_IN else view.turn
            self._turns[ended] = (change["device"], reason)

        for turn in [t for t in self._turns if t <= view.turn - self._keep]:
            del self._turns[turn]

    def get(self, turn):
        """(발언자, 끝난 이유), 모르는 발언이면 None."""
        return self._turns.get(turn)


def _end_reason(value):
    """floor_state 의 change.reason 을 EndReason 으로. parse_state 가 이 칸을 검사하지 않아 모르는 값은 None."""
    try:
        return EndReason(value)
    except ValueError:
        return None


def utterance_key(data):
    """#3 의 키 (session_id, turn, sender, index). #1 을 통과한 data 에만 부른다."""
    return (data["session_id"], data["turn"], data["sender"], data["index"])


def judge(data, *, my_device, session_id, deduper, turns, my_lang=None):
    """받은 발화 하나를 #1 → #2 → #3 → #4 → #5 → #6 순서로 거른다. 먼저 걸린 칸에서 멈춘다.
    PLAY 면 #7 번역 필요 여부를 translate 에 붙인다.

    data      : json.loads 한 결과 (dict 가 아닐 수도 있다)
    my_device : 내 단말 번호 (예: "ssafy-02")
    session_id: 지금 세션 id. 세션 전이면 None
    deduper   : 이 단말의 Deduper (같은 것을 계속 넘긴다)
    turns     : 이 단말의 Turns. 기본값이 없다. None 을 넘기면 #4·#5 를 건너뛴다
    my_lang   : 내 단말 언어 ("ko" / "en"). None 이면 translate 는 늘 False

    돌려주는 것: Judgement

    정한 것 (10/27)
      - 세션 전(session_id 가 None)에 온 발화는 #2 에서 버린다(other_session).
        data["session_id"] 는 #1 을 통과했으면 str 이라 None 과 같을 수 없다.
      - 명세 순서대로 #3 이 #6 보다 먼저다. 그래서 자기 발화도 #3 기억에 들어간다.
      - my_lang 은 기본값 None 인 키워드 인자다. my_lang 없이 부르는 곳(node.py, 열린 MR !31)이
        깨지지 않게 했다. 단말 설정 언어를 넘기는 것은 -99.
      - turns 는 기본값 없는 키워드 인자다(-138, !48 리뷰). 기본값 None 이 있으면 새로 부르는 곳이
        빠뜨려도 #4·#5 를 조용히 건너뛴다. 건너뛰려면 turns=None 을 적는다.

    #4 에서 정한 것 (mqtt-protocol §6 D-08 의 두 안 중 "건너뛴다")
      - 지금 발언 번호보다 큰 발언의 발화는 #4·#5 를 건너뛰고 재생한다. 발언자는 승인을 받은 뒤에만 보내므로
        승인 알림보다 먼저 온 것이다. 몇 번 일어나는지 세려고 detail 에 남긴다.
      - 지난 발언인데 발언자를 모르면 버린다. 재접속 뒤 쌓여 온 발화가 여기 걸린다 (D-09 팀 안: 음성은 지금 발화만).
    """
    problem = check_utterance(data)
    if problem:
        return Judgement(Verdict.DROP, Reason.SCHEMA, problem)

    if data["session_id"] != session_id:
        return Judgement(Verdict.DROP, Reason.OTHER_SESSION)

    if deduper.seen(utterance_key(data)):
        return Judgement(Verdict.DROP, Reason.DUPLICATE)

    note = ""
    if turns is not None:
        known = turns.get(data["turn"])
        if known is None:
            if data["turn"] <= turns.last:
                return Judgement(Verdict.DROP, Reason.UNKNOWN_TURN)
            note = f"발언 {data['turn']} 이 발언권 상태보다 먼저 옴"
        elif known[0] != data["sender"]:
            return Judgement(Verdict.DROP, Reason.NOT_SPEAKER, f"발언자 {known[0]}")
        elif known[1] == EndReason.BARGE_IN:  # F-07-R13
            return Judgement(Verdict.DROP, Reason.BARGE_IN)
        elif known[1] == EndReason.MODERATOR:  # 회수 때 재생을 멈췄다 - 늦게 온 것도 안 낸다 (S15P31E111-242)
            return Judgement(Verdict.DROP, Reason.MODERATOR)
        elif known[1] == EndReason.DISCONNECT:  # 재접속 뒤에 온 지난 말이다 (S15P31E111-168)
            return Judgement(Verdict.DROP, Reason.DISCONNECT)

    if data["sender"] == my_device:
        return Judgement(Verdict.SELF, Reason.SELF)

    translate = my_lang is not None and data["lang"] != my_lang
    return Judgement(Verdict.PLAY, Reason.OK, note, translate)
