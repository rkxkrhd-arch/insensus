# compare.py: 두 실측의 구간 표를 나란히 놓는다. 예: -141(Gemma) 과 -157(quickmt) (S15P31E111-157)
#
# 돌려 보기 (backend/ 에서)
#   python -m tools.e2e_demo.compare <앞 report 폴더> <뒤 report 폴더> --names "Gemma(-141)" "quickmt(-157)" \
#       [--clean] [--out 파일]
#   report 폴더 = report.py --out 이 쓴 폴더 (rows.jsonl, counts.json)
#   이름을 - 로 시작하게 쓰지 않는다 ("-157" 은 argparse 가 선택지로 읽는다)
#
# ⚠️ 두 폴더를 같은 report.py 로 만든다. 옛 rows.jsonl 에는 뒤에 더한 칸(total_end)이 없어 그 줄이 "-" 가 된다.
#    옛 원본 로그로 report.py 를 다시 돌려 새 폴더를 만든 뒤 놓는다.
# 차이 = 뒤 중앙값 − 앞 중앙값 (음수면 뒤가 빠르다). --clean 이면 Wi-Fi 끊김에 걸친 발화를 양쪽에서 뺀다.
# 표준 라이브러리만 쓴다 (report.py 와 같다).

import argparse
import json
import sys
from pathlib import Path

from tools.e2e_demo import report
from tools.e2e_demo.report import _fmt, stats

COUNT_KEYS = (("turns", "발언"), ("sent", "보냄"), ("received", "받음"), ("lost", "잃음"), ("duplicate", "겹침"),
              ("dropped", "버림"), ("played", "재생"), ("failed", "실패"))
# 문장별로 놓는 구간 (나뉜 발언은 마지막 문장만 값이 있다)
SENTENCE_KEYS = ("total_ntp", "total_end")


def load_dir(path):
    """(rows, counts). counts.json 이 없으면 {}."""
    path = Path(path)
    rows = [json.loads(x) for x in (path / "rows.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    counts = path / "counts.json"
    return rows, json.loads(counts.read_text(encoding="utf-8")) if counts.exists() else {}


def _diff(a, b, digits):
    return "-" if a is None or b is None else f"{b - a:+.{digits}f}"


def _cells(rows, key, digits):
    n, med, lo, hi = stats(r.get(key) for r in rows)
    return med, [_fmt(med, digits), f"{_fmt(lo, digits)} ~ {_fmt(hi, digits)}", str(n)]


def table(before, after, names, clean=False):
    """before·after = (rows, counts). 마크다운: 실측별 센 값, 구간 표, 문장별 표."""
    runs = []
    for (rows, counts), name in zip((before, after), names):
        hit = sum(1 for r in rows if r.get("wifi"))
        runs.append(([r for r in rows if not r.get("wifi")] if clean else rows, counts, name, hit))
    out = []
    for _, counts, name, hit in runs:
        out.append(f"- {name}: " + " · ".join(f"{label} {counts.get(key, '-')}" for key, label in COUNT_KEYS)
                   + f" · Wi-Fi 끊김에 걸친 발화 {hit}" + (" (뺌)" if clean and hit else ""))
    a, b = names
    out += ["", f"| 구간 | 설명 | {a} 중앙값 | {a} 범위 | {a} n | {b} 중앙값 | {b} 범위 | {b} n | 차이 ({b} − {a}) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for keys, digits in ((report.SEGMENTS, 0), (report.AUDIO, 2)):
        for key, label in keys:
            med_a, cells_a = _cells(runs[0][0], key, digits)
            med_b, cells_b = _cells(runs[1][0], key, digits)
            out.append(f"| {key} | {label} | " + " | ".join(cells_a + cells_b) + f" | {_diff(med_a, med_b, digits)} |")

    out += ["", "| 문장 | " + " | ".join(f"{k} {a} | n | {k} {b} | n | 차이" for k in SENTENCE_KEYS) + " |",
            "|---|" + "---:|" * 5 * len(SENTENCE_KEYS)]
    wavs = list(dict.fromkeys(r["wav"] for rows, *_ in runs for r in rows if r.get("last")))
    for wav in wavs:
        cells = []
        for key in SENTENCE_KEYS:
            meds = []
            for rows, *_ in runs:
                n, med, _, _ = stats(r.get(key) for r in rows if r.get("last") and r["wav"] == wav)
                meds.append(med)
                cells += [_fmt(med), str(n)]
            cells.append(_diff(*meds, 0))
        out.append(f"| {wav} | " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="e2e_demo report 폴더 둘 → 나란히 놓은 표")
    p.add_argument("before", help="앞 실측의 report 폴더 (rows.jsonl, counts.json)")
    p.add_argument("after", help="뒤 실측의 report 폴더")
    p.add_argument("--names", nargs=2, default=("앞", "뒤"), metavar=("앞", "뒤"), help="표 머리에 쓸 이름")
    p.add_argument("--clean", action="store_true", help="Wi-Fi 끊김에 걸친 발화를 뺀다")
    p.add_argument("--out", help="표를 이 파일에도 쓴다")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    md = table(load_dir(args.before), load_dir(args.after), args.names, args.clean)
    sys.stdout.write(md)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
