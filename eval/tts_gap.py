#!/usr/bin/env python3
"""TTS 가 재생을 따라가는지 잰다 — 구 사이 끊김 (S15P31E111-96 · -148 후속, 2026-11-02 권준선).

돌리는 법 (Pi, 모델이 ai/models 에 있을 때)
  cd ai && ../.venv/bin/python ../eval/tts_gap.py --mode pipe --mt quickmt --steps 5 --threads 2 \
      --sentences ../eval/data/tts_gap_v0.tsv --tag pi03_quickmt --out ../eval/reports/runs
결과: <out>/<tag>.jsonl 한 줄 = 한 발화 (구마다 나온 시각·합성 시간·소리 길이·앞의 빈 시간)

듣는 단말(backend/tools/e2e_demo/listener.py)과 같은 순서로 돈다:
  번역 조각을 모아 구가 둘 이상 되면 앞 구를 TTS 에 넘기고(같은 스레드), 끝나면 남은 구를 넘긴다.
TTS 가 소리 조각을 내놓은 시각과 길이로 「재생이 실시간으로 이어졌다면 어디서 비었나」를 계산한다.
  재생 시작 = max(이 조각이 나온 때, 앞 조각 재생이 끝난 때),  빈 시간 = 재생 시작 - 앞 조각 끝
모드
  pipe  번역(gemma|quickmt) + TTS 를 듣는 단말처럼 같이 돌린다
  tts   번역문을 미리 받아 두고 TTS 만 돌린다 (steps·threads 바꿔 가며)
"""
import argparse
import json
import statistics
import sys
import threading
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ai" / "src"))

from interp import Glossary, load_config
from interp.mt.factory import create_translator
from interp.tts import split_clauses
from interp.tts.factory import create_synthesizer

SENTENCES = [  # (id, 원문 언어, 원문)  — 평가 문장 v2 의 xlong, 구가 4~6개 나오는 것
    ("v342", "ko", "사고가 나면 먼저 다친 사람을 안전한 곳으로 옮기고, 119에 전화한 다음, 저에게 알려 주세요. 사진은 찍지 말고 현장은 그대로 두세요."),
    ("v344", "ko", "오전에는 사찰을 둘러보고 점심을 먹은 뒤, 오후에는 전망대까지 올라갔다가 4시에 버스로 돌아옵니다. 많이 걷는 날이니 편한 신발을 신으세요."),
    ("v345", "ko", "크레인이 짐을 들어 올릴 때는 짐 아래로 절대 들어가지 말고, 신호수 한 사람만 신호를 보내며, 다른 사람은 신호수가 작업 끝을 알릴 때까지 반경 밖에서 기다립니다."),
    ("v342e", "en", "If there is an accident, first move the injured person to a safe place, call 119, and then let me know. Do not take photos, and leave the site as it is."),
    ("v344e", "en", "In the morning we look around the temple, have lunch, then in the afternoon we go up to the observatory and come back by bus at 4. It's a day of a lot of walking, so wear comfortable shoes."),
    ("v345e", "en", "When the crane lifts a load, never go under the load, only one signaler gives signals, and everyone else waits outside the radius until the signaler announces the work is done."),
]


class Cpu:
    """/proc/stat 로 4코어 전체 사용률 평균."""
    def __init__(self):
        self.samples, self._stop = [], threading.Event()
    def _read(self):
        v = list(map(int, open("/proc/stat").readline().split()[1:]))
        return sum(v), v[3] + v[4]
    def _run(self):
        t0, i0 = self._read()
        while not self._stop.wait(0.2):
            t1, i1 = self._read()
            if t1 > t0: self.samples.append(1 - (i1 - i0) / (t1 - t0))
            t0, i0 = t1, i1
    def __enter__(self):
        self.th = threading.Thread(target=self._run, daemon=True); self.th.start(); return self
    def __exit__(self, *a):
        self._stop.set(); self.th.join()
    @property
    def mean(self): return round(100 * statistics.mean(self.samples), 1) if self.samples else None


def gaps(chunks):
    """chunks: [(나온 시각 s, 소리 길이 s)] → (재생 시작 s, [빈 시간 s ...], 재생 끝 s)."""
    end = None; out = []; start0 = None
    for ready, dur in chunks:
        if end is None:
            start0 = start = ready
        else:
            start = max(ready, end); out.append(start - end)
        end = start + dur
    return start0, out, end


def detail(chunks, synth, texts):
    """조각마다: 구 글자, 나온 시각, 합성 시간, 소리 길이, 재생 시작, 이 조각 앞의 빈 시간."""
    out, end = [], None
    for (ready, dur), (syn, _), t in zip(chunks, synth, texts):
        start = ready if end is None else max(ready, end)
        out.append(dict(text=t, chars=len(t), ready_s=round(ready, 3), synth_s=round(syn, 3), audio_s=round(dur, 3),
                        play_start_s=round(start, 3), gap_before_s=None if end is None else round(start - end, 3)))
        end = start + dur
    return out


