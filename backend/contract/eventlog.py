# eventlog.py: 계측 로그 한 줄의 모양과 쓰는 함수 (S15P31E111-55, SRS N-02 계측 로그 형식)
#
# 한 줄 = 한 사건, JSON 한 줄을 표준 출력에 쓴다. 단말에서는 systemd → journald → 로그 운반기(-115) → Loki.
# 우선순위(level)는 journald 가 정하므로 줄 안에 넣지 않는다.
# A(control/)와 B(device/)가 같은 EventLog 하나에 쓴다. 그래서 줄 모양과 stage 이름을 여기 둔다.
# ⚠️ 락은 이 함수의 줄끼리만 막는다. 같은 표준 출력에 print 하는 코드와는 섞일 수 있다.
#
# ---- 줄 모양 v2 (S15P31E111-183) ----
#
#   v · device · stage · mono_ns · wall_ms · session · turn · utt · local_id · extra
#
# session · turn 을 맨 위로 올렸다. 그래야 발화 번호가 생기기 전의 줄(말 끝, STT 결과, 마이크)도 같은 키로 묶인다.
# utt 를 주면 거기서 읽는다. v1 줄은 이 칸이 없고 extra 에 있을 수 있다. 읽는 쪽이 둘 다 본다 (tools/e2e_demo/report.py).
#
# ⚠️ at_ns 를 주면 지나간 시각을 찍는다. 말 끝은 VAD 가 문장을 확정한 뒤에야 알고, 첫 소리는 장치 스레드에서 I/O 를
#    할 수 없어서다. 그래서 파일의 줄 순서와 mono_ns 순서가 다를 수 있다. 시각 순서가 필요하면 mono_ns 로 정렬한다.
#
# ⚠️ 원문은 기본으로 안 쓴다. extra 의 text · clause 는 글자 수(chars)로 바뀐다. keep_text=True 일 때만 원문도 쓴다.
#    여기 한 곳에서 막는다. 부르는 쪽이 저마다 가리면 한 곳만 빠져도 원문이 EC2 까지 간다 (infra/monitoring/e2e-trace.md).
#
# ❓ 합의 필요: 공통 로그 함수는 SRS N-02 에서 이정범 담당이다. 여기 두면 A·B 공동이 된다.

import json
import threading
import time
from enum import Enum


class Stage(str, Enum):
    """사건 이름. SRS N-02 stage 표 + A 가 더한 넷(아래 "SRS 에 더할 줄") + -183 이 더한 줄. 표에 없는 이름은 EventLog.event 가 거부한다."""

    # 발언 단말 · B(ASR)
    SPEECH_START = "speech_start"
    SPEECH_END = "speech_end"  # 주 지표의 시작점 (N-02-R1)
    SEG_FINAL = "seg_final"
    ASR_DONE = "asr_done"
    ASR_DROPPED = "asr_dropped"

    # A (control/mqtt_log.py)
    MQTT_PUB = "mqtt_pub"  # 발언 단말. utterance 발행
    MQTT_RECV = "mqtt_recv"  # 수신 단말. 받아서 재생 쪽으로 넘김
    MQTT_DROP = "mqtt_drop"  # 수신 단말. 받아서 버림. SRS v1.1 에 더할 줄
    MQTT_UNSENT = "mqtt_unsent"  # 발언 단말. 만든 utterance 를 보내지 않음(text 한도 넘음). SRS 에 더할 줄 (-139)
    FLOOR_PUB = "floor_pub"  # 진행자 단말. floor_state 발행. 명령 추적과 시계 차 추정에 쓴다 (-183)
    FLOOR_RECV = "floor_recv"  # 참여자 단말. floor_state 받아들임 (-183)
    LINK_DOWN = "link_down"  # 모든 단말. 브로커 끊김 · 다른 단말 offline (F-12-R11·R14). SRS 에 더할 줄 (-139)
    LINK_UP = "link_up"  # 모든 단말. 브로커 접속 · 다른 단말 online. SRS 에 더할 줄 (-139)

    # 수신 단말 · B
    PLAY_CMD = "play_cmd"  # 적체 판정 기준 시각 (D-35)
    MT_START = "mt_start"
    MT_FIRST_TOKEN = "mt_first_token"
    MT_FIRST_FRAGMENT = "mt_first_fragment"
    MT_DONE = "mt_done"
    MT_FAILED = "mt_failed"
    TTS_FIRST_IN = "tts_first_in"
    TTS_FIRST_AUDIO = "tts_first_audio"  # 합성기가 낸 첫 조각. 주 지표의 끝점 (N-02-R1)
    PLAY_START = "play_start"  # 장치에 첫 샘플을 넘긴 순간. 합성 첫 조각보다 늦다 (device/play.py 시작 규칙, -183)
    PLAY_DONE = "play_done"  # 장치에 마지막 샘플을 넘긴 순간 (-183 부터. e2e_demo 는 합성을 다 만든 때다)
    DROPPED = "dropped"

    # 발언 단말 · B (-183)
    MIC_OPEN = "mic_open"
    MIC_CLOSE = "mic_close"

    # 화면 앱 ↔ B (-183). screen_* 는 B 가 본 것, client_* 는 화면 앱이 본 것을 B 가 대신 쓴 것이다
    SCREEN_CMD = "screen_cmd"
    SCREEN_RESULT = "screen_result"
    SCREEN_PUSH = "screen_push"  # 자막 하나를 화면에 밀었다. 화면이 받은 seq 와 발화 키를 잇는다
    CLIENT_CMD = "client_cmd"
    CLIENT_STATE = "client_state"
    CLIENT_WS = "client_ws"


