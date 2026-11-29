# rows.py: 줄을 발화 행과 명령 행으로 잇는다.
#
# 발화 행은 (발화 키, 듣는 단말) 하나에 하나다. 듣는 단말이 여럿이면 행도 여럿이다.
#
#   말하는 단말  speech_end ─ asr_done ─ mqtt_pub         local_id 로 잇는다. 발화 번호는 A 가 보낼 때 붙는다
#   듣는 단말    mqtt_recv ─ play_cmd ─ mt_start ─ … ─ play_start ─ play_done    utt 로 잇는다
#
# 시계 규칙. 같은 단말 안은 mono_ns 로 뺀다. 단말 사이는 벽시계로 빼고 clock.py 가 추정한 시계 차를 뺀다.
#   net        보정한 값. 시계 차를 못 쟀으면 비운다. 짐작으로 채우지 않는다
#   net_raw    벽시계 그대로
#   total      stt + pub + net + listen. 같은 단말 구간은 mono 라 시계 차는 net 에만 든다
#   total_raw  벽시계 그대로 뺀 값. 시계가 틀리면 틀린 만큼 틀린다
#
# 잃은 줄. 그 행에서 기대한 줄이 없으면 "단말:줄 이름" 으로 적는다. 기대하지 않는 줄은 안 적는다.
#   옮기지 않는 발화(translate=False)의 MT 줄 · 수신 판정이 버린 발화 · B 가 버린 발화(dropped)의 뒤 줄 · 화면 앱 줄

from collections import Counter, defaultdict

from tools.e2e_demo.report import mono_ms, wall_ms
from tools.utt_trace import clock as clock_mod

SPEAKER_STAGES = ("speech_end", "asr_done")
LISTENER_STAGES = ("mqtt_recv", "play_cmd", "mt_start", "tts_first_in", "tts_first_audio", "play_start", "play_done")
MT_STAGES = ("mt_first_fragment", "mt_done")
UTT_STAGES = LISTENER_STAGES + MT_STAGES + ("mqtt_pub", "mqtt_drop", "dropped", "screen_push")

COMMAND_WINDOW_MS = 5000  # 같은 cmd_id 를 이을 때 볼 범위. 화면 앱을 다시 띄우면 cmd_id 가 c-1 부터 다시 간다
CLIENT_SLACK_MS = 50  # 화면 앱 시각은 ms 로 잘려 B 시계로 옮겨진다. 받은 시각보다 조금 뒤로 찍혀도 앞선 줄로 본다


class Trace:
    def __init__(self, rows, commands, counts, clocks):
        self.rows, self.commands, self.counts, self.clocks = rows, commands, counts, clocks


def _extra(line):
    return (line or {}).get("extra") or {}


def _session_of(line):
    session = line.get("session") or _extra(line).get("session")
    if session is None and line.get("utt"):
        session = line["utt"].split("/", 1)[0]
    return session


def _add(*parts):
    return None if any(p is None for p in parts) else round(sum(parts), 1)


def _minus(value, offset):
    return None if value is None or offset is None else round(value - offset, 1)


def _translated(got):
    """옮기는 발화인가. 수신 판정이 정한 값이고 앞 세 줄에 있다. 셋 다 없으면 None."""
    return next((_extra(got[s])["translate"] for s in ("mqtt_recv", "play_cmd", "mt_start")
                 if s in got and "translate" in _extra(got[s])), None)


def _utterance_row(utt, listener, got, speaker, pub, clocks, caption_at):
    session, turn, sender, index = utt.split("/")
    speech, asr = speaker.get("speech_end"), speaker.get("asr_done")
    recv = got.get("mqtt_recv")
    play_cmd, mt_start, first_in = got.get("play_cmd"), got.get("mt_start"), got.get("tts_first_in")
    first_audio, play_start, play_done = got.get("tts_first_audio"), got.get("play_start"), got.get("play_done")

    translate = _translated(got)
    stt, pub_ms = mono_ms(speech, asr), mono_ms(asr, pub)
    net_raw = wall_ms(pub, recv)
    net = _minus(net_raw, clocks.offset(sender, listener)) if listener is not None else None
    listen = mono_ms(recv, play_start)
    return {
        "utt": utt, "session": session, "turn": int(turn), "index": int(index), "speaker": sender, "listener": listener,
        "translate": translate, "stt": stt, "pub": pub_ms, "net": net, "net_raw": net_raw,
        "to_b": mono_ms(recv, play_cmd), "wait": mono_ms(play_cmd, mt_start),
        "mt_first": mono_ms(mt_start, got.get("mt_first_fragment")),
        "mt_clause": mono_ms(mt_start, first_in) if translate else None,
        "tts_first": mono_ms(first_in, first_audio), "hold": mono_ms(first_audio, play_start), "listen": listen,
        "audio": mono_ms(play_start, play_done),
        "to_tts": _add(stt, pub_ms, net, mono_ms(recv, first_audio)),
        "total": _add(stt, pub_ms, net, listen), "total_raw": wall_ms(speech, play_start),
        "caption": mono_ms(play_cmd, caption_at), "audio_s": _extra(play_done).get("audio_s"),
        "starved": _extra(play_done).get("starved"),
    }


