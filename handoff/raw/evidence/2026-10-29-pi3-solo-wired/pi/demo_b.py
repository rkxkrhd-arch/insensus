# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# demo_b.py: E111 Pi 데모용 임시 B. 저장소 밖(조율 세션 scratch). 진짜 B(device/, 정범)가 붙기 전에 한 줄을 끝까지 보려고 쓴다.
#
# 가짜 B(control/fake_b.py)를 이어받아 두 사건만 바꾼다. 나머지(버튼·명령 표준 입력, 발화 직접 치기)는 가짜 B 그대로다.
#   MicOpen  말하는 단말(--speak-wav)이면 WAV 를 20ms 블록으로 STT(SenseVoice)에 넣는다.
#            문장이 확정될 때마다 Spoken 을 A 에 넘긴다. 다 넣고 무음 0.8초를 더 넣은 뒤 asr.stop(), SilenceReached 로 반납한다.
#   Play     MT(Gemma) → 구로 끊어 TTS(Supertonic) → out/<보낸단말>-<발언>-<발화>-<언어>.wav.
#            --play 면 같은 조각을 pw-cat 으로 PipeWire 기본 출력(블루투스 이어폰 등)에도 흘린다.
#            진짜 B 의 audio_out.DeviceSink 는 PortAudio→ALSA 라 이 Pi 에서 블루투스로 못 간다(pipewire-alsa 없음).
# --speak-wav 가 폴더면 *.wav 를 이름순으로 한 발언에 하나씩 돌려 쓴다. 옆(또는 위) sentences.tsv 가 있으면 정답을 찍는다.
# 부르는 순서는 ai/tools/check_e2e.py(AI 팀 참고 구현)와 같다. 느린 일은 작업 스레드 하나에서 하고 handle 은 바로 돌아온다.
import os
import queue
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from contract.events import MicOpen, Play, SilenceReached, Spoken, StopPlay
from control.fake_b import FakeB, play_line
from interp import Glossary, create_synthesizer, create_transcriber, create_translator, load_config
from interp.common.audio import SAMPLE_RATE, iter_blocks, read_pcm16, write_wav
from interp.tts import split_clauses


def err(line):
    print(line, file=sys.stderr, flush=True)


def wav_list(speak_wav):
    """파일 하나면 그것만, 폴더면 *.wav 이름순. 정답은 sentences.tsv 의 id → text."""
    if not speak_wav:
        return [], {}
    path = Path(speak_wav)
    wavs = sorted(path.glob("*.wav")) if path.is_dir() else [path]
    answers = {}
    for tsv in (wavs[0].parent / "sentences.tsv", wavs[0].parent.parent / "sentences.tsv") if wavs else ():
        if tsv.exists():
            rows = [line.split("\t") for line in tsv.read_text(encoding="utf-8").splitlines()]
            col = rows[0].index("text")
            answers = {r[0]: r[col] for r in rows[1:] if len(r) > col}
            break
    return wavs, answers


class Player:
    """한 발화를 pw-cat 에 흘린다. 쓰기는 큐에 넣고 바로 돌아온다 — 파이프가 재생 속도로 막혀도 합성은 안 멈춘다.

    pw-cat 은 첫 조각이 온 뒤에 띄우고, 무음 LEAD_S 를 먼저 넣는다. 데이터 없이 미리 띄웠더니 첫 42ms 가
    이어폰 쪽에서 0 으로 사라졌다(2026-10-29 Pi 3 실측, "Please" 의 P). 시작에서 먹히는 몫은 무음이 대신 낸다.
    """

    LEAD_S = 0.2

    def __init__(self, samplerate, target=None):
        self.cmd = ["pw-cat", "--playback", "--raw", "--rate", str(samplerate), "--channels", "1", "--format", "s16",
                    *(["--target", target] if target else []), "-"]
        self.lead = b"\0\0" * int(samplerate * self.LEAD_S)
        self.proc = None
        self.stopped = False
        self.chunks = queue.Queue()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def write(self, pcm):
        self.chunks.put(pcm)

    def finish(self):
        self.chunks.put(None)

    def stop(self):
        self.stopped = True
        if self.proc is not None:
            self.proc.kill()
        self.chunks.put(None)

    def join(self):
        self.thread.join()

    def _run(self):
        pcm = self.chunks.get()
        if pcm is None or self.stopped:
            return
        self.proc = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if self.stopped:  # stop() 이 proc 을 만들기 직전에 불렸다
            self.proc.kill()
        try:
            self.proc.stdin.write(self.lead)
            while pcm is not None:
                self.proc.stdin.write(pcm)
                pcm = self.chunks.get()
            self.proc.stdin.close()
        except (BrokenPipeError, ValueError):  # stop() 이 먼저 죽였다
            pass
        self.proc.wait()


