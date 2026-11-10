# speaker.py: 말하는 단말. WAV 를 마이크처럼 20ms 블록으로 실시간 STT 에 넣고, 문장이 확정되면 utterance 로 보낸다 (S15P31E111-141)
#
# 돌려 보기 (backend/ 에서)
#   INTERP_PROFILE=pi python -m tools.e2e_demo.speaker --name ssafy-01 --wav ~/e111-e2e/wavs --rounds 3
#
# 한 WAV = 한 발언(turn). 발언 번호는 1부터 늘고, 발화 번호(index)는 그 WAV 에서 STT 가 확정한 순서다.
# 시작하면 듣는 단말이 pong 을 줄 때까지 ping 을 보낸다(모델을 올리는 중일 수 있다). 답하면 PINGS 번 더 재고 WAV 를 넣는다.
# 발언 사이에도 TURN_PINGS 번 잰다. 시계 차가 실행 중에 움직이는지 본다.
# WAV 하나를 넣고 나면 그 발언의 발화가 모두 ack(done)을 받을 때까지 기다린다. 앞 발화 재생을 기다린 시간이 섞이지 않게.
#
# 시각 (계측 로그 줄. 모든 줄 extra 에 session)
#   speech_start  WAV 의 첫 말소리가 든 블록을 넣은 순간
#   speech_end    마지막 말소리가 든 블록을 넣은 순간 = 말 끝 (주 지표의 시작점)
#
# 말소리 자리는 STT 와 같은 Silero VAD(설정 asr.sensevoice.vad_*)로 WAV 를 미리 한 번 돌려 정한다 (extra.end_by = "vad").
# 에너지 기준(audio_span, 가장 큰 창보다 30dB 안쪽)만 쓰면 바닥 잡음이 큰 녹음에서 말 끝이 파일 끝으로 밀렸다
# (fleurs-ko04: 끝 1초가 최대보다 24~26dB 낮을 뿐이라 7.02초 중 6.97초가 말소리로 잡힘, 10/29).
# VAD 를 못 쓰면(mock 프로필, 노트북) 에너지 기준을 쓴다 (end_by = "energy"). 둘 다 extra 에 남긴다.
#   asr_done      STT 가 문장을 확정해 on_utterance 가 불린 순간
#   mqtt_pub      publish 를 부른 직후 (control/node.py send_utterance → mqtt_log.published)
#   e2e_ping · e2e_ack  보낸 순간, 듣는 쪽 ack 를 받은 순간
#
# ⚠️ WAV 끝에 무음 TAIL_S 를 실시간으로 더 넣고 stop 한다. 바로 stop 하면 마지막 어절이 잘렸다("없습니다" → "없.", 10/29).
#    실제 단말도 말이 끝난 뒤 마이크가 열려 있어 VAD(0.5초 무음)가 문장을 닫는다. 그 기다림은 stt 구간에 든다.

import argparse
import json
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

from contract.eventlog import Stage
from control.node import send_utterance
from control.pub import make_utterance
from tools.e2e_demo import audio_span
from tools.e2e_demo.common import ACK_ALL, PING_FMT, connect, err, ntp_synced, open_log, settings, use_interp

SAMPLE_RATE = 16_000  # STT 입력 (모델 래퍼 계약 v2 2절)
BLOCK_MS = 20
BLOCK_BYTES = SAMPLE_RATE * 2 * BLOCK_MS // 1000
TAIL_S = 1.0
PINGS = 10
TURN_PINGS = 3
READY_TIMEOUT_S = 300  # 듣는 단말이 Gemma 를 올리는 데 10~20초 걸린다 (10/29)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="말하는 단말: WAV → STT → utterance")
    p.add_argument("--name", required=True, help="내 단말 번호 = sender. Client ID 는 <단말>-e2e (common.client_id)")
    p.add_argument("--host", default="localhost")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--lang", default="ko")
    p.add_argument("--wav", nargs="+", required=True, help="WAV 파일이나 폴더(*.wav 이름순)")
    p.add_argument("--rounds", type=int, default=3, help="WAV 목록을 몇 번 돌릴까")
    p.add_argument("--gap", type=float, default=1.0, help="소리가 끝난 뒤 다음 WAV 까지 쉬는 초")
    p.add_argument("--wait", type=float, default=60.0, help="발언 하나의 ack(done)을 기다리는 최대 초")
    p.add_argument("--profile", help="interp 프로필 (pi, mock …). 없으면 INTERP_PROFILE")
    p.add_argument("--out", default="e2e-out", help="계측 로그 <out>/<단말>.jsonl")
    return p.parse_args(argv)


