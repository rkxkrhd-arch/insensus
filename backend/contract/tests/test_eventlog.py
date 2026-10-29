# test_eventlog.py: 계측 로그 한 줄의 모양 (S15P31E111-55)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/contract/tests -q

import io
import json
import threading

import pytest

from contract.eventlog import EventLog, Stage, utt_key

# SRS N-02 stage 표 + A 가 더한 넷 (mqtt_drop -55, mqtt_unsent · link_down · link_up -139)
SRS_STAGES = {
    "speech_start", "speech_end", "seg_final", "asr_done", "asr_dropped",
    "mqtt_pub", "mqtt_recv", "mqtt_drop", "mqtt_unsent", "link_down", "link_up",
    "play_cmd", "mt_start", "mt_first_token", "mt_first_fragment", "mt_done", "mt_failed",
    "tts_first_in", "tts_first_audio", "play_done", "dropped",
}


def lines(out):
    return [json.loads(s) for s in out.getvalue().splitlines()]


def test_stage_이름은_SRS_표와_같다():
    assert {s.value for s in Stage} == SRS_STAGES


def test_줄에_SRS_필드가_순서대로_있다():
    out = io.StringIO()
    EventLog("ssafy-03", out).event(Stage.MT_FIRST_TOKEN, "s-1/7/ssafy-02/2", n_in=92, prompt="mt-v3")

    [line] = lines(out)
    assert list(line) == ["v", "device", "stage", "mono_ns", "wall_ms", "utt", "local_id", "extra"]
    assert line["v"] == 1
    assert line["device"] == "ssafy-03"
    assert line["stage"] == "mt_first_token"
    assert isinstance(line["mono_ns"], int) and isinstance(line["wall_ms"], int)
    assert line["utt"] == "s-1/7/ssafy-02/2"
    assert line["local_id"] is None
    assert line["extra"] == {"n_in": 92, "prompt": "mt-v3"}


def test_사건_하나에_줄_하나():
    out = io.StringIO()
    log = EventLog("ssafy-02", out)
    log.event(Stage.ASR_DONE, local_id="a1")
    log.event("mqtt_pub", "s-1/1/ssafy-02/1", local_id="a1")  # 글자로 줘도 된다

    text = out.getvalue()
    assert text.count("\n") == 2 and text.endswith("\n")
    assert [line["stage"] for line in lines(out)] == ["asr_done", "mqtt_pub"]


def test_한글을_이스케이프하지_않는다():
    out = io.StringIO()
    EventLog("ssafy-02", out).event(Stage.MQTT_DROP, reason="schema", detail="JSON 아님")
    assert "JSON 아님" in out.getvalue()


def test_줄마다_flush_한다():
    class Out(io.StringIO):
        flushes = 0

        def flush(self):
            self.flushes += 1

    out = Out()
    log = EventLog("ssafy-02", out)
    log.event(Stage.PLAY_CMD)
    log.event(Stage.PLAY_DONE)
    assert out.flushes == 2


def test_out_이_없으면_쓰지_않는다():
    EventLog("ssafy-02").event(Stage.MQTT_PUB, "s-1/1/ssafy-02/1")


@pytest.mark.parametrize("out", [None, io.StringIO()])
def test_표에_없는_stage_는_거부한다(out):
    with pytest.raises(ValueError):
        EventLog("ssafy-02", out).event("mqtt_publish")


def test_여러_스레드의_줄이_섞이지_않는다():
    out = io.StringIO()
    log = EventLog("ssafy-02", out)

    def work(n):
        for i in range(200):
            log.event(Stage.ASR_DONE, local_id=f"{n}-{i}")

    threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    got = lines(out)  # 줄이 섞였으면 json.loads 에서 터진다
    assert len({line["local_id"] for line in got}) == 8 * 200
    mono = [line["mono_ns"] for line in got]
    assert mono == sorted(mono)


def test_utt_키_모양():
    assert utt_key("s-7f3a9c21-1", 7, "ssafy-02", 2) == "s-7f3a9c21-1/7/ssafy-02/2"
