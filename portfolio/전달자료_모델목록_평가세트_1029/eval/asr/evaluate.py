#!/usr/bin/env python3
"""STT 성능 평가. 녹음 세트를 엔진에 넣어 정확도·속도·안정성 지표를 내고 보고서를 만든다.

    python evaluate.py --lang ko                     # 정확도·RTF (빠르게 흘려 넣기)
    python evaluate.py --lang ko --realtime          # 실제 속도로: 종료 후 지연·첫 자막 시간
    python evaluate.py --lang en --engine mock       # 모델 없이 평가 흐름만 확인

엔진은 백엔드 계약(start/feed/stop, Transcriber)을 따르는 것이면 무엇이든 된다.
    --engine twopass | mock | 모듈경로:클래스이름
결과: reports/<시각>_<엔진>_<언어>/results.csv, summary.md
"""
from __future__ import annotations

import argparse
import csv
import datetime
import importlib
import platform
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "asr_twopass" / "src"))  # 설치하지 않아도 asr_twopass를 쓸 수 있게

from metrics import keyword_hits, score  # noqa: E402

SAMPLE_RATE = 16000
NOISE_DIR = ROOT / "data" / "_noise"
DURATION_CLASSES = [(2.0, "short(<2s)"), (5.0, "medium(2-5s)"), (10.0, "long(5-10s)"), (float("inf"), "xlong(>10s)")]

# 목표값 (제안). 멘토·팀과 확정한 뒤 고친다. mode: fast=빠르게 흘려 넣기, realtime=실제 속도
TARGETS = [
    # (항목, 지표 키, 비교, 목표, 판정 모드)
    ("한국어 CER (숫자 문장 제외)", "cer_non_number", "<=", 0.10, "any", "ko"),
    ("영어 WER (숫자 문장 제외)", "wer_non_number", "<=", 0.15, "any", "en"),
    ("핵심어 재현율", "keyword_recall", ">=", 0.95, "any", None),
    ("빈 결과율", "empty_rate", "<=", 0.02, "any", None),
    ("환각 (무음·잡음 파일에서 나온 발화 수)", "hallucinations", "<=", 0, "any", None),
    ("RTF 평균 (Pi 기준)", "rtf_mean", "<=", 0.5, "fast", None),
    ("종료 후 지연 p90 (초)", "after_end_p90", "<=", 0.5, "realtime", None),
]


# ---------------------------------------------------------------- 입력

def load_sentences(lang: str) -> dict[str, dict]:
    path = ROOT / "data" / lang / "sentences.tsv"
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    out = {}
    for r in rows:
        alts = [a for a in (r.get("alternatives") or "").split("|") if a.strip()]
        r["refs"] = [r["text"], *alts]
        r["keyword_list"] = [k.strip() for k in (r.get("keywords") or "").split(";") if k.strip()]
        out[r["id"]] = r
    return out


