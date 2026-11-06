# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# ssafy-01 STT 확인 (S15P31E111-141): 6문장을 받아 적고, 말 끝을 VAD 와 에너지로 나란히 본다. backend/ 에서 python - 로 돈다
import time
from pathlib import Path

from tools.e2e_demo.common import use_interp

use_interp()
from interp import create_transcriber, load_config  # noqa: E402
from interp.common.audio import read_pcm16  # noqa: E402
from tools.e2e_demo import audio_span  # noqa: E402
from tools.e2e_demo.speaker import vad_span, wav_list  # noqa: E402

config = load_config("pi")
asr = create_transcriber(config)
t0 = time.monotonic()
asr.load()
print(f"STT load {time.monotonic() - t0:.1f}s", flush=True)
vad = vad_span(config)
for wav, ref in wav_list([Path.home() / "e111-e2e" / "wavs"]):
    pcm = read_pcm16(wav)
    v, e = vad(pcm), audio_span.voice_blocks(pcm, 16000, 20)
    t0 = time.monotonic()
    text = asr.transcribe(pcm + b"\0" * 32000, "ko")  # 뒤 무음 1초 (꼬리 잘림 방지)
    print(f"{wav.name} 길이 {len(pcm) / 32000:.2f}s · VAD {v[0]:.2f}~{v[1]:.2f}s · 에너지 끝 {(e[1] + 1) * 0.02:.2f}s"
          f" · 인식 {time.monotonic() - t0:.2f}s\n  STT  {text}\n  정답 {ref}", flush=True)