class Cut(Exception):
    """끼어들기로 끊긴 발화. 실패가 아니라 버림이다."""


def make_demo_b(speak_wav, out_dir, play=False, target=None):
    """node.py 가 FakeB(lang, stdin, command, buttons) 로 만들 수 있게 값을 묶은 클래스를 돌려준다."""
    wavs, answers = wav_list(speak_wav)

    class DemoB(FakeB):
        TAIL_S = 0.8  # 말하는 쪽 WAV 뒤에 더 넣는 무음

        def __init__(self, lang, stdin=None, command=None, buttons=None):
            super().__init__(lang, stdin, command, buttons)
            self.speak_wav = speak_wav
            self.wavs, self.answers, self.next_wav = wavs, answers, 0
            self.player = None
            self.stop_gen = {}  # 보낸 단말 → StopPlay 받은 횟수. 일감에 받을 때 값을 붙여 두고, 달라지면 버린다
            self.out = Path(out_dir)
            self.out.mkdir(parents=True, exist_ok=True)
            self.jobs = queue.Queue()
            self.asr = self.mt = self.tts = None
            threading.Thread(target=self._work, daemon=True).start()

        def handle(self, event):
            if isinstance(event, MicOpen) and self.speak_wav:
                self.jobs.put((event, 0))  # 가짜 B 의 무음 타이머는 쓰지 않는다. WAV 가 끝나면 이쪽이 반납한다
                return
            if isinstance(event, Play):
                print(play_line(event, self.lang), flush=True)  # 원문 한 줄은 가짜 B 처럼 찍는다
                self.jobs.put((event, self.stop_gen.get(event.sender, 0)))
                return
            if isinstance(event, StopPlay):
                # 계약: 끊긴 사람의 지금 발화와 대기 발화를 다 버린다 (contract/events.py StopPlay).
                # 큐에 있는 것도, 이미 꺼내 앞 재생을 기다리는 것도 이 값이 달라져서 버려진다
                self.stop_gen[event.sender] = self.stop_gen.get(event.sender, 0) + 1
                if self.mt is not None:
                    self.mt.cancel()
                    self.tts.cancel()
                if self.player is not None:
                    self.player.stop()
            super().handle(event)

        def _work(self):
            t0 = time.perf_counter()
            config = load_config(os.environ.get("DEMO_PROFILE", "pi"))  # 노트북 점검은 DEMO_PROFILE=mock
            if self.speak_wav:
                self.asr = create_transcriber(config)
                self.asr.load()
            else:
                self.mt, self.tts = create_translator(config), create_synthesizer(config)
                self.mt.load()
                self.tts.load()
                self.glossary = Glossary.load(config.path("mt.glossary"))
            err(f"[데모 B] 모델 준비 {time.perf_counter() - t0:.1f}s ({'STT' if self.speak_wav else 'MT·TTS'})")
            while True:
                event, gen = self.jobs.get()
                try:
                    if isinstance(event, MicOpen):
                        self._speak(event)
                    elif isinstance(event, Play) and self.tts is not None:
                        self._listen(event, gen)
                except Cut:
                    err(f"[데모 B] 끼어들기로 버림: {event.sender} 발언 {event.turn}-{event.index}")
                except Exception as e:  # 데모라 한 발화가 실패해도 다음을 받는다
                    err(f"[데모 B] 실패 {type(e).__name__}: {e}")

        def _speak(self, event):
            t0 = time.perf_counter()
            wav = self.wavs[self.next_wav % len(self.wavs)]
            self.next_wav += 1
            answer = self.answers.get(wav.stem)
            err(f"[데모 B] 입력 {wav.name}" + (f" · 정답: {answer}" if answer else ""))
            pcm = read_pcm16(wav)

            def on_utterance(u):
                err(f"[데모 B STT {time.perf_counter() - t0:5.2f}s] {u.text}")
                self._to_control(Spoken(event.turn, self.lang, u.text, uuid.uuid4().hex))

            self.asr.start(self.lang, on_utterance)
            # 끝에 무음 TAIL_S 를 더 넣고 stop 한다. WAV 끝에서 바로 stop 했더니 마지막 어절이 잘렸다
            # (2026-10-29 Pi 3 실측, "없습니다" → "없."). 마이크도 말이 끝난 뒤 무음이 이어진다
            for block in iter_blocks(pcm + b"\0\0" * int(SAMPLE_RATE * self.TAIL_S)):
                self.asr.feed(block)
                time.sleep(0.02)  # 마이크처럼 실제 시간으로 넣는다
            self.asr.stop()
            err(f"[데모 B] WAV 끝 {time.perf_counter() - t0:.2f}s → 무음 신호로 반납")
            self._to_control(SilenceReached(event.turn))

        def _listen(self, event, gen=None):
            if gen is None:  # 큐를 거치지 않고 바로 부를 때 (시험 하네스)
                gen = self.stop_gen.get(event.sender, 0)

            def check_cut():
                if self.stop_gen.get(event.sender, 0) != gen:
                    raise Cut

            check_cut()
            t0 = time.perf_counter()
            src, dst, text = event.lang, self.lang, event.text
            audio, first = b"", None
            if play:
                if self.player is not None:
                    self.player.join()  # 앞 발화가 다 나간 뒤에 연다 (겹쳐 나오지 않게)
                check_cut()  # 기다리는 사이 끊겼을 수 있다
                self.player = Player(self.tts.samplerate, target)

            def emit(pcm):  # 파일용으로 모으고, --play 면 이어폰에도 흘린다
                nonlocal audio, first
                check_cut()
                first = first or time.perf_counter() - t0
                audio += pcm
                if play:
                    self.player.write(pcm)
            try:  # 중간에 터져도 player 는 닫는다. 안 닫으면 다음 발화가 join() 에서 영영 기다린다
                if event.translate:
                    buf = out = ""
                    for piece in self.mt.translate(text, src, dst, self.glossary):
                        check_cut()
                        out += piece
                        buf += piece
                        clauses = split_clauses(buf)
                        while len(clauses) > 1:  # 마지막 구는 아직 자라는 중일 수 있어 남긴다
                            clause = clauses.pop(0)
                            # split_clauses 는 공백을 한 칸으로 줄인다. 같게 줄여야 구를 찾는다 (줄바꿈·겹공백·NBSP)
                            norm = " ".join(buf.split()) + (" " if buf[-1:].isspace() else "")
                            buf = norm[norm.index(clause) + len(clause):]
                            for pcm in self.tts.synthesize(clause, dst):
                                emit(pcm)
                    err(f"[데모 B MT {time.perf_counter() - t0:5.2f}s] {out.strip()}")
                    text = buf
                for pcm in self.tts.synthesize(text, dst) if text.strip() else []:
                    emit(pcm)
            finally:
                if play:
                    self.player.finish()
            path = self.out / f"{event.sender}-{event.turn}-{event.index}-{dst}.wav"
            write_wav(path, audio, self.tts.samplerate)
            err(f"[데모 B TTS {time.perf_counter() - t0:5.2f}s] 첫 소리 준비 {first or 0:.2f}s · "
                f"길이 {len(audio) / 2 / self.tts.samplerate:.2f}s → {path}" + (" · 이어폰으로 재생 중" if play else ""))

    return DemoB
