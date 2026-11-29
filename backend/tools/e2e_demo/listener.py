# listener.py: 듣는 단말. utterance 를 받아 MT → 구 → TTS → USB 사운드카드(pw-cat)로 내고 WAV 로도 남긴다 (S15P31E111-141)
#
# 돌려 보기 (backend/ 에서)
#   INTERP_PROFILE=pi python -m tools.e2e_demo.listener --name ssafy-03 --host 192.168.30.58
#
# 발언권 판정·수신 거르기(A)는 하지 않는다. 모양 검사(check_utterance)만 하고 받은 것은 다 낸다.
# 받은 순서대로 작업 스레드(메인) 하나에서 처리한다. 말하는 쪽이 done 을 받고 다음을 보내므로 보통 쌓이지 않는다.
# MQTT 는 모델을 다 올린 뒤에 붙는다. 그래서 pong 이 오면 바로 받을 수 있다는 뜻이다.
#
# 시각 (계측 로그 줄)
#   mqtt_recv        on_message (paho 스레드). 바로 ack(recv)를 보낸다
#   mt_start         작업 스레드가 꺼낸 순간. mqtt_recv 와의 차이가 앞 발화를 기다린 시간이다
#   mt_first_token   MT 첫 조각
#   tts_first_in     첫 구를 TTS 에 넘긴 순간
#   tts_first_audio  TTS 첫 PCM 조각을 재생 쪽에 넘긴 순간 = "TTS 첫 소리" (주 지표의 끝점)
#   mt_done          번역 끝 (extra.text = 번역문)
#   play_done        pw-cat 이 끝난 순간 = 소리를 다 냄. extra 에 소리 길이·말소리 길이·out_start_ms·out_extra_ms
#
# 재생은 pw-cat(PipeWire 기본 출력 = ssafy-03 의 USB 사운드카드)이다. device/audio_out.py(PortAudio→ALSA)는 쓰지 않는다.
#   ssafy-03 에는 pipewire-alsa 가 없어 ALSA 기본 장치가 PipeWire 로 가지 않는다 (10/29 ssafy-03 에서 확인)
# ⚠️ pw-cat 은 첫 조각이 온 뒤 띄우고 무음 LEAD_S 를 먼저 넣는다. 데이터 없이 미리 띄웠더니 첫 42ms 가 사라졌다 (10/29).
#    그래서 귀에 닿는 첫 소리는 tts_first_audio 보다 (pw-cat 을 띄우기까지 = out_start_ms) + LEAD_S(= out_lead_s)
#    + (pw-cat 이 스트림을 여는 시간 + 장치 지연)만큼 늦다. 마지막 괄호는 따로 못 잰다.
#    out_extra_ms = pw-cat 을 띄워서 끝날 때까지 − (LEAD_S + 소리 길이). 마지막 괄호에 끝 비우기·중간 끊김까지 더한 값이라
#    마지막 괄호의 위 한계로 쓴다.

import argparse
import json
import queue
import subprocess
import threading
import time
import wave
from pathlib import Path

import paho.mqtt.client as mqtt

from contract.eventlog import Stage
from control import mqtt_log
from control.receive_filter import Judgement, Reason, Verdict, check_utterance
from control.sub import TOPIC as UTTERANCE_ALL
from tools.e2e_demo import audio_span
from tools.e2e_demo.common import ACK_FMT, PING_ALL, connect, err, ntp_synced, open_log, settings, use_interp


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="듣는 단말: utterance → MT → TTS → 사운드카드")
    p.add_argument("--name", required=True, help="내 단말 번호. Client ID 는 <단말>-e2e (common.client_id)")
    p.add_argument("--host", default="localhost")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--lang", default="en", help="이 단말 사용자의 언어. 받은 발화가 다른 언어면 번역한다")
    p.add_argument("--play", choices=["pw-cat", "off"], default="pw-cat", help="off 면 WAV 만 남긴다 (노트북)")
    p.add_argument("--target", help="pw-cat --target. 없으면 PipeWire 기본 출력")
    p.add_argument("--profile", help="interp 프로필 (pi, mock …). 없으면 INTERP_PROFILE")
    p.add_argument("--out", default="e2e-out", help="계측 로그 <out>/<단말>.jsonl, 소리 <out>/wav/")
    return p.parse_args(argv)


