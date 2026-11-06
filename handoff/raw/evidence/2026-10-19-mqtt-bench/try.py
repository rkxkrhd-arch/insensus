# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
import os

import litert_lm

MODEL = os.path.expanduser("~/.litert-lm/models/gemma4-e2b/model.litertlm")

LANG_NAME = {"ko": "Korean", "en": "English"}


def load():
    print("모델 올리는 중", flush=True)
    engine = litert_lm.Engine(MODEL, backend=litert_lm.Backend.CPU())
    print("다 올림", flush=True)
    return engine


def translate(engine, text, src, dst):
    system = f"Translate {LANG_NAME[src]} to {LANG_NAME[dst]}. Output only the translation."
    sampler = litert_lm.SamplerConfig(top_k=1, seed=0)
    out = []
    with engine.create_conversation(
            messages=[litert_lm.Message.system(system)],
            sampler_config=sampler) as conv:
        for chunk in conv.send_message_async(text):
            for item in chunk.get("content", []):
                if item.get("type") == "text" and item.get("text"):
                    out.append(item["text"])
    return "".join(out).strip()


if __name__ == "__main__":
    engine = load()
    print(translate(engine, "오늘 회의는 세 시에 시작합니다.", "ko", "en"))
    print(translate(engine, "Where is the exit?", "en", "ko"))