TEXT_FIELDS = ("text", "clause")  # 발화 원문이 드는 extra 칸. 기본으로 글자 수만 남긴다


def utt_key(session_id, turn, sender, index):
    """발화 키 "세션/발언 번호/발신 단말/발화 번호". 수신 거르기 #3 의 중복 키와 같은 네 값이다."""
    return f"{session_id}/{turn}/{sender}/{index}"


def split_utt(utt):
    """발화 키에서 (세션, 발언 번호). 키 모양이 아니면 (None, None)."""
    parts = utt.split("/")
    if len(parts) != 4 or not parts[1].isdecimal():
        return None, None
    return parts[0], int(parts[1])


class EventLog:
    """한 단말의 계측 로그. out 은 write·flush 가 있는 글 스트림이다. None 이면 쓰지 않는다."""

    def __init__(self, device, out=None, *, keep_text=False):
        self.device = device
        self.keep_text = keep_text
        self.failed = 0  # 못 쓴 줄 수
        self._out = out
        self._lock = threading.Lock()  # A 는 루프 스레드, B 는 작업 스레드에서 쓴다. 줄이 섞이지 않게 한다

    @property
    def enabled(self):
        """줄을 쓰나. 꺼져 있으면 부르는 쪽이 값을 만드는 일까지 건너뛴다."""
        return self._out is not None

    def _stage_name(self, stage):
        return Stage(stage).value  # 이름이 틀리면 로그를 안 쓰는 실행에서도 바로 터진다

    def event(self, stage, utt=None, *, local_id=None, session=None, turn=None, at_ns=None, **extra):
        """사건 한 줄. utt 는 utt_key() 값, local_id 는 contract.events.Spoken.local_id, extra 는 JSON 값만.

        session · turn 을 안 주면 utt 에서 읽는다. at_ns 는 time.monotonic_ns() 값이다. 주면 그 시각을 찍는다.
        """
        stage = self._stage_name(stage)
        if self._out is None:
            return
        if utt is not None and session is None:
            session, turn = split_utt(utt)
        for field in TEXT_FIELDS:
            if field in extra:
                extra["chars"] = len(extra[field])
                if not self.keep_text:
                    del extra[field]
        with self._lock:  # 시각도 락 안에서 잰다. at_ns 가 없는 줄끼리는 줄 순서가 mono_ns 순서와 같다
            mono_ns = time.monotonic_ns()
            wall_ms = time.time_ns() // 1_000_000
            if at_ns is not None:
                wall_ms -= (mono_ns - at_ns) // 1_000_000
                mono_ns = at_ns
            line = {
                "v": 2,
                "device": self.device,
                "stage": stage,
                "mono_ns": mono_ns,  # 단말 사이에서 빼지 않는다 (SRS A-05)
                "wall_ms": wall_ms,
                "session": session,
                "turn": turn,
                "utt": utt,
                "local_id": local_id,
                "extra": extra,
            }
            text = json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n"
            try:
                self._out.write(text)
                self._out.flush()  # systemd 아래 표준 출력은 파이프라 블록 단위로 쌓인다. 죽으면 쌓인 줄을 잃는다
            except (OSError, ValueError):
                # 표준 출력이 닫혔다. 로그 때문에 단말이 멈추면 안 된다 - 받아 적은 문장은 줄을 쓴 뒤에 나간다
                self.failed += 1
