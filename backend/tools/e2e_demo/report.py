# report.py: speaker · listener 계측 로그를 발화 키(utt)로 이어 구간별 지연 표를 만든다 (S15P31E111-141)
#
# 돌려 보기 (backend/ 에서)
#   python -m tools.e2e_demo.report <말하는 쪽>.jsonl <듣는 쪽>.jsonl [--session e2e-…] [--out 폴더]
#   → 표(마크다운)를 표준 출력에. --out 이 있으면 rows.jsonl(발화 하나에 구간 한 줄)과 table.md 를 그 폴더에
#
# 같은 단말 안의 구간은 mono_ns 로, 단말 사이 구간은 wall_ms(NTP 로 맞춘 벽시계)로 뺀다.
# 단말 사이를 mono_ns 로 빼지 않는다 (contract/eventlog.py). 두 줄의 device 가 다르면 mono 구간은 None 이다.
# 단말 사이 구간은 RTT 로 한 번 더 잰다: 받는 쪽이 받자마자 ack 를 보내면, 보낸 쪽 시계 하나로 왕복을 잰다.
# 왕복의 절반과 NTP 로 잰 한쪽 길이가 비슷하면 두 시계가 맞다는 뜻이다. 차이는 offset 칸에 남긴다.
#
# 나뉜 발언: STT 가 WAV 하나를 문장 둘 이상으로 확정한 발언. stt·total 은 그 발언의 마지막 문장으로만 잰다
# (앞 문장은 말이 끝나기 전에 확정되므로 "말 끝 → 결과" 가 음수가 된다).
#
# Wi-Fi 끊김 (--wifi): 단말 journalctl 의 wpa_supplicant CTRL-EVENT-DISCONNECTED 부터 NetworkManager 가 IP 를 다시
# 받을 때(dhcp4 … new lease)까지를 끊긴 동안으로 본다. 그 동안에 걸친 발화(말 시작 → 소리 끝)와 ping 에 표시를 단다.
# SSAFY_202 AP 가 자주 끊었다 붙는다 (10/30 journalctl: ssafy-01 6회, ssafy-03 16회, reason 5·6). 시각은 각 단말 벽시계다.
#   journalctl --since <시각> -o short-iso-precise | grep -E "CTRL-EVENT-(DIS)?CONNECTED|dhcp4 \(wlan0\): state changed"

import argparse
import json
import statistics
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

# (칸, 설명). 값은 ms 다
SEGMENTS = (
    ("stt", "말 끝 → STT 결과 (VAD 0.5초 무음 대기 포함)"),
    ("pub", "STT 결과 → publish"),
    ("net_ntp", "publish → 받음 (NTP 시계)"),
    ("net_rtt", "publish → 받음 (RTT/2, 브로커 Nagle 이 섞일 수 있음)"),
    ("wait", "받음 → MT 시작 (앞 발화 대기)"),
    ("mt_first", "MT 시작 → 첫 조각"),
    ("mt_clause", "MT 시작 → 첫 구를 TTS 에"),
    ("tts_first", "첫 구 → TTS 첫 소리"),
    ("listen", "받음 → TTS 첫 소리"),
    ("total_ntp", "말 끝 → TTS 첫 소리 (NTP)"),
    ("total_rtt", "말 끝 → TTS 첫 소리 (net 을 RTT/2 로)"),
    ("total_end", "말 끝 → 소리 끝 (pw-cat 이 끝난 때, NTP)"),
    ("mt_all", "MT 시작 → 번역 끝"),
    ("out_start", "TTS 첫 소리 → pw-cat 띄움 (그 뒤 앞 무음 0.2초)"),
    ("out_extra", "pw-cat 스트림 열기 + 장치 지연 + 끊김 (위 한계)"),
    ("offset", "듣는 쪽 시계 − 말하는 쪽 시계 (NTP − RTT/2)"),
)
# 소리 길이 (초). play_done 의 extra 그대로
AUDIO = (("audio_s", "TTS 소리 길이 (s)"), ("voiced_s", "그중 말소리 길이 (s)"))