def wav_list(paths):
    """[(wav 경로, 정답 또는 None)]. 폴더는 *.wav 이름순. 정답은 옆이나 위 폴더 sentences.tsv 의 id → text."""
    wavs = []
    for path in map(Path, paths):
        wavs += sorted(path.glob("*.wav")) if path.is_dir() else [path]
    return [(wav, read_answers(wav).get(wav.stem)) for wav in wavs]


def read_answers(wav):
    for tsv in (wav.parent / "sentences.tsv", wav.parent.parent / "sentences.tsv"):
        if tsv.exists():
            rows = [line.split("\t") for line in tsv.read_text(encoding="utf-8").splitlines() if line]
            col = rows[0].index("text")
            return {r[0]: r[col] for r in rows[1:] if len(r) > col}
    return {}


class Acks:
    """듣는 쪽 ack 를 로그에 남기고 기다리는 쪽을 깨운다. on_message 는 paho 스레드에서 불린다."""

    def __init__(self, log, session):
        self.log = log
        self.session = session
        self.cond = threading.Condition()
        self.got = set()  # (kind, seq 나 msg_id)

    def on_message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload)
        except ValueError:
            return
        if not isinstance(data, dict):
            return
        kind = data.get("kind")
        key = data.get("seq") if kind == "pong" else data.get("msg_id")
        self.log.event("e2e_ack", data.get("utt"), session=self.session, kind=kind, key=key,
                       peer=msg.topic.rsplit("/", 1)[-1], peer_wall_ms=data.get("wall_ms"), error=data.get("error"))
        with self.cond:
            self.got.add((kind, key))
            self.cond.notify_all()

    def wait(self, wanted, timeout):
        """wanted 가 다 올 때까지 기다린다. 못 받은 것을 돌려준다."""
        deadline = time.monotonic() + timeout
        with self.cond:
            while not wanted <= self.got:
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                self.cond.wait(left)
            return wanted - self.got


class Pinger:
    """ping 을 보내고 pong 을 2초까지 기다린다. QoS 0 (common.py 머리)."""

    def __init__(self, client, acks, log, name, session):
        self.client, self.acks, self.log, self.name, self.session = client, acks, log, name, session
        self.seq = 0

    def once(self):
        self.seq += 1
        self.client.publish(PING_FMT.format(self.name), json.dumps({"seq": self.seq}), qos=0)
        self.log.event("e2e_ping", session=self.session, seq=self.seq)
        return not self.acks.wait({("pong", self.seq)}, 2.0)

    def measure(self, n):
        for _ in range(n):
            time.sleep(0.2)
            self.once()

    def wait_ready(self):
        """듣는 단말이 답할 때까지 2초마다 ping 을 보낸다."""
        start = time.monotonic()
        while not self.once():
            if time.monotonic() - start > READY_TIMEOUT_S:
                raise SystemExit(f"듣는 단말이 {READY_TIMEOUT_S}초 동안 답하지 않음")
            err("듣는 단말 기다리는 중 …")


def vad_span(config):
    """pcm → (첫 말소리 시작 초, 마지막 말소리 끝 초) 를 STT 와 같은 Silero VAD 로 구하는 함수. 못 쓰면 None."""
    path = config.path("asr.sensevoice.vad_model")
    if config.get("asr.engine") != "sensevoice" or path is None or not path.is_file():
        return None
    import numpy as np
    import sherpa_onnx

    c = config.section("asr.sensevoice")
    vad = sherpa_onnx.VadModelConfig()
    vad.silero_vad.model = str(path)
    vad.silero_vad.threshold = float(c.get("vad_threshold", 0.35))
    vad.silero_vad.min_silence_duration = float(c.get("vad_min_silence_s", 0.5))
    vad.silero_vad.min_speech_duration = float(c.get("vad_min_speech_s", 0.25))
    vad.sample_rate = SAMPLE_RATE

    def span(pcm):
        det = sherpa_onnx.VoiceActivityDetector(vad, buffer_size_in_seconds=60)
        x = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        w = vad.silero_vad.window_size
        for i in range(0, len(x) - w + 1, w):
            det.accept_waveform(x[i:i + w])
        det.flush()
        segs = []
        while not det.empty():
            segs.append((det.front.start, det.front.start + len(det.front.samples)))
            det.pop()
        return (segs[0][0] / SAMPLE_RATE, segs[-1][1] / SAMPLE_RATE) if segs else None

    return span


