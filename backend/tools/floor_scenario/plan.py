# plan.py: 발언권 전체 시나리오 S1~S11 의 시각표 (S15P31E111-156)
#
# 한 줄 = Step(T 초, 누구, 넣을 것, 시나리오, 이름). 판정(judge.py)은 이름으로 그 줄의 T 를 찾는다.
#   T    T0 부터 잰 초. T0 = 그 단말이 「발언권: session_start」 줄을 찍은 때(S1).
#        세 단말이 같은 floor_state 알림 하나로 T0 를 잡는다. 그래서 단말 사이 시계가 달라도(핫스팟) 시각표가 맞는다.
#        단말 사이 어긋남은 그 알림이 단말마다 닿는 시간 차뿐이다. 벽시계는 단말 사이에서 빼지 않는다(A-05).
#   누구  mod 진행자 · ko 참여자(ko) · en 참여자(en). 단말 번호는 Cast 로 바꾼다
#   넣을 것  가짜 B 표준 입력 한 줄, 또는 ! 로 시작하는 프로세스 조작
#     발화        그냥 한 줄. 마이크가 열려 있을 때만 나간다 (fake_b.py:142-145)
#     /btn        버튼. 실물 버튼(main.py --gpio)도 같은 /btn 길로 들어온다 (fake_b.py:97, 140-141)
#     /screen …   진행자 화면 명령 start · grant <단말> · toggle · end. 화면 앱과 같은 길(fake_b.py:148-164 → node.py:358-377)
#     !kill9            단말 프로그램 SIGKILL. TCP 가 닫혀 브로커가 Will Delay 뒤 offline 을 알린다 (presence.py:17)
#     !start            같은 단말 프로그램을 새로 켠다 (재접속, Clean Start)
#     !stop · !cont     SIGSTOP · SIGCONT. TCP 는 열린 채 응답만 없다 = 멈춤 (presence.py:18)
#     !spawn · !unspawn 진행자 단말 프로그램을 하나 더 켠다 · 정상 종료한다 (진행자 둘 경고)
#
# 간격은 무음 한도(SILENCE_LIMIT) 안에 다음 조작이 오게 잡았다. 승인 → 마지막 발화 → 반납이 한도를 넘지 않는다.
# S4 만 일부러 한도만큼 기다린다. 끊김을 기다리는 칸(S6·S10·S11)은 Will Delay 5초·Keep Alive 7초에 여유를 더했다.
# 진행 순서는 S 번호와 다르다: 진행자 둘(S8)은 참여자 상태를 흔들어서 맨 끝에, 진행자 끊김(S10)은 그 앞에 둔다.

from dataclasses import dataclass, replace

MOD, KO, EN = "mod", "ko", "en"
WHO = (MOD, KO, EN)

READY_PAUSE = 2.0  # 초. 진행자가 참여자 둘의 online 을 본 뒤 START 까지 기다리는 시간
START = "/screen start"  # S1. 진행자 feeder 가 T0 전에 넣는다

# 한도 값. 시각표와 판정(judge.py)은 여기 값만 쓴다
SILENCE_LIMIT = 10.0  # 초. 지금 develop 의 무음 한도(device_link.py:24). 코드 값이 바뀌면 여기만 고친다
SILENCE_MARGIN = (0.5, 1.0)  # 초. 같은 로그 안에서 잰 무음 반납이 한도보다 이르거나 늦어도 되는 폭
OFFLINE_BAND = (4.0, 8.0)  # 초. 강제 종료 뒤 offline 까지 (T0 기준). Will Delay 5초 근처 (presence.py:46)


@dataclass(frozen=True)
class Cast:
    """누구 → 단말 번호. 세 Pi 에 같은 값을 줘야 한다."""

    mod: str = "ssafy-01"
    ko: str = "ssafy-02"
    en: str = "ssafy-03"
    extra: str = "ssafy-99"  # !spawn 으로 더 켜는 진행자. 세 단말과 실제 단말(4호기 포함)에 없는 번호

    def name(self, who):
        return getattr(self, who)

    def role(self, who):
        return "moderator" if who == MOD else "participant"

    @staticmethod
    def lang(who):
        return "en" if who == EN else "ko"

    def fill(self, line):
        """/screen grant {ko} 같은 자리에 단말 번호를 넣는다."""
        return line.format(mod=self.mod, ko=self.ko, en=self.en, extra=self.extra)


@dataclass(frozen=True)
class Step:
    t: float
    who: str
    line: str
    sid: str
    key: str


TABLE_LIMIT = 10.0  # 초. 아래 표의 T 는 이 한도로 적었다. 고치지 않는다
QUIET_FROM = 16  # T 초. S4 에서 마지막으로 말한 때. 이 뒤의 줄은 한도가 늘어난 만큼 밀린다