LISTEN_STAGES = ("mqtt_recv", "mt_start", "mt_first_token", "tts_first_in", "tts_first_audio", "mt_done",
                 "play_done", "mt_failed")


def load(paths):
    """(줄 목록, 못 읽은 줄 수). { 로 시작하지 않는 줄(사람용 출력)은 세지 않고 넘긴다."""
    lines, bad = [], 0
    for path in paths:
        for raw in Path(path).read_text(encoding="utf-8").splitlines():
            if not raw.startswith("{"):
                continue
            try:
                line = json.loads(raw)
            except json.JSONDecodeError:
                bad += 1
                continue
            if isinstance(line, dict) and "stage" in line:
                lines.append(line)
            else:
                bad += 1
    return lines, bad


def mono_ms(a, b):
    """b − a (ms), 같은 단말 줄끼리만. 하나라도 없거나 단말이 다르면 None."""
    if a is None or b is None or a["device"] != b["device"]:
        return None
    return round((b["mono_ns"] - a["mono_ns"]) / 1e6, 1)


def wall_ms(a, b):
    """b − a (ms), 벽시계. 단말이 달라도 뺀다 (NTP 로 맞춘 시계)."""
    if a is None or b is None:
        return None
    return b["wall_ms"] - a["wall_ms"]


def _add(*parts):
    return None if any(p is None for p in parts) else round(sum(parts), 1)


def _session_of(line):
    utt = line.get("utt")
    return utt.split("/", 1)[0] if utt else _field(line, "session")


def _field(line, name):
    """session · turn. v2 줄은 맨 위에, v1 줄은 extra 에 있다 (contract/eventlog.py)."""
    value = line.get(name)
    return (line.get("extra") or {}).get(name) if value is None else value


def index(lines, session=None):
    """{(이름, 키): 처음 나온 줄}, mqtt_recv 수(utt별), mqtt_drop 수. 키는 이름마다 다르다 (아래)."""
    first, recv, drops = {}, Counter(), 0
    for line in lines:
        if session and _session_of(line) != session:
            continue
        stage, ex, utt = line["stage"], line.get("extra") or {}, line.get("utt")
        if stage in ("speech_start", "speech_end"):
            key = (_field(line, "session"), _field(line, "turn"))
        elif stage == "asr_done":
            key = line.get("local_id")
        elif stage == "e2e_ping":
            key = (_field(line, "session"), ex.get("seq"))
        elif stage == "e2e_ack":
            stage = f"ack_{ex.get('kind')}"
            key = (_field(line, "session"), ex.get("key")) if ex.get("kind") == "pong" else utt
        elif stage == "mqtt_drop":
            drops += 1
            continue
        elif stage == "mqtt_pub" or stage in LISTEN_STAGES:
            key = utt
            if stage == "mqtt_recv":
                recv[utt] += 1
        else:
            continue
        first.setdefault((stage, key), line)
    return first, recv, drops


