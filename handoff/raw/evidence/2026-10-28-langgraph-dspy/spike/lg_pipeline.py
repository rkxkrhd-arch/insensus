# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""목 ASR → 목 MT → 목 TTS 한 발화를 직접 부를 때와 LangGraph 로 이을 때를 비교한다 (S15P31E111-119 원형).

    spike/.venv-langgraph/bin/python spike/lg_pipeline.py

래퍼는 저장소 ai/src 의 목 엔진을 그대로 쓴다 (모델 없음). 세 가지를 같은 래퍼·같은 문장으로 돌린다.
  direct    지금 방식. ASR 콜백으로 받은 문장을 번역하며, 구가 차면 바로 TTS (ai/tools/check_e2e.py listen)
  lg-3node  asr → mt → tts 노드 셋. LangGraph 의 기본 모양. 앞 노드가 끝나야 다음 노드가 돈다
  lg-2node  asr → listen. 번역과 TTS 를 한 노드에 두고 소리 조각은 get_stream_writer 로 흘린다

잴 것
  1) 지연 0 목으로 N회 돌린 발화당 시간 → LangGraph 가 더하는 시간
  2) 목 지연(조각 0.05초, 구 0.3초)을 켜고 첫 소리까지 시간 → 노드를 단계마다 나누면 구 단위 흘리기가 깨지는지
"""
from __future__ import annotations

import pathlib
import statistics
import sys
import time
from typing import TypedDict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "ai" / "src"))

from interp import SAMPLE_RATE, create_synthesizer, create_transcriber, create_translator, load_config  # noqa: E402
from interp.tts import split_clauses  # noqa: E402
from langgraph.config import get_stream_writer  # noqa: E402
from langgraph.graph import END, START, StateGraph  # noqa: E402

SRC = "굴착기가 움직이는 동안에는, 2미터 이상 떨어져 주시고, 신호수의 지시를 따라 주세요."
TGT = "While the excavator is moving, please stay at least two meters away, and follow the signaler's instructions."
PCM_1S = b"\x00\x00" * SAMPLE_RATE  # 무음 1초. 목 ASR 은 every_s(1초)만큼 쌓이면 대본 문장을 하나 낸다


def make(mt_latency: float, tts_latency: float):
    config = load_config().with_overrides({
        "asr": {"mock": {"script": [SRC], "every_s": 1.0}},
        "mt": {"mock": {"latency_s": mt_latency, "dictionary": {SRC: TGT}}},
        "tts": {"mock": {"latency_s": tts_latency}},
    })
    asr, mt, tts = create_transcriber(config), create_translator(config), create_synthesizer(config)
    for w in (asr, mt, tts):
        w.load()
    return asr, mt, tts


def hear(asr, pcm: bytes) -> str:
    """말하는 단말: 소리를 넣고 확정 문장을 받는다. 실제 ASR 은 작업 스레드에서 콜백을 부른다."""
    got: list[str] = []
    asr.start("ko", lambda u: got.append(u.text))
    asr.feed(pcm)
    asr.stop()
    return got[0]


def listen(mt, tts, text, src, dst, emit):
    """듣는 단말: check_e2e.listen() 과 같은 순서. 소리 조각마다 emit(pcm)."""
    buf = ""
    for piece in mt.translate(text, src, dst):
        buf += piece
        clauses = split_clauses(buf)
        while len(clauses) > 1:  # 마지막 구는 아직 자라는 중일 수 있으니 남긴다
            clause = clauses.pop(0)
            buf = buf[buf.index(clause) + len(clause):]
            for pcm in tts.synthesize(clause, dst):
                emit(pcm)
    for pcm in tts.synthesize(buf, dst) if buf.strip() else []:
        emit(pcm)


class S(TypedDict, total=False):
    pcm: bytes
    text: str
    translation: str


def graph_3node(asr, mt, tts):
    def asr_node(state: S) -> S:
        return {"text": hear(asr, state["pcm"])}

    def mt_node(state: S) -> S:
        return {"translation": "".join(mt.translate(state["text"], "ko", "en"))}

    def tts_node(state: S) -> S:
        write = get_stream_writer()
        for pcm in tts.synthesize(state["translation"], "en"):
            write(pcm)
        return {}

    g = StateGraph(S)
    g.add_node("asr", asr_node)
    g.add_node("mt", mt_node)
    g.add_node("tts", tts_node)
    g.add_edge(START, "asr")
    g.add_edge("asr", "mt")
    g.add_edge("mt", "tts")
    g.add_edge("tts", END)
    return g.compile()


def graph_2node(asr, mt, tts):
    def asr_node(state: S) -> S:
        return {"text": hear(asr, state["pcm"])}

    def listen_node(state: S) -> S:
        listen(mt, tts, state["text"], "ko", "en", get_stream_writer())
        return {}

    g = StateGraph(S)
    g.add_node("asr", asr_node)
    g.add_node("listen", listen_node)
    g.add_edge(START, "asr")
    g.add_edge("asr", "listen")
    g.add_edge("listen", END)
    return g.compile()


def run_direct(asr, mt, tts):
    t0 = time.perf_counter()
    first = None
    n = 0

    def emit(pcm):
        nonlocal first, n
        first = first or time.perf_counter() - t0
        n += len(pcm)
    listen(mt, tts, hear(asr, PCM_1S), "ko", "en", emit)
    return time.perf_counter() - t0, first, n


def run_graph(graph):
    t0 = time.perf_counter()
    first = None
    n = 0
    for pcm in graph.stream({"pcm": PCM_1S}, stream_mode="custom"):
        first = first or time.perf_counter() - t0
        n += len(pcm)
    return time.perf_counter() - t0, first, n


def runners(asr, mt, tts):
    g3, g2 = graph_3node(asr, mt, tts), graph_2node(asr, mt, tts)
    return {"direct": lambda: run_direct(asr, mt, tts),
            "lg-3node": lambda: run_graph(g3),
            "lg-2node": lambda: run_graph(g2)}


def main():
    asr, mt, tts = make(0.0, 0.0)
    runs = runners(asr, mt, tts)
    nbytes = runs["direct"]()[2]
    for name, fn in runs.items():
        assert fn()[2] == nbytes, f"{name}: 소리 길이가 다르다"
    print(f"발화 하나 = 입력 무음 1초 → '{SRC[:12]}…' → 소리 {nbytes / 2 / tts.samplerate:.2f}초\n")

    N = 2000
    print(f"1) 지연 0 목, 발화당 시간 (N={N}, 5회 중앙값)")
    base = None
    for name, fn in runs.items():
        meds = []
        for _ in range(5):
            t0 = time.perf_counter()
            for _ in range(N):
                fn()
            meds.append((time.perf_counter() - t0) / N)
        m = statistics.median(meds)
        base = base or m
        print(f"   {name:<9} {m * 1e3:7.3f} ms/발화   direct 대비 +{(m - base) * 1e3:6.3f} ms")

    print("\n2) 목 지연 켬 (번역 조각 0.05초, TTS 구 0.3초), 첫 소리까지 / 끝까지 (3회 중앙값)")
    runs = runners(*make(0.05, 0.3))
    for name, fn in runs.items():
        rs = [fn() for _ in range(3)]
        print(f"   {name:<9} 첫 소리 {statistics.median(r[1] for r in rs):5.2f}s   끝 {statistics.median(r[0] for r in rs):5.2f}s")


if __name__ == "__main__":
    main()
