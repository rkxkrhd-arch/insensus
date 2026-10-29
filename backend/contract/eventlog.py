# eventlog.py: 계측 로그 한 줄의 모양과 쓰는 함수 (S15P31E111-55, SRS N-02 계측 로그 형식)
#
# 한 줄 = 한 사건, JSON 한 줄을 표준 출력에 쓴다. 단말에서는 systemd → journald → 로그 운반기(-115) → Loki.
# 우선순위(level)는 journald 가 정하므로 줄 안에 넣지 않는다.
# A(control/)와 B(device/)가 같은 EventLog 하나에 쓴다. 그래서 줄 모양과 stage 이름을 여기 둔다.
# ⚠️ 락은 이 함수의 줄끼리만 막는다. 같은 표준 출력에 print 하는 코드와는 섞일 수 있다.
#
# ❓ 합의 필요: 공통 로그 함수는 SRS N-02 에서 이정범 담당이다. 여기 두면 A·B 공동이 된다.

import json
import threading
import time
from enum import Enum


class Stage(str, Enum):
    """사건 이름. SRS N-02 stage 표 + A 가 더한 넷(아래 "SRS 에 더할 줄"). 표에 없는 이름은 EventLog.event 가 거부한다."""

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
    TTS_FIRST_AUDIO = "tts_first_audio"  # 주 지표의 끝점 (N-02-R1)
    PLAY_DONE = "play_done"
    DROPPED = "dropped"


def utt_key(session_id, turn, sender, index):
    """발화 키 "세션/발언 번호/발신 단말/발화 번호". 수신 거르기 #3 의 중복 키와 같은 네 값이다."""
    return f"{session_id}/{turn}/{sender}/{index}"


class EventLog:
    """한 단말의 계측 로그. out 은 write·flush 가 있는 글 스트림이다. None 이면 쓰지 않는다."""

    def __init__(self, device, out=None):
        self.device = device
        self._out = out
        self._lock = threading.Lock()  # A 는 루프 스레드, B 는 작업 스레드에서 쓴다. 줄이 섞이지 않게 한다

    def event(self, stage, utt=None, *, local_id=None, **extra):
        """사건 한 줄. utt 는 utt_key() 값, local_id 는 contract.events.Spoken.local_id, extra 는 JSON 값만."""
        stage = Stage(stage)  # 이름이 틀리면 로그를 안 쓰는 실행에서도 바로 터진다
        if self._out is None:
            return
        with self._lock:  # 시각도 락 안에서 잰다. 그래야 줄 순서가 mono_ns 순서와 같다
            line = {
                "v": 1,
                "device": self.device,
                "stage": stage.value,
                "mono_ns": time.monotonic_ns(),  # 단말 사이에서 빼지 않는다 (SRS A-05)
                "wall_ms": time.time_ns() // 1_000_000,
                "utt": utt,
                "local_id": local_id,
                "extra": extra,
            }
            self._out.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n")
            self._out.flush()  # systemd 아래 표준 출력은 파이프라 블록 단위로 쌓인다. 죽으면 쌓인 줄을 잃는다