def speak(asr, wav, answer, ctx):
    """WAV 하나 = 발언 하나. 보낸 msg_id 목록을 돌려준다."""
    pcm = ctx.read_pcm16(wav)
    energy = audio_span.voice_blocks(pcm, SAMPLE_RATE, BLOCK_MS)
    vad = ctx.vad(pcm) if ctx.vad else None
    if vad:
        first, last = int(vad[0] * 1000) // BLOCK_MS, int(vad[1] * 1000 - 1) // BLOCK_MS
    elif energy:
        first, last = energy
    else:
        err(f"말소리 없음, 건너뜀: {wav}")
        return []
    turn = ctx.turn
    info = {"session": ctx.session, "turn": turn, "round": ctx.round, "wav": wav.name, "ref": answer,
            "wav_s": round(len(pcm) / 2 / SAMPLE_RATE, 3), "end_by": "vad" if vad else "energy",
            "voice_end_s": round((last + 1) * BLOCK_MS / 1000, 3),
            "vad_end_s": round(vad[1], 3) if vad else None,
            "energy_end_s": round((energy[1] + 1) * BLOCK_MS / 1000, 3) if energy else None}
    sent, stopping, index = [], threading.Event(), 0

    def on_utterance(u):  # STT 작업 스레드 (목 엔진은 feed·stop 을 부른 스레드)
        nonlocal index
        local_id = uuid.uuid4().hex
        ctx.log.event(Stage.ASR_DONE, local_id=local_id, session=ctx.session, turn=turn, text=u.text,
                      after_stop=stopping.is_set())
        index += 1
        msg = make_utterance(ctx.name, ctx.session, turn, index, u.lang, u.text)
        send_utterance(ctx.node, ctx.client, msg, local_id)
        sent.append(msg["msg_id"])

    err(f"발언 {turn}: {wav.name}" + (f" · 정답: {answer}" if answer else ""))
    pcm += b"\0" * int(TAIL_S * SAMPLE_RATE) * 2
    asr.start(ctx.lang, on_utterance)
    t0 = time.monotonic()
    for i in range(-(-len(pcm) // BLOCK_BYTES)):  # 끝 블록이 20ms 보다 짧아도 넣는다
        delay = t0 + i * BLOCK_MS / 1000 - time.monotonic()
        if delay > 0:
            time.sleep(delay)  # 마이크처럼 실제 시간으로 넣는다. 늦어진 만큼은 다음 블록에서 따라잡는다
        asr.feed(pcm[i * BLOCK_BYTES:(i + 1) * BLOCK_BYTES])
        if i == first:
            ctx.log.event(Stage.SPEECH_START, **info)
        if i == last:
            ctx.log.event(Stage.SPEECH_END, **info)
    stopping.set()
    asr.stop()  # 남은 구간을 확정해 on_utterance 를 한 번 더 부를 수 있다. 끝나면 돌아온다
    return sent


def main(argv=None):
    args = parse_args(argv)
    use_interp()
    from interp import create_transcriber, load_config
    from interp.common.audio import read_pcm16

    wavs = wav_list(args.wav)
    if not wavs:
        raise SystemExit(f"WAV 없음: {args.wav}")
    session = f"e2e-{time.strftime('%Y%m%d-%H%M%S')}"
    log = open_log(args.out, args.name)

    t0 = time.monotonic()
    config = load_config(*([args.profile] if args.profile else []))
    asr = create_transcriber(config)
    asr.load()
    vad = vad_span(config)
    load_s = round(time.monotonic() - t0, 2)
    err(f"STT 준비 {load_s}s ({asr.name}) · 말 끝 {'VAD' if vad else '에너지'} · 세션 {session} · "
        f"WAV {len(wavs)}개 × {args.rounds}회")

    acks = Acks(log, session)
    client = connect(args.name, args.host, args.port, [ACK_ALL], acks.on_message)
    log.event("e2e_start", session=session, role="speaker", engine=asr.name, load_s=load_s, host=args.host,
              wavs=[w.name for w, _ in wavs], rounds=args.rounds, ntp_synced=ntp_synced(),
              settings=settings(config, "asr", profile=args.profile))
    ctx = SimpleNamespace(name=args.name, lang=args.lang, session=session, log=log, client=client, vad=vad,
                          node=SimpleNamespace(name=args.name, log=log), read_pcm16=read_pcm16, turn=0, round=0)
    try:
        pinger = Pinger(client, acks, log, args.name, session)
        pinger.wait_ready()
        pinger.measure(PINGS)
        for rnd in range(1, args.rounds + 1):
            ctx.round = rnd
            for wav, answer in wavs:
                ctx.turn += 1
                sent = speak(asr, wav, answer, ctx)
                missing = acks.wait({("done", m) for m in sent}, args.wait)
                if not sent:
                    err(f"발언 {ctx.turn}: STT 결과 없음")
                elif missing:
                    err(f"발언 {ctx.turn}: done 못 받음 {len(missing)}개 ({args.wait:.0f}초)")
                pinger.measure(TURN_PINGS)
                time.sleep(args.gap)
    except KeyboardInterrupt:
        err("끝 (Ctrl+C)")
    finally:
        client.loop_stop()
        client.disconnect()
    err(f"끝: 발언 {ctx.turn}개 · 로그 {Path(args.out) / (args.name + '.jsonl')}")


if __name__ == "__main__":
    main()
