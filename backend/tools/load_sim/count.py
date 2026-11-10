# count.py: 부하 시험 원본 로그를 센다 (S15P31E111-140, T-NET-06 유실·지연, T-FLOOR-05 발화자 1명)
#
# 파일만 읽는다. 단말·브로커를 띄우지 않는다. 띄우는 쪽은 sim.py 이고, 끝날 때 write_summary 를 부른다.
#   다시 세기: cd backend && ../.venv/bin/python -m tools.load_sim.count <출력 폴더>
#
# 출력 폴더 (sim.py 가 쓴다)
#   run.json      실행 조건과 단말 목록 (이름·역할·언어)
#   <단말>.out    표준 출력. 줄마다 "읽은 시각 mono_ns<탭>원래 줄". 원래 줄은 계측 로그 JSON 이나 재생 줄 [보낸 단말] 원문
#   <단말>.err    표준 오류. 모양이 같다. "나: …" 줄만 쓴다
#   summary.json · summary.md   여기서 쓴다
#
# 세는 법 (control/mqtt_log.py 머리말과 같다)
#   받아야 할 단말  보낸 단말을 빼고, mqtt_pub 시각에 브로커와 붙어 있던 단말
#                  붙음·끊김은 그 단말 계측 로그의 link_up · link_down 중 kind 가 broker 인 줄이다. 시각은 그 줄의 mono_ns
#   끊김           link_down(broker) 줄 수. 끊긴 동안 못 받은 것은 유실로 세지 않으니 따로 센다
#   못 보냄         mqtt_unsent 줄 수. 발화 번호만 쓰고 보내지 않았다(text 한도). 받아야 할 것에 넣지 않는다
#   유실           받아야 할 단말에 그 utt 줄이 하나도 없다
#                  mqtt_drop 은 받아서 규칙대로 버린 것이라 유실이 아니다. 끼어들기로 끝난 발언(barge_in)도 그렇다
#   중복           같은 단말에 같은 utt 의 mqtt_recv 가 둘 이상. mqtt_drop duplicate 는 거르기가 막은 것이라 중복이 아니다
#   순서 뒤바뀜     같은 단말의 mqtt_recv 에서 같은 발언(세션·발언 번호·보낸 단말)의 발화 번호가 줄었다
#   지연           처음 받은 mqtt_recv 의 mono_ns − mqtt_pub 의 mono_ns. 단말 프로그램이 모두 한 PC 에서 돌 때만 뺀다(SRS A-05)
#   동시 발언       단말마다 "나: 발언 중" 줄부터 다음 "나: …" 줄까지가 발언 구간이다. 두 구간 이상 겹친 때를 센다
#                  이 시각은 단말이 아니라 띄우는 쪽이 표준 오류 줄을 읽은 시각이다. 같은 PC 라 시계는 같다
#                  끼어들기 직후 = 진행자가 발언 중이 되면서 열렸고 끝까지 둘뿐이던 겹침. 참여자가 floor_state 를 받기 전 틈이다
#                  그 밖의 겹침(참여자끼리, 진행자가 말하는 중에 참여자가 발언 중이 됨)은 문제로 센다

import json
import math
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from contract.eventlog import Stage
from contract.events import DeviceStatus
from control import mqtt_log
from control.node import STATUS_KO

SPEAKING = STATUS_KO[DeviceStatus.SPEAKING]
STATUS_PREFIX = "나: "  # node.py consume() 이 상태가 바뀔 때 찍는 줄
LINKS = (Stage.LINK_UP, Stage.LINK_DOWN)
SHOW_OVERLAPS = 20  # summary.md 에 늘어놓는 동시 발언 구간 수. summary.json 에는 다 넣는다


@dataclass
class Log:
    """한 단말의 원본 로그를 나눈 것."""

    events: list = field(default_factory=list)  # 계측 로그 dict, 찍힌 순서
    plays: int = 0  # 재생 줄 [보낸 단말] 원문
    statuses: list = field(default_factory=list)  # (읽은 시각, 상태 이름)
    links: list = field(default_factory=list)  # (계측 로그 mono_ns, True 붙음 · False 끊김). 브로커와의 연결만
    start_ns: int | None = None  # 첫 줄을 읽은 시각
    end_ns: int | None = None  # 마지막 줄을 읽은 시각


