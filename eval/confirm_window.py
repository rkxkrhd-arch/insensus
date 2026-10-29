#!/usr/bin/env python3
"""발화 확인 창(D-98) 시간 모델. 후보마다 말 끝 → 첫 음성을 MT 실측(reports/mt-*.json)으로 계산한다.

H = 발행 → 듣는 단말 첫 소리 준비. 확인 창 W 가 H 보다 짧으면 재생 보류는 공짜다.
사용: python eval/confirm_window.py [--mt mt-….json] [--windows 1 1.5 2] [--tts 1.5]
"""
import argparse, datetime, importlib.util, json, pathlib, sys

from run_mt_eval import git_sha, pct, sh

HERE = pathlib.Path(__file__).resolve().parent
CLAUSES = HERE.parent / "ai" / "src" / "interp" / "tts" / "clauses.py"

VAD_WAIT_S = 0.5
ASR_FINAL_S = 0.4
NET_S = 0.0             # ⚠️ MQTT 전달은 안 쟀다
TTS_CLAUSE_S = [1.0, 2.0]
MT_CANCEL_S = 0.7
TARGET_S = 2.0          # D-49
E2E_MEASURED_S = 6.0
WINDOWS = [0.5, 1.0, 1.5, 2.0, 3.0]
T_TEXT = VAD_WAIT_S + ASR_FINAL_S   # 말 끝 → 말한 단말에 글자. 확인 창이 열리는 때

CANDIDATES = [  # (키, 이름, (W, H) → 말 끝 → 첫 음성)
    ("none", "확인 없음", lambda w, h: T_TEXT + h),
    ("before", "보내기 전 확인 (고정 창)", lambda w, h: T_TEXT + w + h),
    ("hold", "임시 발행 + 재생 보류", lambda w, h: T_TEXT + max(w, h)),
]


def load_split_clauses():
    """TTS 래퍼의 구 나누기. interp.tts 를 import 하면 엔진 factory 까지 불러와서 파일만 읽는다."""
    spec = importlib.util.spec_from_file_location("clauses", CLAUSES)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod.split_clauses


def mt_first_clause(row, split):
    """번역 시작 → 첫 구가 TTS 로 넘어가는 때. 반환: (초, 첫 구 글자 수, 전체 글자 수)
    조각 시각이 보고서에 없어서 첫 조각 뒤로 글자가 고르게 나왔다고 보고 비례로 나눈다."""
    hyp = " ".join(row["hyp"].split())
    clauses = split(hyp)
    if len(clauses) < 2:
        return row["total_s"], len(hyp), len(hyp)
    need = min(len(hyp), len(clauses[0]) + 2)  # 첫 구 + 공백 + 다음 구 첫 글자
    return row["ttft_s"] + need / len(hyp) * (row["total_s"] - row["ttft_s"]), len(clauses[0]), len(hyp)


def latest_mt_report():
    found = sorted(p for p in (HERE / "reports").glob("mt-*.json") if not p.stem.endswith("-dry"))
    if not found:
        sys.exit("reports/ 에 mt-*.json 이 없다. --mt 로 준다")
    return found[-1]