def run_one(sid, src, text, mt, tts, glossary, t_fixed=None, wav_path=None):
    dst = "en" if src == "ko" else "ko"
    t0 = time.perf_counter(); chunks, clauses, pcm_all, synth, texts = [], [], [], [], []
    def say(clause):
        clauses.append(clause); ts = time.perf_counter()
        for pcm in tts.synthesize(clause, dst):
            now = time.perf_counter()
            dur = len(pcm) / 2 / tts.samplerate
            chunks.append((now - t0, dur)); pcm_all.append(pcm); synth.append((now - ts, dur)); texts.append(clause); ts = now
    mt_first = mt_done = None; out = ""
    with Cpu() as cpu:
        if t_fixed is None:
            buf = ""
            for n, piece in enumerate(mt.translate(text, src, dst, glossary)):
                if n == 0: mt_first = time.perf_counter() - t0
                out += piece; buf += piece
                cl = split_clauses(buf)
                while len(cl) > 1:
                    c = cl.pop(0)
                    norm = " ".join(buf.split()) + (" " if buf[-1:].isspace() else "")
                    buf = norm[norm.index(c) + len(c):]
                    say(c)
            mt_done = time.perf_counter() - t0
            rest = buf
        else:
            out = rest = t_fixed
        for c in split_clauses(rest): say(c)
    start, g, end = gaps(chunks)
    tts_s = sum(s for s, _ in synth); aud = sum(d for _, d in synth)
    if wav_path:
        with wave.open(str(wav_path), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(tts.samplerate); w.writeframes(b"".join(pcm_all))
    return dict(id=sid, dir=f"{src}-{dst}", translation=out.strip(), clauses=len(clauses), chunks=len(chunks),
                mt_first_s=None if mt_first is None else round(mt_first, 3), mt_done_s=None if mt_done is None else round(mt_done, 3),
                first_audio_s=round(start, 3), audio_s=round(aud, 3), tts_s=round(tts_s, 3), rtf=round(tts_s / aud, 3),
                gap_n=sum(1 for x in g if x > 0.05), gap_total_s=round(sum(g), 3), gap_max_s=round(max(g, default=0), 3),
                end_s=round(end, 3), cpu_pct=cpu.mean,
                per_chunk=[[round(s, 3), round(d, 3)] for s, d in synth],
                detail=detail(chunks, synth, texts))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["pipe", "tts"], required=True)
    ap.add_argument("--mt", default="gemma")
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--repeat", type=int, default=2)
    ap.add_argument("--fixed", help="tts 모드: 번역문 JSON (pipe 결과 파일)")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", default=str(HERE / "reports" / "runs"), help="결과 폴더")
    ap.add_argument("--wav", action="store_true")
    ap.add_argument("--kv", default="none", help="Gemma max_num_tokens. none = 모델 기본값 (2호기는 512 에서 실패)")
    ap.add_argument("--sentences", help="id<TAB>lang<TAB>text TSV (첫 줄 머리). 없으면 내장 6문장")
    a = ap.parse_args()
    over = {"tts": {"engine": "supertonic", "threads": a.threads,
                    "supertonic": {"model_dir": "models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11", "steps": a.steps}}}
    if a.mode == "pipe":
        over["mt"] = {"engine": a.mt, "quickmt": {"model_dir": "models/quickmt-e111-v3", "preload": ["ko-en", "en-ko"]},
                      "gemma": {
                                # 2·3호기에서 512 를 주면 첫 번역이 DYNAMIC_UPDATE_SLICE 로 실패한다 (2026-11-02). --kv 로 고른다
                                "max_num_tokens": None if a.kv == "none" else int(a.kv)}}
    cfg = load_config("pi").with_overrides(over)
    tts = create_synthesizer(cfg); t = time.perf_counter(); tts.load(); print(f"[{a.tag}] TTS 로딩 {time.perf_counter()-t:.1f}s", flush=True)
    mt = glossary = None
    if a.mode == "pipe":
        mt = create_translator(cfg); t = time.perf_counter(); mt.load(); print(f"[{a.tag}] MT({a.mt}) 로딩 {time.perf_counter()-t:.1f}s", flush=True)
        glossary = Glossary.load(cfg.path("mt.glossary"))
    fixed = {}
    if a.fixed:
        for l in open(a.fixed, encoding="utf-8"):
            r = json.loads(l); fixed.setdefault(r["id"], r["translation"])
    sents = SENTENCES
    if a.sentences:
        rows = [l.rstrip("\n").split("\t") for l in open(a.sentences, encoding="utf-8") if l.strip() and not l.startswith("#")][1:]
        sents = [(r[0], r[1], r[2]) for r in rows if len(r) >= 3]
    outp = Path(a.out) / f"{a.tag}.jsonl"; outp.parent.mkdir(parents=True, exist_ok=True)
    wd = Path(a.out) / "wav"
    if a.wav: wd.mkdir(exist_ok=True)
    with open(outp, "w", encoding="utf-8") as f:
        for rep in range(a.repeat):
            for sid, src, text in sents:
                r = run_one(sid, src, text, mt, tts, glossary, fixed.get(sid) if a.mode == "tts" else None,
                            wd / f"{a.tag}_{sid}.wav" if (a.wav and rep == 0) else None)
                r.update(tag=a.tag, rep=rep, mode=a.mode, mt=a.mt if a.mode == "pipe" else None, steps=a.steps, threads=a.threads)
                f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
                print(f"  {sid:6s} 구{r['clauses']} 조각{r['chunks']} 첫소리 {r['first_audio_s']:5.2f}s · TTS/소리 {r['rtf']:.2f} · 빈 {r['gap_n']}회 {r['gap_total_s']:5.2f}s (최대 {r['gap_max_s']:.2f}) · CPU {r['cpu_pct']}%", flush=True)
    rs = [json.loads(l) for l in open(outp, encoding="utf-8")]
    print(f"[{a.tag}] 합계  TTS/소리 중앙 {statistics.median(r['rtf'] for r in rs):.2f} · 빈 시간 합 중앙 {statistics.median(r['gap_total_s'] for r in rs):.2f}s · 첫소리 중앙 {statistics.median(r['first_audio_s'] for r in rs):.2f}s · CPU {statistics.mean(r['cpu_pct'] for r in rs):.0f}%", flush=True)


if __name__ == "__main__":
    main()