def load_pcm16(path: Path) -> tuple[bytes, float]:
    audio, sr = sf.read(str(path), dtype="float32", always_2d=True)
    audio = audio.mean(axis=1)
    if sr != SAMPLE_RATE and len(audio):
        n = int(round(len(audio) * SAMPLE_RATE / sr))
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)
    return (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes(), len(audio) / SAMPLE_RATE


def duration_class(seconds: float) -> str:
    return next(name for limit, name in DURATION_CLASSES if seconds < limit)


# ---------------------------------------------------------------- 엔진

class PartialTimer:
    """첫 실시간 자막이 나온 시각을 잰다 (엔진이 on_partial을 지원할 때만)."""

    def __init__(self):
        self.t0 = 0.0
        self.first = None

    def reset(self):
        self.t0, self.first = time.perf_counter(), None

    def __call__(self, _text: str):
        if self.first is None:
            self.first = time.perf_counter() - self.t0


def create_engine(name: str, threads: int, partial: PartialTimer, overrides: list[str] | None = None):
    if name == "twopass":
        from asr_twopass import TwoPassConfig, TwoPassTranscriber, config_with_overrides
        config = config_with_overrides(TwoPassConfig(num_threads=threads), overrides)
        return TwoPassTranscriber(config, on_partial=partial)
    if name == "mock":
        from asr_twopass import MockTranscriber
        return MockTranscriber()
    if ":" in name:
        module, cls = name.split(":", 1)
        engine = getattr(importlib.import_module(module), cls)()
        if hasattr(engine, "on_partial"):
            engine.on_partial = partial
        return engine
    raise SystemExit(f"알 수 없는 엔진: {name}")


def run_one(engine, lang: str, pcm: bytes, block_ms: int, realtime: bool, partial: PartialTimer) -> dict:
    texts: list[str] = []
    partial.reset()
    t0 = partial.t0
    engine.start(lang, lambda u: texts.append(u.text))
    block = int(SAMPLE_RATE * block_ms / 1000) * 2
    for i in range(0, len(pcm), block):
        engine.feed(pcm[i:i + block])
        if realtime:
            time.sleep(block_ms / 1000)
    t_end = time.perf_counter()
    engine.stop()
    t_done = time.perf_counter()
    return {"texts": texts, "after_end": t_done - t_end, "total": t_done - t0, "first_partial": partial.first}


def rss_mb() -> float | None:
    try:
        import psutil
        return psutil.Process().memory_info().rss / 1024 / 1024
    except ImportError:
        return None


# ---------------------------------------------------------------- 집계

def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    k = (len(values) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def aggregate(rows: list[dict]) -> dict:
    ok = [r for r in rows if not r["error"]]
    if not ok:
        return {"n": 0}
    non_num = [r for r in ok if r["number"] != "y"]
    after = [r["after_end"] for r in ok]

    def ratio(edits, lens, subset):
        total = sum(r[lens] for r in subset)
        return sum(r[edits] for r in subset) / total if total else None

    kw_total = sum(r["kw_total"] for r in ok)
    return {
        "n": len(ok),
        "errors": len(rows) - len(ok),
        "cer": ratio("char_edits", "char_len", ok),
        "wer": ratio("word_edits", "word_len", ok),
        "cer_non_number": ratio("char_edits", "char_len", non_num),
        "wer_non_number": ratio("word_edits", "word_len", non_num),
        "ser": sum(not r["exact"] for r in ok) / len(ok),
        "keyword_recall": sum(r["kw_hits"] for r in ok) / kw_total if kw_total else None,
        "empty_rate": sum(r["hyp"] == "" for r in ok) / len(ok),
        "utterances_per_file": statistics.mean(r["n_utt"] for r in ok),
        "rtf_mean": statistics.mean(r["rtf"] for r in ok),
        "after_end_mean": statistics.mean(after),
        "after_end_p90": percentile(after, 0.9),
        "first_partial_mean": statistics.mean(fp) if (fp := [r["first_partial"] for r in ok
                                                          if r["first_partial"] is not None]) else None,
    }


def fmt(v, pct=False) -> str:
    if v is None:
        return "-"
    if pct:
        return f"{v * 100:.1f}%"
    return f"{v:.3f}" if isinstance(v, float) else str(v)


def group_table(rows: list[dict], key: str, title: str) -> list[str]:
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(str(r[key]), []).append(r)
    lines = [f"### {title}", "", "| 그룹 | 파일 | CER | WER | 문장 오류율 | 핵심어 재현율 | 빈 결과율 | RTF | 종료 후 지연 평균 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name in sorted(groups):
        a = aggregate(groups[name])
        if not a["n"]:
            continue
        lines.append(f"| {name} | {a['n']} | {fmt(a['cer'], True)} | {fmt(a['wer'], True)} | {fmt(a['ser'], True)} | "
                     f"{fmt(a['keyword_recall'], True)} | {fmt(a['empty_rate'], True)} | {fmt(a['rtf_mean'])} | "
                     f"{fmt(a['after_end_mean'])}s |")
    return lines + [""]


# ---------------------------------------------------------------- 보고서

def write_report(out_dir: Path, args, rows: list[dict], noise_rows: list[dict], load_s: float, peak_rss) -> str:
    overall = aggregate(rows)
    overall["hallucinations"] = sum(r["n_utt"] for r in noise_rows) if noise_rows else None
    mode = "realtime" if args.realtime else "fast"
    lines = [
        f"# STT 평가 보고서 — {args.engine} / {args.lang}",
        "",
        f"- 일시: {datetime.datetime.now():%Y-%m-%d %H:%M}",
        f"- 기기: {platform.node()} ({platform.machine()}, {platform.system()}) — **공식 속도 수치는 Pi 5에서 잰 값만 쓴다**",
        f"- 설정 덮어쓰기: {' '.join(args.set) or '없음 (기본값)'}",
        f"- 모드: {mode} (블록 {args.block_ms}ms) · 스레드 {args.threads} · 모델 로딩 {load_s:.2f}s"
        + (f" · 최대 메모리(RSS) {peak_rss:.0f}MB" if peak_rss else ""),
        f"- 평가 파일: {overall.get('n', 0)}개 (오류 {overall.get('errors', 0)}개) · 무음·잡음 파일 {len(noise_rows)}개",
        "",
        "## 목표 대비",
        "",
        "| 항목 | 결과 | 목표 | 판정 |",
        "|---|---|---|---|",
    ]
    for label, key, op, target, judge_mode, only_lang in TARGETS:
        if only_lang and only_lang != args.lang:
            continue
        value = overall.get(key)
        pct = key not in ("hallucinations", "rtf_mean", "after_end_p90")
        if judge_mode != "any" and judge_mode != mode:
            verdict = f"({judge_mode} 모드에서 판정)"
        elif value is None:
            verdict = "-"
        else:
            passed = value <= target if op == "<=" else value >= target
            verdict = "✅ 통과" if passed else "❌ 미달"
        target_text = f"{op} {target * 100:.0f}%" if pct else f"{op} {target}"
        lines.append(f"| {label} | {fmt(value, pct)} | {target_text} | {verdict} |")

    lines += [
        "",
        "## 전체 지표",
        "",
        f"- CER {fmt(overall.get('cer'), True)} · WER {fmt(overall.get('wer'), True)} · "
        f"문장 오류율 {fmt(overall.get('ser'), True)}",
        f"- 숫자 문장 제외: CER {fmt(overall.get('cer_non_number'), True)} · WER {fmt(overall.get('wer_non_number'), True)}",
        f"- 핵심어 재현율 {fmt(overall.get('keyword_recall'), True)} · 빈 결과율 {fmt(overall.get('empty_rate'), True)} · "
        f"파일당 발화 수 {fmt(overall.get('utterances_per_file'))}",
        f"- RTF 평균 {fmt(overall.get('rtf_mean'))} · 종료 후 지연 평균 {fmt(overall.get('after_end_mean'))}s / "
        f"p90 {fmt(overall.get('after_end_p90'))}s · 첫 자막 평균 {fmt(overall.get('first_partial_mean'))}s",
        "",
    ]
    lines += group_table(rows, "speaker", "화자별")
    lines += group_table(rows, "duration_class", "길이별 (실제 음성 길이 기준)")
    lines += group_table(rows, "category", "문장 유형별")
    lines += group_table(rows, "number", "숫자 문장 여부 (y=숫자 포함)")

    worst = sorted((r for r in rows if not r["error"]),
                   key=lambda r: r["char_edits"] / max(1, r["char_len"]), reverse=True)[:10]
    lines += ["## 오류가 큰 문장 10개", "", "| 파일 | 정답 | 인식 결과 | CER | 놓친 핵심어 |", "|---|---|---|---|---|"]
    for r in worst:
        lines.append(f"| {r['speaker']}/{r['id']} | {r['ref_used']} | {r['hyp'] or '(빈 결과)'} | "
                     f"{fmt(r['char_edits'] / max(1, r['char_len']), True)} | {r['kw_missed'] or '-'} |")

    if noise_rows:
        lines += ["", "## 무음·잡음 파일 (발화가 나오면 환각)", "", "| 파일 | 나온 발화 |", "|---|---|"]
        for r in noise_rows:
            lines.append(f"| {r['file']} | {' / '.join(r['texts']) or '(없음)'} |")

    errors = [r for r in rows if r["error"]]
    if errors:
        lines += ["", "## 실행 오류", ""] + [f"- {r['speaker']}/{r['id']}: {r['error']}" for r in errors]

    text = "\n".join(lines) + "\n"
    (out_dir / "summary.md").write_text(text, encoding="utf-8")
    return text


# ---------------------------------------------------------------- 실행

def main() -> None:
    parser = argparse.ArgumentParser(description="STT 성능 평가")
    parser.add_argument("--lang", default="ko", choices=["ko", "en"])
    parser.add_argument("--engine", default="twopass", help="twopass | mock | 모듈경로:클래스이름")
    parser.add_argument("--speakers", nargs="*", help="평가할 화자 폴더 (기본: 전부)")
    parser.add_argument("--realtime", action="store_true", help="실제 말하는 속도로 흘려 넣기 (지연 측정용)")
    parser.add_argument("--block-ms", type=int, default=30)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--limit", type=int, help="화자마다 앞의 N개 파일만 (빠른 확인용)")
    parser.add_argument("--no-noise", action="store_true", help="무음·잡음 환각 테스트 생략")
    parser.add_argument("--set", nargs="*", default=[], help="twopass 설정 덮어쓰기, 예: --set vad_threshold=0.3")
    parser.add_argument("--tag", default="", help="보고서 폴더 이름에 붙일 메모 (예: vad035)")
    args = parser.parse_args()

    sentences = load_sentences(args.lang)
    data_dir = ROOT / "data" / args.lang
    speakers = args.speakers or sorted(p.name for p in data_dir.iterdir() if p.is_dir())
    if not speakers:
        raise SystemExit(f"녹음 폴더가 없습니다: {data_dir}\\<화자>\\{args.lang}01.wav 형식으로 넣어 주세요")

    partial = PartialTimer()
    engine = create_engine(args.engine, args.threads, partial, args.set)
    t0 = time.perf_counter()
    if hasattr(engine, "load"):
        engine.load(args.lang)
    load_s = time.perf_counter() - t0
    print(f"엔진 {args.engine} · 로딩 {load_s:.2f}s · 화자 {speakers}")

    rows: list[dict] = []
    peak_rss = rss_mb()
    for speaker in speakers:
        files = sorted((data_dir / speaker).glob("*.wav"))[: args.limit]
        for wav in files:
            sid = wav.stem
            if sid not in sentences:
                print(f"  건너뜀 (sentences.tsv에 없음): {speaker}/{wav.name}")
                continue
            s = sentences[sid]
            pcm, duration = load_pcm16(wav)
            row = {"speaker": speaker, "id": sid, "duration": round(duration, 2),
                   "duration_class": duration_class(duration), "category": s["category"],
                   "number": s["number"], "error": ""}
            try:
                out = run_one(engine, args.lang, pcm, args.block_ms, args.realtime, partial)
                hyp = " ".join(out["texts"]).strip()
                sc = score(args.lang, s["refs"], hyp)
                hits, missed = keyword_hits(args.lang, s["keyword_list"], hyp)
                row.update(sc, hyp=hyp, n_utt=len(out["texts"]), kw_hits=hits, kw_total=len(s["keyword_list"]),
                           kw_missed=";".join(missed), after_end=round(out["after_end"], 3),
                           total=round(out["total"], 3), rtf=round(out["total"] / max(duration, 1e-6), 3),
                           first_partial=round(out["first_partial"], 3) if out["first_partial"] is not None else None)
                print(f"  {speaker}/{sid}  CER {sc['char_edits'] / max(1, sc['char_len']) * 100:5.1f}%  "
                      f"지연 {row['after_end']:.2f}s  {hyp}")
            except Exception as e:  # 한 파일이 실패해도 나머지는 계속
                row.update(error=str(e), hyp="", n_utt=0)
                print(f"  {speaker}/{sid}  오류: {e}")
                try:
                    engine.stop()
                except Exception:
                    pass
            rows.append(row)
            if (m := rss_mb()) and (peak_rss is None or m > peak_rss):
                peak_rss = m

    noise_rows = []
    if not args.no_noise and NOISE_DIR.is_dir():
        for wav in sorted(NOISE_DIR.glob("*.wav")):
            pcm, _ = load_pcm16(wav)
            try:
                out = run_one(engine, args.lang, pcm, args.block_ms, False, partial)
                noise_rows.append({"file": wav.name, "texts": out["texts"], "n_utt": len(out["texts"])})
            except Exception as e:
                noise_rows.append({"file": wav.name, "texts": [f"오류: {e}"], "n_utt": 0})

    tag = f"_{args.tag}" if args.tag else ""
    out_dir = ROOT / "reports" / f"{datetime.datetime.now():%Y%m%d-%H%M}_{args.engine.replace(':', '-')}_{args.lang}{tag}"
    out_dir.mkdir(parents=True, exist_ok=True)
    fields = ["speaker", "id", "duration", "duration_class", "category", "number", "ref_used", "hyp", "char_edits",
              "char_len", "word_edits", "word_len", "exact", "kw_hits", "kw_total", "kw_missed", "n_utt",
              "after_end", "total", "rtf", "first_partial", "error"]
    with open(out_dir / "results.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print("\n" + write_report(out_dir, args, rows, noise_rows, load_s, peak_rss))
    print(f"보고서: {out_dir}")


if __name__ == "__main__":
    main()