def read_lines(path):
    """"mono_ns<탭>줄" 파일 → [(mono_ns, 줄)]. 파일이 없으면 []."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    lines = []
    for raw in text.splitlines():
        ns, sep, line = raw.partition("\t")
        if sep and ns.isdigit():
            lines.append((int(ns), line))
    return lines


def parse(out_lines, err_lines):
    log = Log()
    for ns, line in out_lines:
        if line.startswith("{"):
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(data, dict) or "stage" not in data:
                continue
            log.events.append(data)
            if data["stage"] in LINKS and data.get("extra", {}).get("kind") == mqtt_log.BROKER:
                log.links.append((data["mono_ns"], data["stage"] == Stage.LINK_UP))  # 다른 단말 presence 는 뺀다
        elif line.startswith("["):
            log.plays += 1
    for ns, line in err_lines:
        if line.startswith(STATUS_PREFIX):
            log.statuses.append((ns, line[len(STATUS_PREFIX):]))
    times = [ns for ns, _ in out_lines] + [ns for ns, _ in err_lines]
    if times:
        log.start_ns, log.end_ns = min(times), max(times)
    return log


def connected(links, ns):
    """ns 시각에 브로커와 붙어 있었나. links 는 찍힌 순서다."""
    up = False
    for at, now_up in links:
        if at > ns:
            break
        up = now_up
    return up


def percentile(values, p):
    """가장 가까운 순위 백분위수. 값이 없으면 None."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def latency(values):
    return {
        "n": len(values),
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "max": max(values) if values else None,
    }


def split_utt(utt):
    """utt "세션/발언 번호/보낸 단말/발화 번호" → ((세션, 발언 번호, 보낸 단말), 발화 번호)."""
    session_id, turn, sender, index = utt.rsplit("/", 3)
    return (session_id, turn, sender), int(index)


def delivery(logs):
    """단말별 보냄·받음 수와 지연(ms). logs: {단말: Log}."""
    rows = {d: {"sent": 0, "pub_not_ok": 0, "unsent": 0, "expected": 0, "recv": 0, "drop_only": 0, "missing": 0,
                "dup": 0, "reorder": 0, "link_down": sum(1 for _, up in log.links if not up), "drops": Counter(),
                "plays": log.plays, "lat": []}
            for d, log in logs.items()}
    got = defaultdict(list)  # (받은 단말, utt) → 그 utt 의 mqtt_recv · mqtt_drop 줄
    for d, log in logs.items():
        last = {}  # 발언 → 지금까지 받은 가장 큰 발화 번호
        for e in log.events:
            if e["stage"] == Stage.MQTT_DROP:
                rows[d]["drops"][e["extra"].get("reason")] += 1
            elif e["stage"] == Stage.MQTT_UNSENT:
                rows[d]["unsent"] += 1
            if e["stage"] not in (Stage.MQTT_RECV, Stage.MQTT_DROP) or not e.get("utt"):
                continue  # schema 로 버린 것은 utt 가 없다
            got[(d, e["utt"])].append(e)
            if e["stage"] == Stage.MQTT_RECV:
                turn, index = split_utt(e["utt"])
                if index < last.get(turn, 0):
                    rows[d]["reorder"] += 1
                last[turn] = max(index, last.get(turn, 0))

    for sender, log in logs.items():
        for e in log.events:
            if e["stage"] != Stage.MQTT_PUB:
                continue
            rows[sender]["sent"] += 1
            if e["extra"].get("rc") != 0:
                rows[sender]["pub_not_ok"] += 1  # 4 = 연결 없음. paho 가 다시 접속하면 보낸다
            for d, other in logs.items():
                if d == sender or not connected(other.links, e["mono_ns"]):
                    continue
                row = rows[d]
                row["expected"] += 1
                lines = got.get((d, e["utt"]), [])
                recvs = [x for x in lines if x["stage"] == Stage.MQTT_RECV]
                if recvs:
                    row["recv"] += 1
                    row["dup"] += len(recvs) - 1
                    row["lat"].append((recvs[0]["mono_ns"] - e["mono_ns"]) / 1e6)
                elif lines:
                    row["drop_only"] += 1
                else:
                    row["missing"] += 1
    return rows


def finish_row(row):
    """delivery 한 행 → JSON 에 넣을 모양. 지연은 ms 소수 둘째 자리."""
    out = {k: v for k, v in row.items() if k not in ("drops", "lat")}
    out["drops"] = dict(sorted(row["drops"].items()))
    out["latency_ms"] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in latency(row["lat"]).items()}
    return out