TABLE = (
    # S2 요청·승인
    Step(2, KO, "아직 발언권 없음", "S2", "ko_no_floor"),
    Step(3, KO, "/btn", "S2", "ko_request"),
    Step(5, MOD, "/screen grant {ko}", "S2", "grant_ko"),
    # S3 발화가 다른 단말에 정확히 한 번, 자기 단말 0번
    Step(7, KO, "출구는 어디에 있나요", "S3", "ko_say1"),
    Step(8, KO, "두 번째 문장입니다", "S3", "ko_say2"),
    # S4 반납(버튼) · 무음 반납. QUIET_FROM + 한도 쯤 en 의 가짜 B 가 무음을 알린다
    Step(10, KO, "/btn", "S4", "ko_release"),
    Step(12, EN, "/btn", "S4", "en_request"),
    Step(14, MOD, "/screen grant {en}", "S4", "grant_en"),
    Step(QUIET_FROM, EN, "quiet after this", "S4", "en_say"),
    Step(29, EN, "after release", "S4", "en_after"),
    # S5 끼어들기
    Step(31, KO, "/btn", "S5", "ko_request2"),
    Step(33, MOD, "/screen grant {ko}", "S5", "grant_ko2"),
    Step(35, KO, "끼어들기 전 말", "S5", "ko_before_barge"),
    Step(37, MOD, "/btn", "S5", "barge"),
    Step(39, KO, "끼어든 뒤 말", "S5", "ko_after_barge"),
    Step(40, MOD, "진행자 공지입니다", "S5", "mod_say"),
    Step(42, MOD, "/screen toggle", "S5", "mod_release"),
    # S9 동시 요청: 두 참여자가 같은 T 에 버튼
    Step(45, KO, "/btn", "S9", "both"),
    Step(45, EN, "/btn", "S9", "both_en"),
    Step(48, MOD, "/screen grant {en}", "S9", "grant_en2"),
    Step(50, EN, "동시 요청 뒤 말", "S9", "en_say2"),
    Step(52, EN, "/btn", "S9", "en_release2"),
    # S6 강제 종료 회수. ko 는 S9 부터 대기열에 있다
    Step(54, MOD, "/screen grant {ko}", "S6", "grant_ko3"),
    Step(56, KO, "!kill9", "S6", "ko_kill"),
    # S7 재접속: ko 가 꺼진 동안 en 이 말하고, ko 를 다시 켠다
    Step(64, EN, "/btn", "S7", "en_request3"),
    Step(66, MOD, "/screen grant {en}", "S7", "grant_en3"),
    Step(68, EN, "큐시험 하나", "S7", "en_gap"),
    Step(70, EN, "/btn", "S7", "en_release3"),
    Step(73, KO, "!start", "S7", "ko_restart"),
    Step(77, KO, "/btn", "S7", "ko_request4"),
    Step(79, MOD, "/screen grant {ko}", "S7", "grant_ko4"),
    Step(81, KO, "다시 켠 뒤 말", "S7", "ko_again"),
    Step(83, KO, "/btn", "S7", "ko_release4"),
    # S11 멈춤 감지: 발언 중인 en 을 멈춘다
    Step(86, EN, "/btn", "S11", "en_request5"),
    Step(88, MOD, "/screen grant {en}", "S11", "grant_en5"),
    Step(90, EN, "멈추기 전 말", "S11", "en_say5"),
    Step(91, EN, "!stop", "S11", "en_stop"),
    Step(122, EN, "!cont", "S11", "en_cont"),
    # S10 진행자 끊김: 브로커는 살아 있고 진행자 프로그램만 죽는다. ko 가 발언 중일 때 죽여 마이크가 닫히는 때를 본다
    Step(124, KO, "/btn", "S10", "ko_request6"),
    Step(126, MOD, "/screen grant {ko}", "S10", "grant_ko6"),
    Step(128, MOD, "!kill9", "S10", "mod_kill"),
    Step(130, KO, "진행자 끊긴 직후 말", "S10", "ko_before_lost"),  # Will Delay 안
    Step(136, KO, "끊김 감지 뒤 말", "S10", "ko_after_lost"),
    Step(137, KO, "/btn", "S10", "ko_btn_lost"),
    Step(139, MOD, "!start", "S10", "mod_restart"),
    Step(143, MOD, "/screen start", "S10", "restart_session"),
    # S8 진행자 둘 경고: en 의 Pi 에서 진행자를 하나 더 켠다
    Step(146, EN, "!spawn", "S8", "spawn"),
    Step(152, EN, "!unspawn", "S8", "unspawn"),
    Step(155, MOD, "/screen end", "S8", "end"),
)


def schedule(limit):
    """무음 한도가 limit 일 때의 시각표. 무음 반납을 기다리는 동안 다음 조작이 오지 않게 S4 뒤 줄을 민다."""
    return tuple(replace(s, t=s.t + limit - TABLE_LIMIT) if s.t > QUIET_FROM else s for s in TABLE)


STEPS = schedule(SILENCE_LIMIT)
AT = {s.key: s.t for s in STEPS}
END = max(AT.values()) + 5  # T 초. 모든 단말이 이때 정상 종료한다


def steps_for(who):
    return [s for s in STEPS if s.who == who]
