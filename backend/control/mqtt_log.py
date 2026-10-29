# mqtt_log.py: 백엔드 A 의 계측 로그 줄 mqtt_pub · mqtt_recv · mqtt_drop (S15P31E111-55)
#
# 받은 utterance 하나 = 줄 하나 (mqtt_recv 또는 mqtt_drop). 그래서 받은 수 = recv + drop 이다.
# F-04-AC2 세는 법: 유실 = 보낸 쪽 mqtt_pub 의 utt 가 받는 쪽 mqtt_recv 에 없음,
#   중복 처리 = mqtt_recv 에 같은 utt 가 둘, 순서 뒤바뀜 = mqtt_recv 에서 같은 발언의 발화 번호가 줄어듦.
# 버림 이유는 receive_filter.Reason 값을 그대로 쓴다 (schema · other_session · duplicate · self).
#
# ❓ 합의 필요: mqtt_recv 시각은 on_message 가 아니라 루프에서 꺼낸 시각이다. 큐에서 기다린 시간만큼 늦다 (N-03-R4).
# ❓ 합의 필요: A 가 보내지 않은 Spoken(발언권 없음, 회수 뒤 늦은 문장 D-32)은 줄이 없다. asr_done 뒤가 빈다.

from contract.eventlog import Stage, utt_key
from control.receive_filter import Judgement, Reason, Verdict, utterance_key

NOT_JSON = Judgement(Verdict.DROP, Reason.SCHEMA, "JSON 아님")  # json.loads 에서 걸린 것도 schema 로 센다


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
