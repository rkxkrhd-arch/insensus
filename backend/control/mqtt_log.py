# mqtt_log.py: 백엔드 A 의 계측 로그 줄 mqtt_pub · mqtt_recv · mqtt_drop (S15P31E111-55)
#             · mqtt_unsent · link_down · link_up (S15P31E111-139)
#             · floor_pub · floor_recv (S15P31E111-183)
#
# 받은 utterance 하나 = 줄 하나 (mqtt_recv 또는 mqtt_drop). 그래서 받은 수 = recv + drop 이다.
# F-04-AC2 세는 법: 유실 = 보낸 쪽 mqtt_pub 의 utt 가 받는 쪽 mqtt_recv 에 없음,
#   중복 처리 = mqtt_recv 에 같은 utt 가 둘, 순서 뒤바뀜 = mqtt_recv 에서 같은 발언의 발화 번호가 줄어듦.
# 버림 이유는 receive_filter.Reason 값을 그대로 쓴다 (schema · other_session · duplicate · self).
# mqtt_unsent 는 발화 번호를 받은 뒤 안 보낸 것이다. 그래서 받는 쪽에서 그 번호가 비어도 유실이 아니다.
#
# floor_pub · floor_recv 는 (epoch, seq) 로 이어진다. 두 가지에 쓴다.
#   승인 → 마이크 열림 구간을 단말을 건너 따라간다
#   진행자 → 참여자 방향의 지연을 잰다. 발화(참여자 → 진행자)와 합치면 왕복이 나와 벽시계 차를 추정한다 (tools/utt_trace/clock.py)
#
# link_down · link_up 은 extra.kind 로 종류를 가른다 (F-12-R11·R14). 시각은 줄의 wall_ms 다.
#   broker     내 단말과 브로커의 연결. 참여자에게는 "진행자 Pi 전체 다운"(브로커가 진행자 Pi 에 있다). 내 무선망이 끊겨도 같다
#   moderator  진행자 단말의 presence. 브로커는 살아 있고 "진행자 앱만 다운"
#   peer       그 밖의 단말 presence. 진행자는 이것으로 참여자 끊김 판정·재접속을 남긴다
#
# ❓ 합의 필요: mqtt_recv 시각은 on_message 가 아니라 루프에서 꺼낸 시각이다. 큐에서 기다린 시간만큼 늦다 (N-03-R4).
# ❓ 합의 필요: A 가 보내지 않은 Spoken(발언권 없음, 회수 뒤 늦은 문장 D-32)은 줄이 없다. asr_done 뒤가 빈다.

from contract.eventlog import Stage, utt_key
from control.presence import ONLINE
from control.receive_filter import Judgement, Reason, Verdict, utterance_key

NOT_JSON = Judgement(Verdict.DROP, Reason.SCHEMA, "JSON 아님")  # json.loads 에서 걸린 것도 schema 로 센다
TOO_LONG = "too_long"  # mqtt_unsent 이유. text 가 받는 쪽 한도(receive_filter.MAX_TEXT)를 넘음

BROKER = "broker"
MODERATOR = "moderator"
PEER = "peer"


def utt_of(msg):
    """utterance dict 의 utt. 수신 거르기 #1 을 통과한 dict 에만 부른다."""
    return utt_key(*utterance_key(msg))


def published(log, msg, rc, local_id=None):
    """mqtt_pub. rc 는 paho publish 결과다. 0 보냄, 4 연결 없음(다시 접속하면 paho 가 보낸다)."""
    log.event(Stage.MQTT_PUB, utt_of(msg), local_id=local_id, msg_id=msg["msg_id"], rc=int(rc))


def received(log, data, got):
    """받은 것 하나에 줄 하나. got 은 receive_filter.judge 결과, JSON 이 아니었으면 NOT_JSON."""
    if got.reason == Reason.SCHEMA:
        # 모양이 틀린 것은 utt 를 만들 네 값을 믿을 수 없다
        log.event(Stage.MQTT_DROP, reason=got.reason.value, detail=got.detail)
    elif got.verdict == Verdict.PLAY:
        log.event(Stage.MQTT_RECV, utt_of(data), msg_id=data["msg_id"], translate=got.translate)
    else:
        log.event(Stage.MQTT_DROP, utt_of(data), msg_id=data["msg_id"], reason=got.reason.value)


def unsent(log, msg, reason, local_id=None):
    """mqtt_unsent. 만든 utterance 를 보내지 않았다. chars 는 text 글자 수다."""
    log.event(Stage.MQTT_UNSENT, utt_of(msg), local_id=local_id, msg_id=msg["msg_id"], reason=reason,
              chars=len(msg["text"]))


def _floor_fields(msg):
    change = msg["change"]
    return {"epoch": msg["epoch"], "seq": msg["seq"], "kind": change.get("kind"), "target": change.get("device"),
            "reason": change.get("reason")}


def floor_published(log, msg):
    """floor_pub. 진행자 단말이 floor_state 를 보냈다. msg 는 state_message 결과다."""
    log.event(Stage.FLOOR_PUB, session=msg["session_id"], turn=msg["turn"], **_floor_fields(msg))


def floor_received(log, msg):
    """floor_recv. 참여자 단말이 floor_state 를 받아들였다. 낡아서 버린 것은 줄이 없다 (LocalFloor.apply)."""
    log.event(Stage.FLOOR_RECV, session=msg["session_id"], turn=msg["turn"], sender=msg["sender"], **_floor_fields(msg))


def broker(log, up, reason):
    """내 단말과 브로커의 연결이 끊기거나 붙었다. reason 은 paho reason code 글자다."""
    log.event(Stage.LINK_UP if up else Stage.LINK_DOWN, kind=BROKER, reason=reason)


def presence(log, peer, status, moderator):
    """다른 단말의 presence 가 바뀌었다. moderator 는 내가 아는 진행자 단말 번호(floor_state 의 sender)다."""
    log.event(Stage.LINK_UP if status == ONLINE else Stage.LINK_DOWN, kind=MODERATOR if peer == moderator else PEER,
              peer=peer)