def speaking_spans(log):
    """[(시작, 끝)] 발언 중 구간. 끝까지 발언 중이면 그 단말의 마지막 줄에서 닫는다."""
    spans, start = [], None
    for ns, status in log.statuses:
        if status == SPEAKING and start is None:
            start = ns
        elif status != SPEAKING and start is not None:
            spans.append((start, ns))
            start = None
    if start is not None:
        spans.append((start, log.end_ns))
    return spans


def overlaps(logs, moderator, t0):
    """발언 중인 단말이 둘 이상이던 때. t0 은 start_s 를 잴 기준 시각.

    barge_in: 진행자가 발언 중이 되면서 연 겹침이고, 셋째 단말이 들어오지 않았다. 끼어들기 직후의 틈이다.
    참여자끼리 겹쳐 있던 위에 진행자가 들어온 것, 진행자가 말하는 중에 참여자가 발언 중이 된 것은 아니다.
    """
    points = []  # 같은 시각이면 끝을 먼저 본다. 넘겨주는 순간은 겹침이 아니다
    for d, log in logs.items():
        for start, end in speaking_spans(log):
            points += [(start, 1, d), (end, 0, d)]
    found, now, opened, who, barge = [], set(), None, set(), False
    for ns, is_start, d in sorted(points):
        if is_start:
            now.add(d)
            if len(now) == 2:
                opened, who, barge = ns, set(now), d == moderator
            elif opened is not None:
                who.add(d)
                barge = False  # 셋째가 들어왔다. 참여자가 둘 이상이다
        else:
            now.discard(d)
            if opened is not None and len(now) < 2:
                found.append({"start_s": round((opened - t0) / 1e9, 3), "ms": round((ns - opened) / 1e6, 2),
                              "devices": sorted(who), "barge_in": barge})
                opened = None
    return found


def summarize(meta, logs):
    """run.json 값과 {단말: Log} → summary.json 에 쓸 dict."""
    rows = delivery(logs)
    total = {"sent": 0, "pub_not_ok": 0, "unsent": 0, "expected": 0, "recv": 0, "drop_only": 0, "missing": 0,
             "dup": 0, "reorder": 0, "link_down": 0, "drops": Counter(), "plays": 0, "lat": []}
    for row in rows.values():
        for k, v in row.items():
            total[k] += v
    starts = [log.start_ns for log in logs.values() if log.start_ns is not None]
    return {
        "run": {k: v for k, v in meta.items() if k != "devices"},
        "devices": {d: finish_row(row) for d, row in rows.items()},
        "total": finish_row(total),
        "overlaps": overlaps(logs, meta.get("moderator"), min(starts) if starts else 0),
    }


def problems(summary):
    """틀린 수: 유실·중복·순서 뒤바뀜·브로커 끊김, 그리고 겹친 발언. 끼어들기 직후 겹침(barge_in)만 뺀다."""
    t = summary["total"]
    bad = [o for o in summary["overlaps"] if not o["barge_in"]]
    return t["missing"] + t["dup"] + t["reorder"] + t["link_down"] + len(bad)


def fmt_ms(v):
    return "-" if v is None else f"{v:.2f}"