def _listener_status(listener, got):
    """(상태, 잃은 줄 이름). 듣는 단말 쪽만 본다."""
    if not got:
        return "no_recv", ["mqtt_recv"]
    if "mqtt_recv" not in got and "mqtt_drop" in got:
        return f"mqtt_drop:{_extra(got['mqtt_drop']).get('reason')}", []
    if "dropped" in got:
        return f"dropped:{_extra(got['dropped']).get('reason')}", []
    expected = LISTENER_STAGES + (MT_STAGES if _translated(got) else ())
    lost = [s for s in expected if s not in got]
    return ("missing" if lost else "ok"), lost


def _utterances(lines, clocks):
    by_utt, by_local, devices, utts = defaultdict(dict), defaultdict(dict), defaultdict(set), set()
    captions = {}
    for line in lines:
        session, stage, device = _session_of(line), line["stage"], line["device"]
        if session is not None:
            devices[session].add(device)
        if line.get("utt") and stage in UTT_STAGES:
            utts.add(line["utt"])
            by_utt[line["utt"], device].setdefault(stage, line)
        if line.get("local_id"):
            by_local[device, line["local_id"]].setdefault(stage, line)
        if stage == "client_state" and _extra(line).get("type") == "utterance":
            captions.setdefault((device, _extra(line).get("seq")), line)

    rows, lost_lines, used_local = [], set(), set()
    for utt in sorted(utts):
        session, _, sender, _ = utt.split("/")
        pub = by_utt[utt, sender].get("mqtt_pub")
        speaker = by_local[sender, pub.get("local_id")] if pub is not None else {}
        if pub is not None:
            used_local.add((sender, pub.get("local_id")))
        speaker_lost = (["mqtt_pub"] if pub is None else []) + [s for s in SPEAKER_STAGES if s not in speaker]
        listeners = sorted(devices[session] - {sender}) or [None]
        for listener in listeners:
            got = by_utt[utt, listener] if listener is not None else {}
            status, lost = _listener_status(listener, got) if listener is not None else ("ok", [])
            push = got.get("screen_push")
            caption = captions.get((listener, _extra(push).get("seq"))) if push is not None else None
            row = _utterance_row(utt, listener, got, speaker, pub, clocks, caption)
            row["missing"] = [f"{sender}:{s}" for s in speaker_lost] + [f"{listener}:{s}" for s in lost]
            row["status"] = "missing" if status == "ok" and row["missing"] else status
            lost_lines |= {(sender, s, utt) for s in speaker_lost} | {(listener, s, utt) for s in lost}
            rows.append(row)
    unsent = sum(1 for key, stages in by_local.items() if "asr_done" in stages and key not in used_local)
    rows.sort(key=lambda r: (r["session"], r["turn"], r["index"], r["listener"] or ""))
    return rows, Counter(stage for _, stage, _ in lost_lines), unsent, len(utts)


def _near(candidates, line, *, before=False):
    """line 에서 가장 가까운 줄 하나. before 면 앞쪽, 아니면 뒤쪽만 COMMAND_WINDOW_MS 안에서 본다."""
    best, best_gap = None, COMMAND_WINDOW_MS + 1
    for other in candidates:
        gap = (line["mono_ns"] - other["mono_ns"] if before else other["mono_ns"] - line["mono_ns"]) / 1e6
        if -CLIENT_SLACK_MS * before <= gap < best_gap and abs(gap) < best_gap:
            best, best_gap = other, abs(gap)
    return best


