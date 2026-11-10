# report.py: 발화 행 · 명령 행 → p50·p95 표 (S15P31E111-183)
#
# 돌려 보기 (backend/ 에서)
#   python -m tools.utt_trace.report <로그 파일 …> [--session s-…] [--out 폴더]
#   --out 이 있으면 그 폴더에 table.md · rows.jsonl · commands.jsonl · counts.json 을 쓴다
#
# p50·p95 는 nearest-rank 다 (값 사이를 보간하지 않는다). 표본이 적으면 p95 는 최댓값과 같다. n 을 같이 본다.

import argparse
import json
import math
import sys
from pathlib import Path

from tools.utt_trace import lines as lines_mod
from tools.utt_trace import rows as rows_mod

SAME, CROSS, MIXED = "같은 단말", "단말 사이", "섞임"

# (칸, 시계, 설명). 값은 ms 다
SEGMENTS = (
    ("stt", SAME, "말 끝 → STT 결과 (VAD 무음 대기 포함)"),
    ("pub", SAME, "STT 결과 → MQTT 발행"),
    ("net", CROSS, "발행 → 받음 (시계 차 보정)"),
    ("net_raw", CROSS, "발행 → 받음 (벽시계 그대로)"),
    ("to_b", SAME, "받음 → 재생 지시"),
    ("wait", SAME, "재생 지시 → 재생 스레드 시작 (앞 발화 대기)"),
    ("mt_first", SAME, "MT 시작 → 첫 조각"),
    ("mt_clause", SAME, "MT 시작 → 첫 구를 TTS 에"),
    ("tts_first", SAME, "첫 구 → TTS 첫 조각"),
    ("hold", SAME, "TTS 첫 조각 → 장치로 첫 샘플 (쌓기 + 앞 발화의 남은 소리)"),
    ("listen", SAME, "받음 → 장치로 첫 샘플"),
    ("audio", SAME, "첫 샘플 → 마지막 샘플"),
    ("caption", SAME, "재생 지시 → 화면이 자막 받음"),
    ("to_tts", MIXED, "말 끝 → TTS 첫 조각 (시계 차 보정)"),
    ("total", MIXED, "말 끝 → 장치로 첫 샘플 (시계 차 보정). 주 지표"),
    ("total_raw", CROSS, "말 끝 → 장치로 첫 샘플 (벽시계 그대로)"),
)
COMMAND_SEGMENTS = (
    ("ws_up", SAME, "화면 앱 보냄 → B 받음"),
    ("judge", SAME, "B 받음 → floor_state 발행"),
    ("floor_net", CROSS, "floor_state 발행 → 대상 단말 받음 (시계 차 보정)"),
    ("to_mic", SAME, "대상 단말 받음 → 마이크 열림"),
    ("cmd_total", MIXED, "화면 앱 보냄 → 마이크 열림"),
)


def percentile(values, p):
    """nearest-rank. values 는 비어 있지 않아야 한다."""
    ordered = sorted(values)
    return ordered[max(1, math.ceil(p / 100 * len(ordered))) - 1]


def summary(values):
    got = [v for v in values if v is not None]
    if not got:
        return {"n": 0, "p50": None, "p95": None, "min": None, "max": None}
    return {"n": len(got), "p50": percentile(got, 50), "p95": percentile(got, 95), "min": min(got), "max": max(got)}


def _fmt(value):
    return "-" if value is None else str(round(value))  # f"{-0.2:.0f}" 은 "-0" 이다


def _segment_table(items, segments):
    out = ["| 구간 | 시계 | 설명 | p50 | p95 | 최소 ~ 최대 | n |", "|---|---|---|---:|---:|---:|---:|"]
    for key, clock_kind, label in segments:
        s = summary(item.get(key) for item in items)
        out.append(f"| {key} | {clock_kind} | {label} | {_fmt(s['p50'])} | {_fmt(s['p95'])} | "
                   f"{_fmt(s['min'])} ~ {_fmt(s['max'])} | {s['n']} |")
    return out


def _by_translation(rows):
    """주 지표는 옮기는 발화와 그대로 트는 발화가 다른 값이다. 나눠서 본다."""
    out = ["| 말 끝 → 첫 샘플 | p50 | p95 | 최소 ~ 최대 | n |", "|---|---:|---:|---:|---:|"]
    for label, flag in (("옮김", True), ("그대로", False)):
        s = summary(r["total"] for r in rows if r["translate"] is flag)
        out.append(f"| {label} | {_fmt(s['p50'])} | {_fmt(s['p95'])} | {_fmt(s['min'])} ~ {_fmt(s['max'])} | {s['n']} |")
    return out


