#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""S15P31E111-183: 최종 회차 로그로 도구를 시험한다. 결과는 runs-final/analysis.json.

  skew     진짜 로그의 wall_ms 를 단말별로 밀어 시계 어긋남을 넣는다. total 은 그대로고 total_raw 만 움직여야 한다
  removal  줄을 무작위로 지운다. 도구가 적은 잃은 줄이 지운 줄과 같아야 한다
  onoff    --log 켜고 끈 CPU 시간
  text     원문 문장을 로그에서 찾는다

쓰기: analyze.py <runs-final 폴더> <backend 폴더>
"""
import json
import random
import statistics
import sys
from pathlib import Path

final, backend = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(backend))
from tools.utt_trace import lines as lines_mod  # noqa: E402
from tools.utt_trace import report, rows  # noqa: E402

DEVICES = ("ssafy-01", "ssafy-02", "ssafy-03")
main_paths = [final / "main" / f"{d}.jsonl" for d in DEVICES]
loaded = lines_mod.load(main_paths)
base = rows.build(loaded.lines)
out = {"main": {**base.counts, "bad": loaded.bad, "duplicates": loaded.duplicates}}


def seg(trace, key):
    return report.summary(r[key] for r in trace.rows)


out["main_segments"] = {k: seg(base, k) for k, _, _ in report.SEGMENTS}

# ---- 시계 어긋남 ----
SKEW = {"ssafy-01": -300, "ssafy-02": 0, "ssafy-03": 5000}
skewed = [{**x, "wall_ms": x["wall_ms"] + SKEW[x["device"]]} for x in loaded.lines]
trace = rows.build(skewed)
out["skew"] = {
    "skew_ms": SKEW,
    "pairs": trace.clocks.pairs,
    "total_before": seg(base, "total"),
    "total_after": seg(trace, "total"),
    "total_raw_before": seg(base, "total_raw"),
    "total_raw_after": seg(trace, "total_raw"),
    "row_total_max_diff_ms": max(abs(a["total"] - b["total"]) for a, b in zip(base.rows, trace.rows)),
    "sim": "진짜 로그에 값을 더한 모의다. 단말 시계를 실제로 바꾼 것이 아니다",
}

# ---- 줄 지우기 ----
EXPECTED = {"speech_end", "asr_done", "mqtt_recv", "play_cmd", "mt_start", "mt_first_fragment", "mt_done", "tts_first_in",
            "tts_first_audio", "play_start", "play_done"}
random.seed(183)


def key_utt_of_speaker(line, by_local):
    return by_local.get((line["device"], line["local_id"]))


by_local = {(x["device"], x["local_id"]): x["utt"] for x in loaded.lines if x["stage"] == "mqtt_pub"}
candidates = [x for x in loaded.lines if x["stage"] in EXPECTED]
removal_runs = []
for n in (1, 5, 30, 100):
    gone = random.sample(candidates, n)
    gone_ids = {id(x) for x in gone}
    kept = [x for x in loaded.lines if id(x) not in gone_ids]
    trace = rows.build(kept)
    want = set()
    for x in gone:
        utt = x["utt"] or key_utt_of_speaker(x, by_local)
        want.add((utt, f"{x['device']}:{x['stage']}"))
    got = {(r["utt"], m) for r in trace.rows for m in r["missing"]}
    removal_runs.append({"removed": n, "reported": len(got), "not_reported": len(want - got), "false_alarm": len(got - want),
                         "rows_ok": trace.counts["complete"], "rows": trace.counts["rows"]})
out["removal"] = removal_runs

# ---- 켜고 끈 차이 ----
onoff = {}
for label in ("off", "on"):
    runs = []
    for i in (1, 2, 3):
        summary = json.loads((final / f"{label}-{i}" / "summary.json").read_text(encoding="utf-8"))
        runs.append({"seconds": summary["seconds"], "cpu_s": summary["cpu_s"], "cpu_total_s": round(sum(summary["cpu_s"].values()), 2),
                     "stops": {k: v["stop_s"] for k, v in summary["stops"].items()},
                     "lines": sum(1 for d in DEVICES for x in (final / f"{label}-{i}" / f"{d}.jsonl").read_text(encoding="utf-8").splitlines())})
    onoff[label] = {"runs": runs, "cpu_total_mean_s": round(statistics.fmean(r["cpu_total_s"] for r in runs), 3),
                    "cpu_total_range_s": [min(r["cpu_total_s"] for r in runs), max(r["cpu_total_s"] for r in runs)]}
off_mean, on_mean = onoff["off"]["cpu_total_mean_s"], onoff["on"]["cpu_total_mean_s"]
seconds = statistics.fmean(r["seconds"] for r in onoff["on"]["runs"])
onoff["diff_s_per_run"] = round(on_mean - off_mean, 3)
onoff["diff_pct_of_one_core_per_device"] = round((on_mean - off_mean) / 3 / seconds * 100, 3)
out["onoff"] = onoff

# ---- 원문 ----
WORDS = ("잠깐", "안전모", "다친", "Please", "hard hat", "anyone")


def count(folder):
    found = {}
    for path in sorted(folder.iterdir()):
        if path.suffix in (".jsonl", ".err"):
            text = path.read_text(encoding="utf-8")
            found[path.name] = sum(text.count(w) for w in WORDS)
    return found


out["text"] = {"main": count(final / "main"), "on-1": count(final / "on-1"), "log-text": count(final / "log-text")}

(final / "analysis.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(json.dumps({k: out[k] for k in ("skew", "removal", "text")}, ensure_ascii=False, indent=0)[:2400])
print(json.dumps({k: onoff[k] for k in ("diff_s_per_run", "diff_pct_of_one_core_per_device")}), onoff["off"]["cpu_total_range_s"], onoff["on"]["cpu_total_range_s"])
