"""gemma-translator 설치 확인: 한→영, 영→한 1문장씩 번역하고 지연을 잰다.

    venv/bin/python mt_smoke.py [모델 경로]

모델 경로를 안 주면 `litert-lm import ... gemma4-e2b`가 만든 위치를 쓴다.
출력 마지막 줄은 JSON이라 version-pin.md 기록에 그대로 붙인다.
"""
import json
import os
import resource
import sys
import time

import litert_lm

MODEL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.environ.get("LITERT_LM_DIR", os.path.expanduser("~/.litert-lm")),
    "models", "gemma4-e2b", "model.litertlm")

CASES = [
    ("ko→en", "Translate Korean to English. Output only the translation.",
     "오늘 회의는 세 시에 시작합니다."),
    ("en→ko", "Translate English to Korean. Output only the translation.",
     "Please wear your safety helmet before entering the site."),
]


def run_case(engine, name, system, text):
    sampler = litert_lm.SamplerConfig(top_k=1, seed=0)  # 같은 입력이면 같은 출력
    with engine.create_conversation(
            messages=[litert_lm.Message.system(system)],
            sampler_config=sampler) as conv:
        t0 = time.perf_counter()
        first = last = None
        out = []
        for chunk in conv.send_message_async(text):
            for item in chunk.get("content", []):
                if item.get("type") == "text" and item.get("text"):
                    last = time.perf_counter()
                    first = first or last
                    out.append(item["text"])
        total = conv.token_count
    result = "".join(out).strip()
    n_out = len(engine.tokenize(result)) if result else 0
    return {
        "case": name,
        "input": text,
        "output": result,
        "ttft_ms": round(1000 * (first - t0)) if first else None,
        "total_ms": round(1000 * (last - t0)) if last else None,
        "prefill_tokens": total - n_out,
        "decode_tokens": n_out,
        "decode_tok_s": round((n_out - 1) / (last - first), 2)
        if first and last > first and n_out > 1 else None,
    }


def main():
    t0 = time.perf_counter()
    with litert_lm.Engine(MODEL, backend=litert_lm.Backend.CPU()) as engine:
        load_s = round(time.perf_counter() - t0, 2)
        print(f"model={MODEL} load={load_s}s", flush=True)
        rows = []
        for case in CASES:
            row = run_case(engine, *case)
            print(f"[{row['case']}] {row['input']} -> {row['output']}  "
                  f"TTFT={row['ttft_ms']}ms decode={row['decode_tok_s']}tok/s",
                  flush=True)
            rows.append(row)
    peak_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    print(json.dumps({"load_s": load_s, "peak_rss_mb": peak_mb, "cases": rows},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