def build(lines, session=None):
    """(발화별 행 목록, 센 값). 행은 mqtt_pub 하나에 하나다."""
    first, recv, drops = index(lines, session)
    pubs = [line for (stage, _), line in first.items() if stage == "mqtt_pub"]
    turns = [k for (stage, k) in first if stage == "speech_end"]
    last_index = Counter()
    for pub in pubs:
        sess, turn, _, idx = pub["utt"].split("/")
        last_index[(sess, int(turn))] = max(last_index[(sess, int(turn))], int(idx))

    rows = []
    for pub in pubs:
        utt = pub["utt"]
        sess, turn, sender, idx = utt.split("/")
        turn_key = (sess, int(turn))
        last = int(idx) == last_index[turn_key]
        get = {s: first.get((s, utt)) for s in LISTEN_STAGES + ("ack_recv",)}
        start = first.get(("speech_start", turn_key))
        end = first.get(("speech_end", turn_key))
        asr = first.get(("asr_done", pub.get("local_id")))
        done = get["play_done"]
        ex = (done or {}).get("extra") or {}
        rtt = mono_ms(pub, get["ack_recv"])
        row = {
            "utt": utt,
            "session": sess,
            "turn": int(turn),
            "index": int(idx),
            "last": last,
            "wav": ((end or start or {}).get("extra") or {}).get("wav"),
            "ref": ((end or start or {}).get("extra") or {}).get("ref"),
            "text": ((asr or {}).get("extra") or {}).get("text"),
            "translation": ((get["mt_done"] or {}).get("extra") or {}).get("text"),
            "received": recv[utt],
            "stt": mono_ms(end, asr) if last else None,
            "pub": mono_ms(asr, pub),
            "net_ntp": wall_ms(pub, get["mqtt_recv"]),
            "net_rtt": None if rtt is None else round(rtt / 2, 1),
            "wait": mono_ms(get["mqtt_recv"], get["mt_start"]),
            "mt_first": mono_ms(get["mt_start"], get["mt_first_token"]),
            "mt_clause": mono_ms(get["mt_start"], get["tts_first_in"]),
            "tts_first": mono_ms(get["tts_first_in"], get["tts_first_audio"]),
            "listen": mono_ms(get["mqtt_recv"], get["tts_first_audio"]),
            "total_ntp": wall_ms(end, get["tts_first_audio"]) if last else None,
            "mt_all": mono_ms(get["mt_start"], get["mt_done"]),
            "out_start": ex.get("out_start_ms"),
            "out_extra": ex.get("out_extra_ms"),
            "audio_s": ex.get("audio_s"),
            "voiced_s": ex.get("voiced_s"),
        }
        heard = [x for x in (done, *get.values()) if x]  # 소리 끝, 없으면 받는 쪽의 마지막 줄
        row["span"] = [(start or end or pub)["wall_ms"], max(x["wall_ms"] for x in heard) if heard else pub["wall_ms"]]
        row["wifi"] = None
        row["total_rtt"] = _add(row["stt"], row["pub"], row["net_rtt"], row["listen"])
        # pw-cat 이 끝난 때 = 첫 소리 + 띄우기까지 + (앞 무음 + 소리 길이 + out_extra). listener.py out_extra_ms 의 정의를 거꾸로 푼다.
        # play_done 줄의 시각을 쓰지 않는다: 그 줄은 pw-cat 이 끝난 뒤 WAV 를 쓰고 소리 길이를 잰 다음에 찍힌다.
        # --play off 면 out_* 가 없어 None 이다 (합성이 끝난 때를 소리 끝으로 치지 않는다)
        lead_ms = None if ex.get("out_lead_s") is None else ex["out_lead_s"] * 1000
        audio_ms = None if ex.get("audio_s") is None else ex["audio_s"] * 1000
        row["total_end"] = _add(row["total_ntp"], row["out_start"], lead_ms, audio_ms, row["out_extra"])
        row["offset"] = None if None in (row["net_ntp"], row["net_rtt"]) else round(row["net_ntp"] - row["net_rtt"], 1)
        rows.append(row)

    per_turn = Counter((r["session"], r["turn"]) for r in rows)
    counts = {
        "turns": len(turns),
        "empty_turns": sum(1 for t in turns if t not in per_turn),
        "split_turns": sum(1 for n in per_turn.values() if n > 1),
        "sent": len(rows),
        "received": sum(1 for r in rows if r["received"]),
        "lost": sum(1 for r in rows if not r["received"]),
        "duplicate": sum(n - 1 for n in recv.values() if n > 1),
        "dropped": drops,
        "played": sum(1 for r in rows if first.get(("play_done", r["utt"]))),
        "failed": sum(1 for r in rows if first.get(("mt_failed", r["utt"]))),
    }
    return rows, counts, pings(first)