def default_sink():
    """PipeWire 기본 출력의 이름 (wpctl). 못 읽으면 None. 소리가 USB 사운드카드로 갔다는 근거로 로그에 남긴다."""
    try:
        out = subprocess.run(["wpctl", "inspect", "@DEFAULT_AUDIO_SINK@"], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    for line in out.stdout.splitlines():
        key, _, value = line.strip().lstrip("* ").partition(" = ")
        if key == "node.description":
            return value.strip('"')
    return None


class Player:
    """한 발화를 pw-cat 에 흘린다. write 는 큐에 넣고 바로 돌아온다. 파이프가 재생 속도로 막혀도 합성은 안 멈춘다.

    10/29 Pi 데모의 Player 에서 끼어들기(stop)를 뺐다.
    started_ns  pw-cat 을 띄우고 앞 무음을 파이프에 넣은 시각. 첫 조각을 다 쓴 시각은 쓰지 않는다:
                조각이 파이프(64KB)보다 크면 pw-cat 이 읽어 갈 때까지 막혀서 재생 중간 시각이 된다
    ended_ns    pw-cat 이 끝난 시각 (소리를 다 냄)
    """

    LEAD_S = 0.2

    def __init__(self, samplerate, target=None):
        self.cmd = ["pw-cat", "--playback", "--raw", "--rate", str(samplerate), "--channels", "1", "--format", "s16",
                    *(["--target", target] if target else []), "-"]
        self.lead = b"\0\0" * int(samplerate * self.LEAD_S)
        self.started_ns = self.ended_ns = None
        self.chunks = queue.Queue()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def write(self, pcm):
        self.chunks.put(pcm)

    def finish(self):
        """더 쓸 것이 없다. 남은 소리를 다 내고 pw-cat 이 끝날 때까지 기다린다."""
        self.chunks.put(None)
        self.thread.join()

    def _run(self):
        pcm = self.chunks.get()
        if pcm is None:
            return
        proc = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        try:
            proc.stdin.write(self.lead)
            self.started_ns = time.monotonic_ns()
            while pcm is not None:
                proc.stdin.write(pcm)
                pcm = self.chunks.get()
            proc.stdin.close()
        except BrokenPipeError:
            err("pw-cat 이 먼저 끝남")
        proc.wait()
        self.ended_ns = time.monotonic_ns()


class Listener:
    def __init__(self, args, log, mt, tts, glossary, split_clauses):
        self.args, self.log, self.mt, self.tts, self.glossary = args, log, mt, tts, glossary
        self.split = split_clauses  # interp.tts.split_clauses. interp 는 main 에서 경로를 넣은 뒤 import 한다
        self.jobs = queue.Queue()
        self.client = None
        self.wav_dir = Path(args.out) / "wav"
        self.wav_dir.mkdir(parents=True, exist_ok=True)

    def ack(self, qos=0, **fields):
        """QoS 0 이 기본이다 (common.py 머리). done 은 잃으면 말하는 쪽이 --wait 만큼 서 있으므로 QoS 1."""
        fields["wall_ms"] = time.time_ns() // 1_000_000
        self.client.publish(ACK_FMT.format(self.args.name), json.dumps(fields, ensure_ascii=False), qos=qos)

    def on_message(self, client, userdata, msg):  # paho 스레드
        if mqtt.topic_matches_sub(PING_ALL, msg.topic):
            try:
                seq = json.loads(msg.payload)["seq"]
            except (ValueError, KeyError, TypeError):
                return
            self.ack(kind="pong", seq=seq)
            return
        try:
            data = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            mqtt_log.received(self.log, None, mqtt_log.NOT_JSON)
            return
        problem = check_utterance(data)
        if problem:
            mqtt_log.received(self.log, data, Judgement(Verdict.DROP, Reason.SCHEMA, problem))
            err(f"버림: {problem}")
            return
        translate = data["lang"] != self.args.lang
        mqtt_log.received(self.log, data, Judgement(Verdict.PLAY, Reason.OK, "", translate))
        utt = mqtt_log.utt_of(data)
        self.ack(kind="recv", msg_id=data["msg_id"], utt=utt)
        self.jobs.put((utt, data, translate))

    def run(self):
        while True:
            utt, data, translate = self.jobs.get()
            error = None
            try:
                self.listen(utt, data, translate)
            except Exception as e:  # 시연이라 한 발화가 실패해도 다음을 받는다
                error = f"{type(e).__name__}: {e}"
                self.log.event(Stage.MT_FAILED, utt, error=error)
                err(f"실패 {utt}: {error}")
            self.ack(1, kind="done", msg_id=data["msg_id"], utt=utt, error=error)

    def listen(self, utt, data, translate):
        log, src, dst = self.log, data["lang"], self.args.lang
        log.event(Stage.MT_START, utt, translate=translate)
        err(f"[{data['sender']}] {data['text']}")
        audio, said = [], []
        player = Player(self.tts.samplerate, self.args.target) if self.args.play == "pw-cat" else None
        first_audio_ns = None

        def say(clause):
            nonlocal first_audio_ns
            if not said:
                log.event(Stage.TTS_FIRST_IN, utt, clause=clause)
            said.append(clause)
            for pcm in self.tts.synthesize(clause, dst):
                if first_audio_ns is None:
                    log.event(Stage.TTS_FIRST_AUDIO, utt)
                    first_audio_ns = time.monotonic_ns()
                audio.append(pcm)
                if player:
                    player.write(pcm)

        try:
            text = data["text"]
            if translate:
                text = self.translate(utt, text, src, dst, say)
            for clause in self.split(text):
                say(clause)
        finally:
            if player:
                player.finish()  # 터져도 닫는다. 안 닫으면 pw-cat 이 입력을 영영 기다린다
        pcm = b"".join(audio)
        path = self.wav_dir / f"{utt.replace('/', '_')}-{dst}.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.tts.samplerate)
            w.writeframes(pcm)
        span = audio_span.summary(pcm, self.tts.samplerate)
        out = {}
        if player and player.started_ns and player.ended_ns:
            out = {"out_start_ms": round((player.started_ns - first_audio_ns) / 1e6, 1),
                   "out_extra_ms": round((player.ended_ns - player.started_ns) / 1e6
                                         - (Player.LEAD_S + span["audio_s"]) * 1000, 1),
                   "out_lead_s": Player.LEAD_S}
        log.event(Stage.PLAY_DONE, utt, clauses=len(said), wav=path.name, **out, **span)
        err(f"  → 소리 {span['audio_s']:.2f}s (말소리 {span['voiced_s']:.2f}s) · 구 {len(said)}개 · {path.name}")

    def translate(self, utt, text, src, dst, say):
        """MT 조각을 모아 구가 둘 이상 되면 앞 구를 say 에 넘긴다. 아직 넘기지 않은 끝 부분을 돌려준다.

        부르는 순서는 ai/tools/check_e2e.py(AI 팀 참고 구현)와 같다.
        """
        buf = out = ""
        for n, piece in enumerate(self.mt.translate(text, src, dst, self.glossary)):
            if n == 0:
                self.log.event(Stage.MT_FIRST_TOKEN, utt)
            out += piece
            buf += piece
            clauses = self.split(buf)
            while len(clauses) > 1:  # 마지막 구는 아직 자라는 중일 수 있어 남긴다
                clause = clauses.pop(0)
                # split_clauses 는 공백을 한 칸으로 줄인다. 같게 줄여야 구를 찾는다 (줄바꿈·겹공백, 10/29)
                norm = " ".join(buf.split()) + (" " if buf[-1:].isspace() else "")
                buf = norm[norm.index(clause) + len(clause):]
                say(clause)
        self.log.event(Stage.MT_DONE, utt, text=out.strip())
        err(f"  → {out.strip()}")
        return buf


def main(argv=None):
    args = parse_args(argv)
    use_interp()
    from interp import Glossary, create_synthesizer, create_translator, load_config
    from interp.tts import split_clauses

    log = open_log(args.out, args.name)
    t0 = time.monotonic()
    config = load_config(*([args.profile] if args.profile else []))
    mt, tts = create_translator(config), create_synthesizer(config)
    mt.load()
    tts.load()
    glossary = Glossary.load(config.path("mt.glossary"))
    load_s = round(time.monotonic() - t0, 2)
    sink = default_sink() if args.play == "pw-cat" else None
    err(f"MT·TTS 준비 {load_s}s ({mt.name}·{tts.name}, {tts.samplerate}Hz) · 재생 {args.play} {sink or ''}")

    listener = Listener(args, log, mt, tts, glossary, split_clauses)
    listener.client = connect(args.name, args.host, args.port, [UTTERANCE_ALL, PING_ALL], listener.on_message)
    log.event("e2e_start", role="listener", engine=f"{mt.name}+{tts.name}", load_s=load_s, host=args.host,
              samplerate=tts.samplerate, play=args.play, sink=sink, ntp_synced=ntp_synced(),
              settings=settings(config, "mt", "tts", profile=args.profile))
    try:
        listener.run()
    except KeyboardInterrupt:
        err("끝 (Ctrl+C)")
    finally:
        listener.client.loop_stop()
        listener.client.disconnect()


if __name__ == "__main__":
    main()