def _commands(lines, clocks):
    by_stage = defaultdict(list)
    for line in lines:
        if line["stage"] in ("client_cmd", "client_state", "client_ws", "screen_cmd", "screen_result", "floor_pub",
                             "floor_recv", "mic_open"):
            by_stage[line["stage"], line["device"]].append(line)
    logging_screens = {device for stage, device in by_stage if stage.startswith("client_")}

    out = []
    screen_cmds = [x for (stage, _), group in by_stage.items() if stage == "screen_cmd" for x in group]
    for cmd in sorted(screen_cmds, key=lambda x: x["wall_ms"]):
        device, ex = cmd["device"], _extra(cmd)
        cmd_id, kind = ex.get("cmd_id"), ex.get("kind")
        same_id = lambda stage: [x for x in by_stage[stage, device] if _extra(x).get("cmd_id") == cmd_id]  # noqa: E731
        client = _near(same_id("client_cmd"), cmd, before=True)
        result = _near(same_id("screen_result"), cmd)
        accepted = _extra(result).get("accepted") if result is not None else None
        row = {"device": device, "session": _session_of(cmd), "cmd_id": cmd_id, "kind": kind, "target": ex.get("target"),
               "dropped": ex.get("dropped"), "accepted": accepted, "reason": _extra(result).get("reason"),
               "ws_up": mono_ms(client, cmd), "judge": None, "floor_net": None, "to_mic": None, "cmd_total": None}
        lost = []
        if client is None and device in logging_screens:
            lost.append(f"{device}:client_cmd")
        if ex.get("dropped") is None and result is None:
            lost.append(f"{device}:screen_result")
        if accepted:
            lost += _follow(row, cmd, by_stage, clocks, device)
        row["missing"] = lost
        out.append(row)
    return out


def _follow(row, cmd, by_stage, clocks, device):
    """받아들인 명령 하나를 floor_pub 부터 마이크까지 따라간다. 잃은 줄 이름을 돌려준다."""
    floors = by_stage["floor_pub", device]
    if row["target"] is not None:
        floors = [x for x in floors if _extra(x).get("target") == row["target"]]
    floor = _near(floors, cmd)
    if floor is None:
        return [f"{device}:floor_pub"]
    row["judge"] = mono_ms(cmd, floor)
    if _extra(floor).get("kind") != "grant":
        row["cmd_total"] = _add(row["ws_up"] or 0, row["judge"])
        return []
    target = _extra(floor).get("target")
    row["target"] = target
    lost, recv = [], None
    if target != device:
        recv = next((x for x in by_stage["floor_recv", target]
                     if (_extra(x).get("epoch"), _extra(x).get("seq")) == (_extra(floor).get("epoch"), _extra(floor).get("seq"))), None)
        if recv is None:
            lost.append(f"{target}:floor_recv")
        else:
            row["floor_net"] = _minus(wall_ms(floor, recv), clocks.offset(device, target))
    mic = next((x for x in by_stage["mic_open", target]
                if (x.get("session"), x.get("turn")) == (floor.get("session"), floor.get("turn"))), None)
    if mic is None:
        lost.append(f"{target}:mic_open")
    else:
        row["to_mic"] = mono_ms(floor if target == device else recv, mic)
    parts = (row["judge"], row["to_mic"]) if target == device else (row["judge"], row["floor_net"], row["to_mic"])
    row["cmd_total"] = _add(row["ws_up"] or 0, *parts)
    return lost


def build(lines, session=None):
    """줄 목록 → Trace. session 을 주면 그 세션 줄만 본다."""
    if session is not None:
        lines = [x for x in lines if _session_of(x) == session]
    clocks = clock_mod.estimate(lines)
    rows, lost, unsent, utterances = _utterances(lines, clocks)
    commands = _commands(lines, clocks)
    counts = {
        "devices": sorted({x["device"] for x in lines}),
        "sessions": sorted({s for s in map(_session_of, lines) if s}),
        "lines": len(lines),
        "utterances": utterances,
        "rows": len(rows),
        "complete": sum(1 for r in rows if r["status"] == "ok"),
        "rows_with_missing": sum(1 for r in rows if r["missing"]),
        "lines_missing": dict(lost),
        "not_played": dict(Counter(r["status"] for r in rows if r["status"].startswith(("mqtt_drop:", "dropped:")))),
        "sentences_unsent": unsent,
        "mqtt_unsent": sum(1 for x in lines if x["stage"] == "mqtt_unsent"),
        "commands": len(commands),
        "commands_with_missing": sum(1 for c in commands if c["missing"]),
    }
    return Trace(rows, commands, counts, clocks)
