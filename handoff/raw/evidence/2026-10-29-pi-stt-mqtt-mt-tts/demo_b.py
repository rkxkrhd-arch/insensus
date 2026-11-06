# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# demo_b.py: E111 Pi 데모용 임시 B. 저장소 밖(조율 세션 scratch). 진짜 B(device/, 정범)가 붙기 전에 한 줄을 끝까지 보려고 쓴다.
#
# 가짜 B(control/fake_b.py)를 이어받아 두 사건만 바꾼다. 나머지(버튼·명령 표준 입력, 발화 직접 치기)는 가짜 B 그대로다.
#   MicOpen  말하는 단말(--speak-wav)이면 WAV 를 20ms 블록으로 STT(SenseVoice)에 넣는다.
#            문장이 확정될 때마다 Spoken 을 A 에 넘긴다. 다 넣으면 asr.stop() 뒤 SilenceReached 로 반납한다.
#   Play     MT(Gemma) → 구로 끊어 TTS(Supertonic) → out/<보낸단말>-<발언>-<발화>-<언어>.wav. 재생 대신 파일이다(Pi 에 스피커 없음).
# 부르는 순서는 ai/tools/check_e2e.py(AI 팀 참고 구현)와 같다. 느린 일은 작업 스레드 하나에서 하고 handle 은 바로 돌아온다.
import os
import queue
import sys
import threading
import time
import uuid
from pathlib import Path

from contract.events import MicOpen, Play, SilenceReached, Spoken, StopPlay
from control.fake_b import FakeB, play_line
from interp import Glossary, create_synthesizer, create_transcriber, create_translator, load_config
from interp.common.audio import iter_blocks, read_pcm16, write_wav
from interp.tts import split_clauses


def err(line):
    print(line, file=sys.stderr, flush=True)


def make_demo_b(speak_wav, out_dir):
    """node.py 가 FakeB(lang, stdin, command, buttons) 로 만들 수 있게 값을 묶은 클래스를 돌려준다."""

    class DemoB(FakeB):
        def __init__(self, lang, stdin=None, command=None, buttons=None):
            super().__init__(lang, stdin, command, buttons)
            self.speak_wav = speak_wav
            self.out = Path(out_dir)
            self.out.mkdir(parents=True, exist_ok=True)
            self.jobs = queue.Queue()
            self.asr = self.mt = self.tts = None
            threading.Thread(target=self._work, daemon=True).start()

        def handle(self, event):
            if isinstance(event, MicOpen) and self.speak_wav:
                self.jobs.put(event)  # 가짜 B 의 무음 타이머는 쓰지 않는다. WAV 가 끝나면 이쪽이 반납한다
                return
            if isinstance(event, Play):
                print(play_line(event, self.lang), flush=True)  # 원문 한 줄은 가짜 B 처럼 찍는다
                self.jobs.put(event)
                return
            if isinstance(event, StopPlay) and self.mt is not None:
                self.mt.cancel()
                self.tts.cancel()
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
                event = self.jobs.get()
                try:
                    if isinstance(event, MicOpen):
                        self._speak(event)
                    elif isinstance(event, Play) and self.tts is not None:
                        self._listen(event)
                except Exception as e:  # 데모라 한 발화가 실패해도 다음을 받는다
                    err(f"[데모 B] 실패 {type(e).__name__}: {e}")

        def _speak(self, event):
            t0 = time.perf_counter()
            pcm = read_pcm16(self.speak_wav)

            def on_utterance(u):
                err(f"[데모 B STT {time.perf_counter() - t0:5.2f}s] {u.text}")
                self._to_control(Spoken(event.turn, self.lang, u.text, uuid.uuid4().hex))

            self.asr.start(self.lang, on_utterance)
            for block in iter_blocks(pcm):
                self.asr.feed(block)
                time.sleep(0.02)  # 마이크처럼 실제 시간으로 넣는다
            self.asr.stop()
            err(f"[데모 B] WAV 끝 {time.perf_counter() - t0:.2f}s → 무음 신호로 반납")
            self._to_control(SilenceReached(event.turn))

        def _listen(self, event):
            t0 = time.perf_counter()
            src, dst, text = event.lang, self.lang, event.text
            audio, first = b"", None
            if event.translate:
                buf = out = ""
                for piece in self.mt.translate(text, src, dst, self.glossary):
                    out += piece
                    buf += piece
                    clauses = split_clauses(buf)
                    while len(clauses) > 1:  # 마지막 구는 아직 자라는 중일 수 있어 남긴다
                        clause = clauses.pop(0)
                        buf = buf[buf.index(clause) + len(clause):]
                        for pcm in self.tts.synthesize(clause, dst):
                            first = first or time.perf_counter() - t0
                            audio += pcm
                err(f"[데모 B MT {time.perf_counter() - t0:5.2f}s] {out.strip()}")
                text = buf
            for pcm in self.tts.synthesize(text, dst) if text.strip() else []:
                first = first or time.perf_counter() - t0
                audio += pcm
            path = self.out / f"{event.sender}-{event.turn}-{event.index}-{dst}.wav"
            write_wav(path, audio, self.tts.samplerate)
            err(f"[데모 B TTS {time.perf_counter() - t0:5.2f}s] 첫 소리 준비 {first or 0:.2f}s · "
                f"길이 {len(audio) / 2 / self.tts.samplerate:.2f}s → {path}")

    return DemoB