def render(summary, devices):
    """summary.md. devices: run.json 의 단말 목록 (표 순서와 역할·언어)."""
    run = summary["run"]
    lines = ["# 가상 단말 부하 시험 (S15P31E111-140)", ""]
    lines.append(f"- 코드: {run.get('code', '?')} · 시작: {run.get('started', '?')}")
    barge = f"라운드 {run['barge_every']}번째마다" if run.get("barge_every") else "없음"
    lines.append(
        f"- 단말 {run.get('n', len(devices))}대 (진행자 {run.get('moderator', '?')}) · 라운드 {run.get('rounds', '?')} · "
        f"발화 {run.get('utts', '?')}개씩 · 끼어들기 {barge}"
    )
    lines.append(f"- 브로커: {run.get('broker', '?')} · 공통 설정: {run.get('common') or '없음 (node 기본값)'}")
    failures = run.get("failures") or []
    lines.append(f"- 시나리오: {'끝까지 돌았다' if not failures else '실패 ' + str(len(failures)) + '건'}")
    lines += [f"  - {f}" for f in failures]
    lines.append("")

    lines += [
        "## 발화 전달",
        "",
        "| 단말 | 역할 | 언어 | 보냄 | 받아야 함 | 받음 | 버림만 | 유실 | 중복 | 순서 뒤바뀜 | 버린 줄 (이유) | 재생 줄 "
        "| 끊김 | 지연 p50 / p95 / 최대 (ms) |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|",
    ]
    rows = [(d["name"], d.get("role", ""), d.get("lang", ""), summary["devices"].get(d["name"])) for d in devices]
    rows.append(("합계", "", "", summary["total"]))
    for name, role, lang, r in rows:
        if r is None:
            continue
        drops = ", ".join(f"{k} {v}" for k, v in r["drops"].items()) or "-"
        lat = r["latency_ms"]
        lines.append(
            f"| {name} | {role} | {lang} | {r['sent']} | {r['expected']} | {r['recv']} | {r['drop_only']} | "
            f"{r['missing']} | {r['dup']} | {r['reorder']} | {drops} | {r['plays']} | {r['link_down']} | "
            f"{fmt_ms(lat['p50'])} / {fmt_ms(lat['p95'])} / {fmt_ms(lat['max'])} |"
        )
    t = summary["total"]
    if t["pub_not_ok"]:
        lines.append(f"\npaho publish 결과가 0 이 아닌 발화: {t['pub_not_ok']}개")
    if t["unsent"]:
        lines.append(f"\n보내지 않은 발화(mqtt_unsent): {t['unsent']}개. 받아야 함에 넣지 않았다")
    lines += [
        "",
        "- 받아야 함 = 보낸 단말을 빼고 보낸 시각에 브로커와 붙어 있던 단말 수의 합. 받음 + 버림만 + 유실 = 받아야 함",
        "- 끊김 = 그 단말 계측 로그의 link_down(kind broker) 수. 끊긴 동안 보낸 발화는 받아야 함에 넣지 않았다",
        "- 버림만 = 받았지만 수신 규칙으로 버린 것(mqtt_drop). barge_in 은 끼어들기로 끝난 발언의 발화다. 유실이 아니다",
        "- 지연 = 받은 단말 mqtt_recv − 보낸 단말 mqtt_pub (mono_ns). 단말 프로그램이 모두 이 PC 에서 돌아 시계가 하나라서 뺐다. "
        "Pi 여러 대에서 잰 로그에는 이 숫자를 쓰지 않는다 (SRS A-05)",
        "",
        "## 동시 발언",
        "",
    ]
    ov = summary["overlaps"]
    barge = [o for o in ov if o["barge_in"]]
    if not ov:
        lines.append("발언 중인 단말이 2대 이상이던 때: 없음")
    else:
        longest = max(o["ms"] for o in ov)
        lines.append(
            f"발언 중인 단말이 2대 이상이던 때: {len(ov)}번 (끼어들기 직후 {len(barge)} · 그 밖 {len(ov) - len(barge)}), "
            f"가장 긴 것 {longest:.2f} ms"
        )
        lines += ["", "| 시작 (s) | 길이 (ms) | 단말 | 끼어들기 직후 |", "|---:|---:|---|---|"]
        lines += [
            f"| {o['start_s']:.3f} | {o['ms']:.2f} | {', '.join(o['devices'])} | {'예' if o['barge_in'] else '아니오'} |"
            for o in ov[:SHOW_OVERLAPS]
        ]
        if len(ov) > SHOW_OVERLAPS:
            lines.append(f"\n나머지 {len(ov) - SHOW_OVERLAPS}개는 summary.json")
    lines += [
        "",
        "- 구간 = 단말 표준 오류의 \"나: 발언 중\" 줄부터 다음 \"나: …\" 줄까지. 시각은 띄우는 쪽이 줄을 읽은 때다",
        "- 끼어들기 때 진행자는 자기 상태를 바로 바꾸고, 참여자는 floor_state 를 받은 뒤 바꾼다. 그 사이가 \"끼어들기 직후\" 겹침이다. "
        "진행자가 연 겹침이고 둘뿐일 때만 이것으로 친다. 그 밖은 문제로 센다",
        "",
    ]
    return "\n".join(lines)


def write_summary(run_dir):
    """출력 폴더를 읽어 summary.json · summary.md 를 쓴다. summary dict 를 돌려준다."""
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    devices = meta.get("devices", [])
    logs = {d["name"]: parse(read_lines(run_dir / f"{d['name']}.out"), read_lines(run_dir / f"{d['name']}.err"))
            for d in devices}
    summary = summarize(meta, logs)
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (run_dir / "summary.md").write_text(render(summary, devices), encoding="utf-8")
    return summary


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("쓰는 법: python -m tools.load_sim.count <출력 폴더>", file=sys.stderr)
        return 2
    summary = write_summary(argv[0])
    print((Path(argv[0]) / "summary.md").read_text(encoding="utf-8"))
    return 1 if problems(summary) else 0


if __name__ == "__main__":
    sys.exit(main())