def pings(first):
    """ping 마다 {"rtt", "offset"}. offset = 듣는 쪽이 pong 을 보낸 벽시계 − (ping 벽시계 + RTT/2)."""
    out = []
    for (stage, key), ping in first.items():
        if stage != "e2e_ping":
            continue
        pong = first.get(("ack_pong", key))
        rtt = mono_ms(ping, pong)
        peer = ((pong or {}).get("extra") or {}).get("peer_wall_ms")
        offset = None if rtt is None or peer is None else round(peer - (ping["wall_ms"] + rtt / 2), 1)
        span = [ping["wall_ms"], (pong or {}).get("wall_ms", ping["wall_ms"] + 2000)]  # 답이 없으면 기다린 2초
        out.append({"seq": key[1], "rtt": rtt, "offset": offset, "span": span, "wifi": None})
    return out


def wifi_gaps(texts):
    """journalctl 줄들에서 [(단말, 끊긴 wall_ms, IP 를 다시 받은 wall_ms)]. 다시 받은 줄이 없으면 끝은 None."""
    gaps, open_ = [], {}
    for text in texts:
        for raw in text.splitlines():
            when, _, rest = raw.partition(" ")
            host = rest.split(" ", 1)[0]
            try:
                ms = int(datetime.fromisoformat(when).timestamp() * 1000)
            except ValueError:
                continue
            if "CTRL-EVENT-DISCONNECTED" in rest and host not in open_:
                open_[host] = ms
            elif "state changed new lease" in rest and host in open_:
                gaps.append((host, open_.pop(host), ms))
    gaps += [(host, down, None) for host, down in open_.items()]
    return sorted(gaps, key=lambda g: g[1])


def mark_wifi(items, gaps):
    """items(행이나 ping)의 span [시작, 끝] 이 끊긴 동안에 걸치면 item["wifi"] 에 "단말 시:분:초~초" 를 넣는다."""
    for item in items:
        a, b = item["span"]
        hit = [g for g in gaps if g[1] <= b and (g[2] is None or g[2] >= a)]
        item["wifi"] = ", ".join(f"{h} {_clock(down)}~{_clock(up) if up else '?'}" for h, down, up in hit) or None
    return items


def _clock(ms):
    return datetime.fromtimestamp(ms / 1000).strftime("%H:%M:%S.%f")[:-5]


def quiet_pings(ping_rows):
    """RTT 가 중앙값의 2배 이하인 ping. 왕복이 크게 늘어난 ping 은 갈 때·올 때가 비대칭일 수 있어 시계 차를 흔든다
    (Pi 실측 10/30: 65개 중 RTT 4072ms 인 것의 시계 차가 +2018ms). NTP 도 왕복이 작은 표본을 고른다.
    Wi-Fi 끊긴 동안에 걸친 ping 도 뺀다."""
    n, med, _, _ = stats(p["rtt"] for p in ping_rows)
    return [p for p in ping_rows if p["rtt"] is not None and p["rtt"] <= 2 * med and not p.get("wifi")] if n else []


def stats(values):
    """(n, 중앙값, 최소, 최대). None 은 뺀다. 값이 없으면 (0, None, None, None)."""
    values = [v for v in values if v is not None]
    if not values:
        return 0, None, None, None
    return len(values), statistics.median(values), min(values), max(values)


def _fmt(v, digits=0):
    return "-" if v is None else f"{v:.{digits}f}"