def _clock_section(trace):
    devices = trace.counts["devices"]
    out = ["## 시계 차", ""]
    if trace.clocks.pairs:
        out += ["추정값이다. `왕복/2` 가 오차 상한이다 (tools/utt_trace/clock.py).", "",
                "| 단말 A | 단말 B | B − A (ms) | 왕복/2 (ms) | 표본 A→B | 표본 B→A |", "|---|---|---:|---:|---:|---:|"]
        out += [f"| {p['a']} | {p['b']} | {p['offset_ms']:.0f} | {p['half_rtt_ms']:.0f} | {p['n_ab']} | {p['n_ba']} |"
                for p in trace.clocks.pairs]
    unknown = [d for d in devices[1:] if trace.clocks.offset(devices[0], d) is None]
    if unknown or (len(devices) > 1 and not trace.clocks.pairs):
        out += ["", f"⚠️ 시계 차를 못 쟀다: {devices[0]} 기준 {', '.join(unknown)}. 두 쪽 방향의 줄이 있어야 잰다. "
                "그 행의 `net`·`total` 은 비어 있다. `total_raw` 는 벽시계를 그대로 뺀 값이다."]
    return out + [""]


def _utterance_table(rows):
    out = ["| 발화 | 듣는 단말 | 상태 | stt | net | listen | total | total_raw | 끊김 | 잃은 줄 |",
           "|---|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        cells = (_fmt(r[k]) for k in ("stt", "net", "listen", "total", "total_raw"))
        starved = "-" if r["starved"] is None else r["starved"]
        out.append(f"| {r['utt']} | {r['listener'] or '-'} | {r['status']} | " + " | ".join(cells)
                   + f" | {starved} | {', '.join(r['missing']) or '-'} |")
    return out


def _command_table(commands):
    out = ["| 단말 | cmd_id | 명령 | 대상 | 결과 | ws_up | judge | floor_net | to_mic | 합 | 잃은 줄 |",
           "|---|---|---|---|---|---:|---:|---:|---:|---:|---|"]
    for c in commands:
        result = c["dropped"] or ("받음" if c["accepted"] else c["reason"] or "-")
        cells = (_fmt(c[k]) for k in ("ws_up", "judge", "floor_net", "to_mic", "cmd_total"))
        out.append(f"| {c['device']} | {c['cmd_id']} | {c['kind']} | {c['target'] or '-'} | {result} | " + " | ".join(cells)
                   + f" | {', '.join(c['missing']) or '-'} |")
    return out


def markdown(trace):
    c = trace.counts
    out = [
        "# 발화 추적", "",
        f"단말 {len(c['devices'])}대 · 세션 {len(c['sessions'])}개 · 줄 {c['lines']} · 발화 {c['utterances']} · "
        f"듣는 단말별 행 {c['rows']} · 다 있는 행 {c['complete']} · 잃은 줄이 있는 행 {c['rows_with_missing']} · "
        f"안 보낸 문장 {c['sentences_unsent']}", "",
        f"못 읽은 줄 {c.get('bad_lines', 0)} · 겹친 줄 {c.get('duplicate_lines', 0)} · 계측 줄 아닌 줄 {c.get('other_lines', 0)}", "",
        "## 구간 (ms)", "",
    ]
    out += _segment_table(trace.rows, SEGMENTS) + [""] + _by_translation(trace.rows) + [""]
    out += _clock_section(trace)
    out += ["## 잃은 줄", ""]
    if c["lines_missing"]:
        out += ["| 줄 | 잃은 수 |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in sorted(c["lines_missing"].items())]
        out += ["", "행은 아래 발화 표의 `잃은 줄` 칸에 있다."]
    else:
        out += ["없다."]
    if c["not_played"]:
        out += ["", "재생하지 않은 발화: " + ", ".join(f"{k} {v}개" for k, v in sorted(c["not_played"].items()))]
    if trace.commands:
        out += ["", "## 명령 (ms)", ""] + _segment_table(trace.commands, COMMAND_SEGMENTS) + [""] + _command_table(trace.commands)
    out += ["", "## 발화별", ""] + _utterance_table(trace.rows)
    return "\n".join(out) + "\n"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="여러 단말의 계측 로그 → 발화별 구간 표")
    p.add_argument("logs", nargs="+", help="단말마다 로그 파일. journalctl 출력·운반기 파일도 된다")
    p.add_argument("--session", help="이 세션만. 없으면 전부")
    p.add_argument("--out", help="table.md · rows.jsonl · commands.jsonl · counts.json 을 쓸 폴더")
    return p.parse_args(argv)


def _write_jsonl(path, items):
    with open(path, "w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def main(argv=None):
    args = parse_args(argv)
    loaded = lines_mod.load(args.logs)
    trace = rows_mod.build(loaded.lines, args.session)
    trace.counts |= {"bad_lines": loaded.bad, "duplicate_lines": loaded.duplicates, "other_lines": loaded.other}
    md = markdown(trace)
    sys.stdout.write(md)
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "table.md").write_text(md, encoding="utf-8")
        _write_jsonl(out / "rows.jsonl", trace.rows)
        _write_jsonl(out / "commands.jsonl", trace.commands)
        (out / "counts.json").write_text(json.dumps(trace.counts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
