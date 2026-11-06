# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""DSPy 로 번역 프롬프트·용어집 주입을 평가 세트에 맞춰 다듬을 수 있는지 보는 원형 (S15P31E111-119).

    spike/.venv-dspy/bin/python spike/dspy_mt.py

모델 대신 목 래퍼(interp MockTranslator)를 쓴다. 그래서 점수에는 의미가 없다. 보는 것은 흐름이다.
  1. 로컬 모델에 붙는가: litert-lm serve 와 같은 OpenAI 호환 /v1/chat/completions 를 흉내 내는 서버를
     같은 프로세스에 띄우고 dspy.LM("openai/...", api_base=...) 로 붙인다. 망을 끊고(unshare -rn) 돌린다.
  2. 프롬프트가 우리 모양을 지키는가: DSPy 기본 ChatAdapter 와, prompt.py v2 모양을 그대로 내는 직접 짠
     어댑터를 비교한다. Gemma 는 입력이 128토큰을 넘으면 첫 조각이 1.3초 → 10.5초 (ai/docs/model-wrapper-v2.md 3절).
  3. 최적화가 도는가, 몇 번 부르는가: Evaluate · LabeledFewShot · BootstrapFewShot · MIPROv2(예시 없이 지시문만).
     MIPROv2 의 지시문 제안 LM 은 DummyLM 으로 흉내 낸다 (정해 둔 후보를 돌려줌).
  4. 단말에 DSPy 없이 싣는가: 저장한 결과(json)를 표준 라이브러리로만 읽어 프롬프트 문자열을 다시 만들고,
     DSPy 가 실제로 보낸 프롬프트와 글자까지 같은지 본다.
"""
from __future__ import annotations

import json
import logging
import os
import pathlib
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "spike" / "out" / "dspy"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(REPO / "ai" / "src"))
sys.path.insert(0, str(REPO / "eval"))
os.environ.setdefault("DSPY_CACHEDIR", str(OUT / "dspy_cache"))

import dspy  # noqa: E402
from dspy.utils.dummies import DummyLM  # noqa: E402
from interp import Glossary, create_translator, load_config  # noqa: E402
from interp.mt.prompt import LANG_NAMES, build_prompt  # noqa: E402
from run_mt_eval import chrf, violations  # noqa: E402

CODES = {v: k for k, v in LANG_NAMES.items()}

# ---------------------------------------------------------------- 평가 세트 (eval/data/mt_v0.jsonl 20문장)

rows = [json.loads(line) for line in open(REPO / "eval/data/mt_v0.jsonl", encoding="utf-8")
        if line.strip() and not line.startswith("#")]
examples = [dspy.Example(text=r["src"], src=r["src_lang"], tgt=r["tgt_lang"],
                         terms=[f"{g['src']} -> {g['tgt']}" for g in r.get("glossary", [])],
                         translation=r["ref"], id=r["id"]).with_inputs("text", "src", "tgt", "terms")
            for r in rows]
train, dev = examples[0::2], examples[1::2]   # 방향이 섞이도록 번갈아 나눈다

# ---------------------------------------------------------------- litert-lm serve 흉내 (목 래퍼)

# 목 번역은 사전에 있으면 그 답을, 없으면 "[en] 원문" 을 낸다. 네 문장 중 두 문장만 사전에 넣어 train·dev 모두 점수가 갈리게 한다.
config = load_config().with_overrides({"mt": {"mock": {"dictionary": {r["src"]: r["ref"] for i, r in enumerate(rows) if i % 4 < 2}}}})
mock = create_translator(config)
mock.load()
REQUESTS: list[dict] = []


class Serve(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        REQUESTS.append(body)
        prompt = body["messages"][-1]["content"]
        if isinstance(prompt, list):
            prompt = "".join(p.get("text", "") for p in prompt)
        names = re.findall(r"\b(Korean|English)\b", prompt.split("\n", 1)[0])
        if len(names) == 2 and "[[ ##" not in prompt:  # 우리 모양: 첫 줄에 방향(앞이 원문 쪽), 빈 줄 뒤 마지막 문단이 원문
            out = mock.translate_text(prompt.rsplit("\n\n", 1)[-1], CODES[names[0]], CODES[names[1]])
        else:  # 다른 모양이면 작은 모델처럼 표식 없이 평문으로 답한다
            out = "Sure! Here is the translation."
        resp = {"id": f"x{len(REQUESTS)}", "object": "chat.completion", "created": int(time.time()),
                "model": body.get("model"), "choices": [{"index": 0, "finish_reason": "stop",
                                                         "message": {"role": "assistant", "content": out}}],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}
        data = json.dumps(resp).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


server = ThreadingHTTPServer(("127.0.0.1", 0), Serve)
threading.Thread(target=server.serve_forever, daemon=True).start()
API = f"http://127.0.0.1:{server.server_port}/v1"

# ---------------------------------------------------------------- DSPy 프로그램


class Translate(dspy.Signature):
    """Translate the following {src} text into {tgt}.