def main():
    ap = argparse.ArgumentParser(description="발화 확인 창 시간 모델 (D-98)")
    ap.add_argument("--mt", help="MT 평가 보고서 JSON. 안 주면 reports/ 의 최신 mt-*.json (dry 제외)")
    ap.add_argument("--windows", type=float, nargs="+", default=WINDOWS, help="확인 창 길이 W (초)")
    ap.add_argument("--tts", type=float, nargs="+", default=TTS_CLAUSE_S, help="구 하나 합성 (초). 값마다 열 하나")
    ap.add_argument("--out", default=str(HERE / "reports"))
    a = ap.parse_args()

    mt_path = pathlib.Path(a.mt) if a.mt else latest_mt_report()
    mt = json.loads(mt_path.read_text(encoding="utf-8"))
    if mt.get("dry_run"):
        sys.exit(f"{mt_path.name} 은 dry-run 보고서다. 시간 값이 의미 없다")
    split = load_split_clauses()

    rows = []
    for r in mt["rows"]:
        if r["error"] or r["ttft_s"] is None or r["total_s"] is None: continue
        first, c1, n = mt_first_clause(r, split)
        rows.append({"id": r["id"], "dir": r["dir"], "run": r["run"], "ttft_s": r["ttft_s"], "total_s": r["total_s"],
                     "first_clause_chars": c1, "chars": n, "mt_first_clause_s": round(first, 3),
                     "hidden_s": {f"{t:g}": round(NET_S + first + t, 3) for t in a.tts}})
    if not rows:
        sys.exit(f"{mt_path.name} 에 쓸 수 있는 문장이 없다")

    scen =[(f"now-tts{t:g}", f"지금 Pi · 구 합성 {t:g}초", [r["hidden_s"][f"{t:g}"] for r in rows]) for t in a.tts]
    scen.append(("target", f"목표 {TARGET_S:g}초 파이프라인", [round(TARGET_S - T_TEXT, 3)]))

    hidden = {k: {"min": min(hs), "p10": pct(hs, 10), "p50": pct(hs, 50), "p90": pct(hs, 90)} for k, _, hs in scen}
    latency = []
    for key, name, f in CANDIDATES:
        for w in ([None] if key == "none" else a.windows):
            cells = {}
            for k, _, hs in scen:
                xs = [f(w or 0.0, h) for h in hs]
                cells[k] = {"p50": pct(xs, 50), "p90": pct(xs, 90)}
            latency.append({"candidate": key, "name": name, "window_s": w, "first_audio_s": cells})
    late = []
    for w in a.windows:
        cells = {}
        for k, _, hs in scen:
            over = [w - h for h in hs if w > h]
            cells[k] = {"share": round(len(over) / len(hs), 3), "max_s": round(max(over), 3) if over else 0.0}
        late.append({"window_s": w, "late": cells})
    fix = {k: round(T_TEXT + MT_CANCEL_S + hidden[k]["p50"], 3) for k, _, _ in scen}  # 정정한 글의 첫 음성 = 말 끝 + 정정 시간 + 이 값

    now = datetime.datetime.now()
    env = {"git": git_sha(), "branch": sh("git rev-parse --abbrev-ref HEAD")}
    stamp = f"{now:%Y%m%d-%H%M}-{env['git']}"
    inputs = {"vad_wait_s": VAD_WAIT_S, "asr_final_s": ASR_FINAL_S, "t_text_s": T_TEXT, "net_s": NET_S, "tts_clause_s": a.tts,
              "mt_cancel_s": MT_CANCEL_S, "target_s": TARGET_S, "e2e_measured_s": E2E_MEASURED_S, "windows_s": a.windows}
    result = {"stamp": stamp, "time": now.isoformat(timespec="seconds"), "env": env, "mt_report": mt_path.name,
              "mt_env": mt.get("env", {}), "inputs": inputs, "scenarios": {k: name for k, name, _ in scen},
              "hidden_s": hidden, "first_audio": latency, "late_cancel": late, "fix_offset_s": fix, "rows": rows}
    outdir = pathlib.Path(a.out); outdir.mkdir(parents=True, exist_ok=True)
    (outdir / f"confirm-{stamp}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    s2 = lambda x: f"{x:.2f}"
    keys = [k for k, _, _ in scen]; names = [name for _, name, _ in scen]
    head = lambda first: [f"| {first} | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    mt_label = mt.get("env", {}).get("label") or mt.get("env", {}).get("host", "")
    md = [f"# 발화 확인 창 시간 모델 — {stamp}", "",
          "| 항목 | 값 |", "|---|---|",
          f"| 일시 | {result['time']} |", f"| 커밋 / 브랜치 | `{env['git']}` / {env['branch']} |",
          f"| MT 실측 | `{mt_path.name}` ({mt_label}, {len(rows)}문장) |",
          f"| 생성 | `eval/confirm_window.py` |", "",
          "## 입력 값", "", "| 값 | 초 | 출처 |", "|---|---|---|",
          f"| 문장 끝 판정 대기 | {VAD_WAIT_S:g} | `ai/config/default.yaml:20` |",
          f"| 말 끝 → 확정 문장 | {ASR_FINAL_S:g} | `ai/README.md:75` (Pi 5, 0.25~0.4의 윗값) |",
          f"| **말 끝 → 말한 단말에 글자 (T_TEXT)** | **{T_TEXT:g}** | 위 둘의 합. 확인 창이 여기서 열린다 |",
          f"| MQTT 전달 | {NET_S:g} | ⚠️ 안 쟀다 |",
          f"| 번역 첫 구까지 | 문장별 | `{mt_path.name}` 의 TTFT·완료를 글자 수 비례로 나눔 |",
          f"| 구 하나 합성 | {' / '.join(f'{t:g}' for t in a.tts)} | `ai/README.md:77` (Pi 5, 1~2초) |",
          f"| 번역 취소가 멎기까지 | ≤ {MT_CANCEL_S:g} | `ai/docs/model-wrapper-v2.md:505` |",
          f"| 목표 말 끝 → 첫 음성 P50 | {TARGET_S:g} | Jira S15P31E111-110 배경 (D-49) |", "",
          "## 1. 숨길 수 있는 시간 H (발행 → 듣는 단말 첫 소리 준비)", "",
          "확인 창 W 가 H 보다 짧으면 「임시 발행 + 재생 보류」의 추가 지연은 0 이다.", ""]
    md += head("")
    for q in ("min", "p10", "p50", "p90"):
        md.append(f"| {q} | " + " | ".join(s2(hidden[k][q]) for k in keys) + " |")
    none_p50 = [s2(T_TEXT + hidden[k]["p50"]) for k in keys[:-1]]
    md += ["", f"검산: 확인 없음의 말 끝 → 첫 음성 p50 = {' ~ '.join(none_p50)}초. 실측은 약 {E2E_MEASURED_S:g}초 (`ai/README.md:78`).",
           f"목표 열은 말 끝 → 첫 음성이 {TARGET_S:g}초가 되도록 빨라진 뒤를 가정한다: H = {TARGET_S:g} − {T_TEXT:g}.", "",
           "## 2. 후보별 말 끝 → 첫 음성 (초, p50 / p90)", ""]
    md += head("후보 · W")
    for L in latency:
        w = "" if L["window_s"] is None else f" · W {L['window_s']:g}"
        md.append(f"| {L['name']}{w} | " + " | ".join(f"{s2(L['first_audio_s'][k]['p50'])} / {s2(L['first_audio_s'][k]['p90'])}" for k in keys) + " |")
    md += ["", "「임시 발행, 보류 없음」은 지연이 「확인 없음」과 같다. 대가는 아래 3절이다.", "",
           "## 3. 보류 없이 보낼 때: 취소해도 앞부분이 들리는 문장", "",
           "W 가 H 보다 길면, 창이 닫히기 전에 듣는 단말에서 소리가 나기 시작한다. 그 사이 취소하면 앞부분이 이미 들렸다.", ""]
    md += head("W")
    for L in late:
        md.append(f"| {L['window_s']:g} | " + " | ".join(f"{L['late'][k]['share'] * 100:.0f}% · 최대 {s2(L['late'][k]['max_s'])}초" for k in keys) + " |")
    md += ["", "## 4. 창 안에서 정정하면", "",
           f"정정한 글은 처음부터 다시 번역한다. 앞 번역을 멈추는 데 ≤ {MT_CANCEL_S:g}초가 붙는다.", "",
           "정정한 글의 첫 음성 = 말 끝 + 정정에 걸린 시간 + 아래 값 (H 는 p50)", ""]
    md += head("") + ["| 더하는 값 | " + " | ".join(s2(fix[k]) for k in keys) + " |"]
    md += ["", "## 문장별", "",
           "| id | 방향 | TTFT | 완료 | 첫 구 / 전체 글자 | 번역 첫 구까지 | H (" + " / ".join(f"구 합성 {t:g}" for t in a.tts) + ") |",
           "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['id']}{'' if mt.get('runs', 1) == 1 else '/' + str(r['run'])} | {r['dir']} | {r['ttft_s']} | {r['total_s']} | "
                  f"{r['first_clause_chars']} / {r['chars']} | {s2(r['mt_first_clause_s'])} | " + " / ".join(s2(v) for v in r["hidden_s"].values()) + " |")
    md_path = outdir / f"confirm-{stamp}.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"→ {md_path}\n→ {outdir / ('confirm-' + stamp + '.json')}", file=sys.stderr)
    print(json.dumps(hidden, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    sys.exit(main())