def table(rows, counts, ping_rows):
    """마크다운 표 넷: 구간 (중앙값·범위·n, Wi-Fi 끊김에 걸친 발화를 뺀 중앙값), ping, 문장별, 발화별."""
    c = counts
    clean = [r for r in rows if not r.get("wifi")]
    out = [
        f"발언 {c['turns']} · 보냄 {c['sent']} · 받음 {c['received']} · 잃음 {c['lost']} · 겹침 {c['duplicate']} · "
        f"버림 {c['dropped']} · 재생 {c['played']} · 실패 {c['failed']} · 나뉜 발언 {c['split_turns']} · "
        f"STT 결과 없는 발언 {c['empty_turns']} · Wi-Fi 끊김에 걸친 발화 {len(rows) - len(clean)} · "
        f"ping {sum(1 for p in ping_rows if p.get('wifi'))}",
        "",
        "| 구간 | 설명 | 중앙값 | 범위 | n | 끊김 뺀 중앙값 | n |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for keys, unit, digits in ((SEGMENTS, "ms", 0), (AUDIO, "s", 2)):
        for key, label in keys:
            n, med, lo, hi = stats(r[key] for r in rows)
            n2, med2, _, _ = stats(r[key] for r in clean)
            out.append(f"| {key} | {label} | {_fmt(med, digits)} {unit} | {_fmt(lo, digits)} ~ {_fmt(hi, digits)} | "
                       f"{n} | {_fmt(med2, digits)} {unit} | {n2} |")

    out += ["", "| ping (QoS 0) | 중앙값 | 범위 | n |", "|---|---:|---:|---:|"]
    quiet = quiet_pings(ping_rows)
    for rows_, key, label in ((ping_rows, "rtt", "RTT (ms)"),
                              (ping_rows, "offset", "시계 차 (ms, 듣는 쪽 − 말하는 쪽)"),
                              (quiet, "rtt", "RTT (ms), RTT ≤ 중앙값×2 만"),
                              (quiet, "offset", "시계 차 (ms), RTT ≤ 중앙값×2 만")):
        n, med, lo, hi = stats(p[key] for p in rows_)
        out.append(f"| {label} | {_fmt(med, 1)} | {_fmt(lo, 1)} ~ {_fmt(hi, 1)} | {n} |")

    out += ["", "| 문장 | 정답 | STT (처음) | 번역 (처음) | 말 끝 → 첫 소리 중앙값 (NTP) | n |",
            "|---|---|---|---|---:|---:|"]
    by_wav = {}
    for r in rows:
        if r["last"]:
            by_wav.setdefault(r["wav"], []).append(r)
    for wav, rs in by_wav.items():
        n, med, _, _ = stats(r["total_ntp"] for r in rs)
        cells = (wav, rs[0]["ref"] or "-", rs[0]["text"] or "-", rs[0]["translation"] or "-")
        out.append("| " + " | ".join(str(x).replace("|", "/") for x in cells) + f" | {_fmt(med)} ms | {n} |")

    out += ["", "| 발언 | 문장 | stt | net_ntp | mt_clause | tts_first | total_ntp | out_extra | Wi-Fi 끊김 |",
            "|---:|---|---:|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        cells = [r[k] for k in ("stt", "net_ntp", "mt_clause", "tts_first", "total_ntp", "out_extra")]
        out.append(f"| {r['turn']}-{r['index']} | {r['wav']} | " + " | ".join(_fmt(v) for v in cells)
                   + f" | {'⚠ ' + r['wifi'] if r.get('wifi') else '-'} |")
    hit = [p for p in ping_rows if p.get("wifi")]
    if hit:
        out += ["", "Wi-Fi 끊김에 걸친 ping: " + ", ".join(f"#{p['seq']} RTT {_fmt(p['rtt'], 1)}ms ({p['wifi']})"
                                                     for p in hit)]
    return "\n".join(out) + "\n"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="e2e_demo 계측 로그 → 구간 표")
    p.add_argument("logs", nargs="+", help="speaker·listener 의 <단말>.jsonl")
    p.add_argument("--session", help="이 세션만. 없으면 전부")
    p.add_argument("--out", help="rows.jsonl · table.md 를 쓸 폴더")
    p.add_argument("--wifi", nargs="*", default=[], help="단말마다 journalctl 줄 파일 (머리 주석의 명령)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    lines, bad = load(args.logs)
    rows, counts, ping_rows = build(lines, args.session)
    gaps = wifi_gaps(Path(f).read_text(encoding="utf-8") for f in args.wifi)
    mark_wifi(rows, gaps)
    mark_wifi(ping_rows, gaps)
    counts["bad_lines"] = bad
    counts["wifi_gaps"] = [[h, _clock(d), _clock(u) if u else None] for h, d, u in gaps]
    md = table(rows, counts, ping_rows)
    sys.stdout.write(md)
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "rows.jsonl", "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        (out / "table.md").write_text(md, encoding="utf-8")
        (out / "counts.json").write_text(json.dumps(counts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