Output only the translation."""

    text: str = dspy.InputField()
    src: str = dspy.InputField(desc="ko | en")
    tgt: str = dspy.InputField(desc="ko | en")
    terms: list[str] = dspy.InputField(desc='glossary pairs like "크레인 -> crane"')
    translation: str = dspy.OutputField()


def is_translate(signature) -> bool:
    return "translation" in signature.output_fields and "text" in signature.input_fields


def user_message(instructions: str, x: dict) -> str:
    """prompt.py build_prompt() 와 같은 모양. 지시문의 {src}·{tgt} 를 언어 이름으로 바꾼다.

    DSPy 를 쓰지 않는다. 단말 쪽에서 저장한 결과로 프롬프트를 다시 만들 때도 이 함수 하나면 된다.
    """
    head = instructions.replace("{src}", LANG_NAMES[x["src"]]).replace("{tgt}", LANG_NAMES[x["tgt"]])
    lines = head.strip().splitlines()
    if x.get("terms"):
        lines.append("Terms: " + "; ".join(x["terms"]))
    return "\n".join(lines + ["", x["text"]])


class PromptV2Adapter(dspy.Adapter):
    """번역 호출만 우리 v2 모양으로 낸다. 시스템 메시지·필드 표식 없이 user 한 덩어리, 답은 글자 그대로.

    예시(demo)는 앞선 user/assistant 대화로 넣는다. 번역이 아닌 호출(최적화기가 지시문을 제안하게 하는 것)은
    DSPy 기본 ChatAdapter 에 넘긴다.
    """

    chat = dspy.ChatAdapter()

    def format(self, signature, demos, inputs):
        if not is_translate(signature):
            return self.chat.format(signature, demos, inputs)
        messages = []
        for d in demos:
            messages += [{"role": "user", "content": user_message(signature.instructions, d)},
                         {"role": "assistant", "content": d["translation"]}]
        return messages + [{"role": "user", "content": user_message(signature.instructions, inputs)}]

    def parse(self, signature, completion):
        if not is_translate(signature):
            return self.chat.parse(signature, completion)
        return {"translation": completion.strip()}


def metric(example, pred, trace=None):
    """chrF/100. 형식 위반(머리말·따옴표·원문 반복 …)이면 0, 지시한 용어가 빠지면 절반."""
    hyp = (pred.translation or "").strip()
    score = chrf(hyp, example.translation)[0] / 100 if hyp else 0.0
    if violations(hyp, example.text):
        score = 0.0
    if Glossary.missing(hyp, [tuple(t.split(" -> ")) for t in example.terms]):
        score *= 0.5
    return score >= 0.5 if trace is not None else score


# ---------------------------------------------------------------- 프롬프트 크기 (대리 지표)


def tokenizer():
    """Gemma 토크나이저가 노트북에 없다. o200k(tiktoken) 를 대리 지표로 쓴다. 없으면 None."""
    try:
        import tiktoken
        return tiktoken.get_encoding("o200k_base")
    except Exception as e:
        print(f"  (tiktoken 못 씀: {type(e).__name__}) → 글자 수·단어 수만", file=sys.stderr)
        return None


ENC = tokenizer()


class _Count(logging.Handler):
    """Evaluate 가 문장마다 남기는 ERROR 로그(어댑터 파싱 실패 등)를 센다."""

    n = 0

    def emit(self, record):
        _Count.n += 1


ERRORS = _Count(logging.ERROR)
logging.getLogger("dspy.utils.parallelizer").addHandler(ERRORS)
logging.getLogger("dspy.utils.parallelizer").propagate = False


def size(messages) -> dict:
    text = "\n".join(m["content"] for m in messages)
    return {"chars": len(text), "words": len(text.split()), "o200k": len(ENC.encode(text)) if ENC else None}


def prompt_sizes(adapter, demos, label) -> dict:
    sizes = [size(adapter.format(Translate, demos, dict(e.inputs()))) for e in dev]
    agg = {k: (round(sum(s[k] for s in sizes) / len(sizes), 1), max(s[k] for s in sizes)) if sizes[0][k] is not None
           else None for k in sizes[0]}
    print(f"  {label:<36} 평균/최대  글자 {agg['chars']}  단어 {agg['words']}  o200k {agg['o200k']}")
    return agg


# ---------------------------------------------------------------- 실행

# MIPROv2 지시문 후보를 흉내 낸다. 실제로는 제안 LM 이 쓴다. 단말 방향이 둘이라 {src}·{tgt} 자리를 남긴다.
CANDIDATES = [
    "Translate the following {src} text into {tgt}.\nOutput only the translation.",
    "Translate this {src} sentence into natural {tgt}.\nOutput only the translation. Keep the given terms.",
    "{src} to {tgt}. Output only the translation.",
]


def main():
    report: dict = {"api": API, "train": len(train), "dev": len(dev), "dspy": dspy.__version__}
    v2 = PromptV2Adapter()

    print("1) 직접 짠 어댑터가 prompt.py v2 와 글자까지 같은가")
    same = all(v2.format(Translate, [], dict(e.inputs()))[0]["content"]
               == build_prompt(e.text, e.src, e.tgt, [tuple(t.split(" -> ")) for t in e.terms]) for e in examples)
    print(f"  {len(examples)}문장 모두 같음: {same}")
    report["same_as_prompt_v2"] = same

    print("\n2) 프롬프트 크기 (dev 10문장, o200k 는 대리 지표)")
    demos2 = [dict(e) for e in train[:2]]
    report["size"] = {
        "v2_custom": prompt_sizes(v2, [], "직접 짠 어댑터 (= prompt v2)"),
        "v2_custom_2demos": prompt_sizes(v2, demos2, "직접 짠 어댑터 + 예시 2개"),
        "chat_adapter": prompt_sizes(dspy.ChatAdapter(), [], "DSPy 기본 ChatAdapter"),
        "chat_adapter_2demos": prompt_sizes(dspy.ChatAdapter(), demos2, "DSPy 기본 ChatAdapter + 예시 2개"),
        "json_adapter": prompt_sizes(dspy.JSONAdapter(), [], "DSPy JSONAdapter"),
    }
    (OUT / "chat_adapter_prompt.txt").write_text(
        "\n\n".join(f"--- {m['role']}\n{m['content']}" for m in dspy.ChatAdapter().format(
            Translate, [], dict(dev[0].inputs()))), encoding="utf-8")

    lm = dspy.LM("openai/gemma4-e2b", api_base=API, api_key="local", cache=False, temperature=0.0, max_tokens=256)
    runs = {}

    def evaluate(label, program, adapter):
        with dspy.context(lm=lm, adapter=adapter):
            n0, e0, t0 = len(REQUESTS), ERRORS.n, time.perf_counter()
            res = dspy.Evaluate(devset=dev, metric=metric, num_threads=1, display_progress=False,
                                max_errors=len(dev) + 1, failure_score=0.0)(program)
            runs[label] = {"score": round(float(res.score), 1), "calls": len(REQUESTS) - n0,
                           "parse_errors": ERRORS.n - e0, "s": round(time.perf_counter() - t0, 2)}
            print(f"  평가 {label:<30} 점수 {runs[label]['score']:5.1f}  호출 {runs[label]['calls']:3d}  "
                  f"파싱 실패 {runs[label]['parse_errors']:2d}")

    def compile_(label, fn):
        with dspy.context(lm=lm, adapter=v2):
            n0, t0 = len(REQUESTS), time.perf_counter()
            program = fn()
            runs[f"compile:{label}"] = {"calls": len(REQUESTS) - n0, "s": round(time.perf_counter() - t0, 2),
                                        "demos": len(program.demos)}
            print(f"  최적화 {label:<28} 번역 호출 {len(REQUESTS) - n0:3d}  예시 {len(program.demos)}개")
        return program

    print("\n3) 로컬 서버에 붙여 평가·최적화 (서버 요청 수 = 번역 모델 호출 수)")
    evaluate("ChatAdapter (기본)", dspy.Predict(Translate), dspy.ChatAdapter())
    evaluate("v2 어댑터, 예시 없음", dspy.Predict(Translate), v2)
    labeled = compile_("LabeledFewShot k=2", lambda: dspy.LabeledFewShot(k=2).compile(dspy.Predict(Translate),
                                                                                        trainset=train))
    evaluate("v2 + LabeledFewShot", labeled, v2)
    boot = compile_("BootstrapFewShot 2", lambda: dspy.BootstrapFewShot(
        metric=metric, max_bootstrapped_demos=2, max_labeled_demos=0, max_rounds=1).compile(
        dspy.Predict(Translate), trainset=train))
    evaluate("v2 + BootstrapFewShot", boot, v2)

    proposer = DummyLM([{"proposed_instruction": c} for c in CANDIDATES] * 20)
    mipro = None
    try:
        mipro = compile_("MIPROv2 지시문만 (후보 3, 시도 4)", lambda: dspy.MIPROv2(
            metric=metric, prompt_model=proposer, task_model=lm, auto=None, num_candidates=3,
            max_bootstrapped_demos=0, max_labeled_demos=0, num_threads=1, verbose=False).compile(
            dspy.Predict(Translate), trainset=train, valset=dev, num_trials=4, minibatch=False,
            program_aware_proposer=False, data_aware_proposer=False, tip_aware_proposer=False,
            fewshot_aware_proposer=False))
        evaluate("v2 + MIPROv2 지시문만", mipro, v2)
        print(f"  고른 지시문: {mipro.signature.instructions!r}")
        report["mipro_instruction"] = mipro.signature.instructions
    except Exception as e:
        report["mipro_error"] = f"{type(e).__name__}: {e}"
        print(f"  MIPROv2 실패: {report['mipro_error'][:300]}")
    report["runs"] = runs

    print("\n4) 단말에 DSPy 없이 싣는가: 저장한 json → 표준 라이브러리로 프롬프트 다시 만들기")
    checks = {}
    for label, program in (("bootstrap", boot), ("mipro", mipro)):
        if program is None:
            continue
        path = OUT / f"compiled_{label}.json"
        program.save(str(path))
        state = json.loads(path.read_text(encoding="utf-8"))          # 여기부터 DSPy 를 쓰지 않는다
        instructions = state["signature"]["instructions"]
        demos = state["demos"]
        x = dict(dev[-1].inputs())
        rebuilt = []
        for d in demos:
            rebuilt += [{"role": "user", "content": user_message(instructions, d)},
                        {"role": "assistant", "content": d["translation"]}]
        rebuilt.append({"role": "user", "content": user_message(instructions, x)})
        with dspy.context(lm=lm, adapter=v2):                          # DSPy 가 실제로 보내는 것과 비교
            n0 = len(REQUESTS)
            program(**x)
            sent = REQUESTS[n0]["messages"]
        checks[label] = {"same": rebuilt == sent, "turns": len(sent), "demos": len(demos),
                         "o200k": size(sent)["o200k"], "json": str(path.relative_to(REPO))}
        print(f"  {label:<10} 다시 만든 프롬프트 == DSPy 가 보낸 것: {rebuilt == sent}  "
              f"(대화 {len(sent)}턴, 예시 {len(demos)}개, o200k {checks[label]['o200k']})")
        if not demos:  # 예시가 없으면 고정 문자열 하나다. 단말 prompt.py 에 옮겨 쓸 모양
            template = user_message(instructions, {"text": "{text}", "src": "ko", "tgt": "en",
                                                   "terms": ["{term} -> {term_tgt}"]})
            (OUT / f"prompt_{label}_ko-en.txt").write_text(template, encoding="utf-8")
            print(f"  → 고정 프롬프트: spike/out/dspy/prompt_{label}_ko-en.txt")
    report["export"] = checks

    print("\n5) 무엇이 불렸나")
    report["request_keys"] = sorted({k for r in REQUESTS for k in r})
    report["litellm_imported"] = "litellm" in sys.modules
    report["total_requests"] = len(REQUESTS)
    print(f"  요청 본문 키: {report['request_keys']}")
    print(f"  litellm import 됨: {report['litellm_imported']}  ·  총 요청 {len(REQUESTS)}")
    # 예시를 넣은 번역 요청 중, 예시의 방향(첫 줄)이 지금 문장의 방향과 다른 것
    def head(m):
        return m["content"].split("\n", 1)[0]
    with_demos = [r for r in REQUESTS if len(r["messages"]) > 1 and r["messages"][0]["role"] == "user"]
    mixed = [r for r in with_demos if any(head(m) != head(r["messages"][-1])
                                          for m in r["messages"][:-1] if m["role"] == "user")]
    report["demo_direction_mixed"] = {"with_demos": len(with_demos), "mixed": len(mixed)}
    print(f"  예시를 넣은 번역 요청 {len(with_demos)}건 중 예시 방향이 다른 것 {len(mixed)}건")
    if mixed:
        (OUT / "request_mixed_direction.json").write_text(json.dumps(mixed[0], ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
