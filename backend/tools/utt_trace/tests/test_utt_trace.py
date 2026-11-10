# test_utt_trace.py: 여러 단말의 계측 줄을 모아 구간 표를 내는 도구 — 브로커·모델 없이 (S15P31E111-183)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/tools/utt_trace -q
#
# 줄은 손으로 만든다. 참 시각 t(ms) 하나를 두고 단말마다 mono 시작점과 벽시계 어긋남을 다르게 준다.
# 그래서 단말 사이를 mono 로 빼면 터무니없는 값이 나오고, 벽시계로 그대로 빼면 어긋남만큼 틀린다.

import json

import pytest

from tools.utt_trace import clock, cost, lines, report, rows

S = "s-1"
MOD, SPK, LIS = "ssafy-01", "ssafy-02", "ssafy-03"  # 진행자 ko · 말하는 참여자 ko · 듣는 참여자 en
MONO0 = {MOD: 5_000_000_000, SPK: 10_000_000_000, LIS: 999_000_000_000}
WALL0 = 1_793_000_000_000
UTT = f"{S}/4/{SPK}/1"


def ln(who, stage, t, utt=None, local_id=None, session=None, turn=None, skew=None, **extra):
    wall_skew = (skew or {}).get(who, 0)
    if utt and session is None:
        session, turn = utt.split("/")[0], int(utt.split("/")[1])
    return {"v": 2, "device": who, "stage": stage, "mono_ns": MONO0[who] + int(t * 1_000_000),
            "wall_ms": WALL0 + int(t) + wall_skew, "session": session, "turn": turn, "utt": utt, "local_id": local_id,
            "extra": extra}


def speaker_lines(t=0, utt=UTT, local_id="L1", device=SPK, skew=None):
    turn = int(utt.split("/")[1])
    return [ln(device, "speech_end", t, local_id=local_id, session=S, turn=turn, skew=skew),
            ln(device, "asr_done", t + 700, local_id=local_id, session=S, turn=turn, skew=skew, chars=8),
            ln(device, "mqtt_pub", t + 702, utt, local_id, skew=skew, msg_id="m", rc=0)]


def listener_lines(device, translate, t=0, utt=UTT, skew=None):
    r = t + 702 + 10  # 한쪽 10 ms
    out = [ln(device, "mqtt_recv", r, utt, skew=skew, msg_id="m", translate=translate),
           ln(device, "play_cmd", r + 1, utt, skew=skew, translate=translate),
           ln(device, "mt_start", r + 3, utt, skew=skew, translate=translate)]
    if translate:
        out += [ln(device, "mt_first_fragment", r + 503, utt, skew=skew),
                ln(device, "mt_done", r + 803, utt, skew=skew, chars=9)]
    out += [ln(device, "tts_first_in", r + 1003, utt, skew=skew, chars=4),
            ln(device, "tts_first_audio", r + 1403, utt, skew=skew),
            ln(device, "play_start", r + 1703, utt, skew=skew, from_cmd_ms=1702),
            ln(device, "play_done", r + 3703, utt, skew=skew, audio_s=2.0, clauses=1, held_clauses=1, starved=0)]
    return out


def floor_lines(skew=None):
    """진행자 → 참여자 방향. 쪽마다 10 ms. 발화와 합쳐 시계 차를 재는 자료다."""
    out = [ln(MOD, "floor_pub", -100, session=S, turn=4, skew=skew, epoch="e1", seq=9, kind="grant", target=SPK)]
    for device in (SPK, LIS):
        out.append(ln(device, "floor_recv", -90, session=S, turn=4, skew=skew, epoch="e1", seq=9, kind="grant",
                      target=SPK, sender=MOD))
    return out


REPLY = f"{S}/5/{LIS}/1"


def base(skew=None):
    """ssafy-02 가 한 문장을 말했다. ssafy-03 은 듣기만 했다. 돌아오는 방향이 없어 ssafy-03 의 시계 차는 못 잰다."""
    return floor_lines(skew) + speaker_lines(skew=skew) + listener_lines(MOD, False, skew=skew) + listener_lines(LIS, True, skew=skew)


def reply(*hearers, skew=None):
    """ssafy-03 이 한 문장을 말했다. 돌아오는 방향이 생긴다."""
    out = speaker_lines(t=10_000, utt=REPLY, local_id="L2", device=LIS, skew=skew)
    for hearer in hearers:
        out += listener_lines(hearer, False, t=10_000, utt=REPLY, skew=skew)
    return out


def full(skew=None):
    return base(skew) + reply(MOD, SPK, skew=skew)


def row_of(trace, listener, utt=UTT):
    [found] = [r for r in trace.rows if r["utt"] == utt and r["listener"] == listener]
    return found


# ---- 파일 읽기 ------------------------------------------------------------


def write(tmp_path, name, *raw):
    path = tmp_path / name
    path.write_text("\n".join(raw) + "\n", encoding="utf-8")
    return path


LINE = ln(SPK, "mic_open", 0, session=S, turn=1)


def test_load_reads_a_bare_json_line(tmp_path):
    got = lines.load([write(tmp_path, "a", json.dumps(LINE))])
    assert got.lines == [LINE] and got.bad == 0


def test_load_reads_a_logship_line(tmp_path):
    raw = json.dumps({"ts": "x", "host": SPK, "kind": "log", "unit": "e111-backend.service", "msg": json.dumps(LINE)})
    assert lines.load([write(tmp_path, "a", raw)]).lines == [LINE]


def test_load_reads_a_journalctl_json_line(tmp_path):
    raw = json.dumps({"__CURSOR": "c", "MESSAGE": json.dumps(LINE), "_PID": "1"})
    assert lines.load([write(tmp_path, "a", raw)]).lines == [LINE]


def test_load_reads_a_journalctl_short_line(tmp_path):
    raw = "2026-11-06T12:00:00+0900 ssafy-02 e111-backend[123]: " + json.dumps(LINE)
    assert lines.load([write(tmp_path, "a", raw)]).lines == [LINE]


def test_load_counts_human_lines_apart_from_broken_ones(tmp_path):
    path = write(tmp_path, "a", "보냄 #1: 8자", json.dumps({"kind": "status", "temp_c": 50}), '{"v":2,"device":"ssafy-02","sta',
                 json.dumps(LINE))
    got = lines.load([path])
    assert got.lines == [LINE]
    assert (got.other, got.bad) == (2, 1)


def test_load_drops_exact_duplicates_and_counts_them(tmp_path):
    """운반기는 죽었다 살아나면 같은 줄을 또 붙일 수 있다 (e111-logship 머리)."""
    path = write(tmp_path, "a", json.dumps(LINE), json.dumps(LINE))
    got = lines.load([path, path])
    assert got.lines == [LINE] and got.duplicates == 3


def test_load_tells_a_v1_line_is_still_a_line(tmp_path):
    v1 = {"v": 1, "device": SPK, "stage": "mqtt_pub", "mono_ns": 1, "wall_ms": 2, "utt": UTT, "local_id": None, "extra": {}}
    got = lines.load([write(tmp_path, "a", json.dumps(v1))])
    assert got.lines == [v1]


# ---- 시계 ------------------------------------------------------------------


def test_clock_estimates_the_offset_from_both_directions():
    skew = {LIS: 5000, MOD: -300}
    clocks = clock.estimate(full(skew))
    assert clocks.offset(MOD, LIS) == pytest.approx(5300, abs=1)
    assert clocks.offset(LIS, MOD) == pytest.approx(-5300, abs=1)
    [pair] = [p for p in clocks.pairs if {p["a"], p["b"]} == {MOD, LIS}]
    assert pair["half_rtt_ms"] == pytest.approx(10, abs=1)


def test_clock_goes_through_a_third_device_when_two_never_talked_back():
    """ssafy-03 의 말을 진행자만 받았다. ssafy-02 와의 차는 진행자를 거쳐 잰다."""
    skew = {LIS: 5000, SPK: 200}
    clocks = clock.estimate(base(skew) + reply(MOD, skew=skew))
    assert not [p for p in clocks.pairs if {p["a"], p["b"]} == {SPK, LIS}]
    assert clocks.offset(SPK, LIS) == pytest.approx(4800, abs=2)


def test_clock_of_a_device_that_only_listened_is_unknown():
    """참여자가 듣기만 하면 그 단말에서 나가는 메시지가 없다. 짐작하지 않고 비운다."""
    assert clock.estimate(base({LIS: 5000})).offset(MOD, LIS) is None


def test_clock_uses_the_quietest_sample():
    """앞 발화에 밀려 늦게 받은 표본은 시계 차가 아니다. 쪽마다 제일 짧은 값을 쓴다."""
    out = full({LIS: 1000})
    out += [ln(MOD, "floor_pub", 500, session=S, turn=4, epoch="e1", seq=10, kind="x", target=None),
            ln(LIS, "floor_recv", 2500, session=S, turn=4, skew={LIS: 1000}, epoch="e1", seq=10, kind="x", target=None, sender=MOD)]
    assert clock.estimate(out).offset(MOD, LIS) == pytest.approx(1000, abs=1)


def test_clock_is_unknown_when_only_one_way_was_seen():
    assert clock.estimate(speaker_lines() + listener_lines(MOD, False)).offset(SPK, MOD) is None


def test_clock_of_a_device_with_itself_is_zero():
    assert clock.estimate(full()).offset(SPK, SPK) == 0


# ---- 구간 ------------------------------------------------------------------


def test_segments_of_a_translated_utterance():
    trace = rows.build(full())
    r = row_of(trace, LIS)
    assert r["status"] == "ok" and r["missing"] == []
    assert (r["stt"], r["pub"]) == (700, 2)
    assert r["net"] == pytest.approx(10, abs=1)
    assert (r["to_b"], r["wait"], r["mt_first"], r["mt_clause"], r["tts_first"]) == (1, 2, 500, 1000, 400)
    assert (r["hold"], r["listen"], r["audio"]) == (300, 1703, 2000)
    assert r["total"] == pytest.approx(700 + 2 + 10 + 1703, abs=1)
    assert r["to_tts"] == pytest.approx(700 + 2 + 10 + 1403, abs=1)


def test_an_untranslated_utterance_has_no_mt_segments_and_is_not_missing_them():
    r = row_of(rows.build(full()), MOD)
    assert r["status"] == "ok" and r["missing"] == []
    assert r["mt_first"] is None
    assert r["listen"] == 1703


def test_a_listener_never_hears_itself():
    trace = rows.build(base())
    assert {r["listener"] for r in trace.rows} == {MOD, LIS}


def test_one_row_per_listener_so_a_second_listener_is_not_lost():
    """tools/e2e_demo/report.py 는 발화 키마다 첫 줄만 남겨 듣는 단말 하나만 보였다."""
    trace = rows.build(base())
    assert len(trace.rows) == 2 and trace.counts["utterances"] == 1


def test_a_wrong_clock_changes_the_raw_total_but_not_the_corrected_one():
    plain = row_of(rows.build(full()), LIS)
    skewed = row_of(rows.build(full({LIS: 5000})), LIS)
    assert skewed["total_raw"] == plain["total_raw"] + 5000
    assert skewed["total"] == pytest.approx(plain["total"], abs=1)
    assert skewed["net_raw"] == plain["net_raw"] + 5000
    assert skewed["net"] == pytest.approx(plain["net"], abs=1)


def test_mono_clocks_of_two_devices_are_never_subtracted():
    r = row_of(rows.build(full()), LIS)
    assert abs(r["total"]) < 10_000, "단말마다 mono 시작점이 다르다. 빼면 수백 초가 나온다"


def test_without_the_clock_the_corrected_total_is_empty_not_guessed():
    r = row_of(rows.build(base()), LIS)  # ssafy-03 은 듣기만 했다
    assert r["net"] is None and r["total"] is None
    assert r["total_raw"] is not None and r["listen"] == 1703


def test_a_caption_segment_is_counted_when_the_screen_logged_it():
    out = full() + [ln(LIS, "screen_push", 713, UTT, seq=5),
                    ln(LIS, "client_state", 763, session=S, type="utterance", seq=5, from_device=SPK)]
    assert row_of(rows.build(out), LIS)["caption"] == 50


def test_no_screen_app_is_not_a_missing_line():
    assert row_of(rows.build(full()), LIS)["missing"] == []


# ---- 잃은 줄 --------------------------------------------------------------

LISTENER_STAGES = ["mqtt_recv", "play_cmd", "mt_start", "mt_first_fragment", "mt_done", "tts_first_in", "tts_first_audio",
                   "play_start", "play_done"]
AFFECTS = {
    "mqtt_recv": "net", "play_cmd": "to_b", "mt_start": "mt_first", "mt_first_fragment": "mt_first",
    "mt_done": None, "tts_first_in": "tts_first", "tts_first_audio": "hold", "play_start": "total", "play_done": "audio",
}


@pytest.mark.parametrize("stage", LISTENER_STAGES)
def test_removing_one_listener_line_is_reported_as_missing(stage):
    out = [x for x in full() if not (x["device"] == LIS and x["stage"] == stage)]
    trace = rows.build(out)
    r = row_of(trace, LIS)
    assert r["status"] == "missing" and r["missing"] == [f"{LIS}:{stage}"]
    if AFFECTS[stage]:
        assert r[AFFECTS[stage]] is None
    assert row_of(trace, MOD)["status"] == "ok", "다른 단말의 행은 멀쩡해야 한다"
    assert trace.counts["lines_missing"] == {stage: 1}


@pytest.mark.parametrize("stage, affected", [("speech_end", "stt"), ("asr_done", "pub")])
def test_removing_one_speaker_line_is_reported_on_every_listener_row(stage, affected):
    out = [x for x in full() if not (x["device"] == SPK and x["stage"] == stage)]
    trace = rows.build(out)
    for listener in (MOD, LIS):
        r = row_of(trace, listener)
        assert f"{SPK}:{stage}" in r["missing"]
        assert r[affected] is None and r["total"] is None


def test_removing_mqtt_pub_cannot_tie_the_speaker_lines_and_says_so():
    out = [x for x in full() if not (x["device"] == SPK and x["stage"] == "mqtt_pub")]
    trace = rows.build(out)
    r = row_of(trace, LIS)
    assert set(r["missing"]) == {f"{SPK}:mqtt_pub", f"{SPK}:speech_end", f"{SPK}:asr_done"}
    assert r["listen"] == 1703, "듣는 단말 구간은 그대로 난다"
    assert trace.counts["sentences_unsent"] == 1, "이어 줄 키가 없어 안 보낸 문장으로 센다"


def test_a_listener_with_no_line_for_the_utterance_is_reported():
    out = [x for x in full() if not (x["device"] == LIS and x["utt"] == UTT)]
    r = row_of(rows.build(out), LIS)
    assert r["status"] == "no_recv"
    assert r["missing"] == [f"{LIS}:mqtt_recv"]


def test_a_device_with_no_line_in_the_session_is_not_expected():
    out = [x for x in base() if x["device"] != LIS]
    assert {r["listener"] for r in rows.build(out).rows} == {MOD}


def test_an_utterance_the_listener_dropped_is_not_a_lost_line():
    out = [x for x in full() if not (x["device"] == LIS and x["utt"] == UTT)]
    out.append(ln(LIS, "mqtt_drop", 712, UTT, msg_id="m", reason="other_session"))
    r = row_of(rows.build(out), LIS)
    assert r["status"] == "mqtt_drop:other_session" and r["missing"] == []


def test_a_duplicate_after_a_recv_keeps_the_row_ok():
    out = full() + [ln(LIS, "mqtt_drop", 720, UTT, msg_id="m", reason="duplicate")]
    assert row_of(rows.build(out), LIS)["status"] == "ok"


def test_a_play_b_dropped_is_not_a_lost_line():
    out = [x for x in listener_lines(LIS, True) if x["stage"] in ("mqtt_recv", "play_cmd")]
    out += floor_lines() + speaker_lines() + listener_lines(MOD, False)
    out.append(ln(LIS, "dropped", 900, UTT, reason="not_ready"))
    assert "play_done" not in [x["stage"] for x in out if x["device"] == LIS]
    r = row_of(rows.build(out), LIS)
    assert r["status"] == "dropped:not_ready" and r["missing"] == []


def test_a_sentence_a_never_sent_is_counted():
    out = full() + [ln(SPK, "asr_done", 5000, local_id="late", session=S, turn=4, chars=3)]
    assert rows.build(out).counts["sentences_unsent"] == 1


def test_session_filter_keeps_only_that_session():
    other = f"s-2/1/{SPK}/1"
    out = base() + speaker_lines(utt=other, local_id="L9")
    for line in out[-3:]:
        line["session"] = "s-2"
    assert {r["session"] for r in rows.build(out, session=S).rows} == {S}


# ---- 명령 ------------------------------------------------------------------


def command_lines(cmd_id="c-1", kind="floor.grant", target=SPK, skew=None):
    return [ln(MOD, "client_cmd", -130, session=S, skew=skew, cmd_id=cmd_id, type=kind, device=target),
            ln(MOD, "screen_cmd", -120, session=S, skew=skew, cmd_id=cmd_id, kind=kind, target=target),
            ln(MOD, "screen_result", -105, session=S, skew=skew, cmd_id=cmd_id, accepted=True, reason=None),
            ln(SPK, "mic_open", -50, session=S, turn=4, skew=skew, open_ms=30.0)]


def test_a_grant_is_followed_from_the_screen_to_the_mic():
    trace = rows.build(base() + command_lines())
    [c] = trace.commands
    assert (c["device"], c["cmd_id"], c["kind"], c["target"], c["accepted"]) == (MOD, "c-1", "floor.grant", SPK, True)
    assert c["missing"] == []
    assert (c["ws_up"], c["judge"], c["to_mic"]) == (10, 20, 40)
    assert c["floor_net"] == pytest.approx(10, abs=1)
    assert c["cmd_total"] == pytest.approx(80, abs=1)


def test_a_moderator_toggle_opens_its_own_mic_without_mqtt():
    out = [ln(MOD, "screen_cmd", 0, session=S, cmd_id="c-1", kind="floor.moderator_speak", target=None),
           ln(MOD, "screen_result", 1, session=S, cmd_id="c-1", accepted=True, reason=None),
           ln(MOD, "floor_pub", 2, session=S, turn=7, epoch="e1", seq=1, kind="grant", target=MOD),
           ln(MOD, "mic_open", 40, session=S, turn=7, open_ms=30.0)]
    [c] = rows.build(out).commands
    assert (c["target"], c["judge"], c["to_mic"], c["floor_net"]) == (MOD, 2, 38, None)
    assert c["missing"] == [] and c["cmd_total"] == 40


def test_a_rejected_command_expects_nothing_after_it():
    out = [ln(MOD, "screen_cmd", 0, session=S, cmd_id="c-1", kind="floor.grant", target=SPK),
           ln(MOD, "screen_result", 1, session=S, cmd_id="c-1", accepted=False, reason="not_in_queue")]
    [c] = rows.build(out).commands
    assert c["accepted"] is False and c["reason"] == "not_in_queue" and c["missing"] == []


def test_a_command_with_a_lost_mic_line_says_so():
    out = [x for x in base() + command_lines() if x["stage"] != "mic_open"]
    [c] = rows.build(out).commands
    assert c["missing"] == [f"{SPK}:mic_open"] and c["cmd_total"] is None


def test_a_cmd_id_used_again_after_a_reload_is_not_mixed_up():
    """화면 앱을 다시 띄우면 cmd_id 가 c-1 부터 다시 간다. 가까운 줄끼리 잇는다."""
    second = [ln(MOD, "client_cmd", 60_000, session=S, cmd_id="c-1", type="session.end"),
              ln(MOD, "screen_cmd", 60_010, session=S, cmd_id="c-1", kind="session.end", target=None),
              ln(MOD, "screen_result", 60_020, session=S, cmd_id="c-1", accepted=True, reason=None),
              ln(MOD, "floor_pub", 60_030, session=S, turn=4, epoch="e1", seq=20, kind="session_end", target=None)]
    trace = rows.build(base() + command_lines() + second)
    first, last = trace.commands
    assert (first["kind"], first["ws_up"]) == ("floor.grant", 10)
    assert (last["kind"], last["ws_up"], last["judge"]) == ("session.end", 10, 20)


def test_a_screen_app_that_never_logged_is_not_a_missing_line():
    out = [x for x in base() + command_lines() if x["stage"] != "client_cmd"]
    [c] = rows.build(out).commands
    assert c["missing"] == [] and c["ws_up"] is None


# ---- 표 ---------------------------------------------------------------------


def test_percentile_is_the_nearest_rank():
    values = list(range(1, 101))
    assert report.percentile(values, 50) == 50 and report.percentile(values, 95) == 95
    assert report.percentile([7], 95) == 7


def test_summary_excludes_empty_values_and_counts_them():
    s = report.summary([1, None, 3, None])
    assert s == {"n": 2, "p50": 1, "p95": 3, "min": 1, "max": 3}
    assert report.summary([None])["n"] == 0


def test_markdown_shows_p50_p95_and_the_lost_lines():
    out = [x for x in full() if not (x["device"] == LIS and x["stage"] == "play_start")]
    md = report.markdown(rows.build(out))
    assert "p50" in md and "p95" in md
    assert "잃은 줄" in md and f"{LIS}:play_start" in md
    assert UTT in md
    assert "| total |" in md and "| stt |" in md


def test_markdown_warns_when_the_clock_is_unknown():
    md = report.markdown(rows.build(base()))
    assert "시계 차를 못 쟀다" in md and LIS in md


def test_markdown_shows_the_clock_table():
    md = report.markdown(rows.build(full({LIS: 5000})))
    assert "시계 차" in md and "5000" in md


def test_main_writes_the_table_and_the_rows(tmp_path, capsys):
    a = tmp_path / f"{SPK}.jsonl"
    b = tmp_path / f"{LIS}.jsonl"
    every = base()
    a.write_text("".join(json.dumps(x) + "\n" for x in every if x["device"] != LIS), encoding="utf-8")
    b.write_text("".join(json.dumps(x) + "\n" for x in every if x["device"] == LIS) + "사람용 줄\n", encoding="utf-8")
    report.main([str(a), str(b), "--out", str(tmp_path / "out")])
    assert "| total |" in capsys.readouterr().out
    got = [json.loads(x) for x in (tmp_path / "out" / "rows.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {r["listener"] for r in got} == {MOD, LIS}
    counts = json.loads((tmp_path / "out" / "counts.json").read_text(encoding="utf-8"))
    assert counts["complete"] == 2 and counts["other_lines"] == 1
    assert (tmp_path / "out" / "table.md").exists()


def test_the_tool_needs_only_the_standard_library():
    import subprocess
    import sys
    from pathlib import Path

    backend = Path(__file__).resolve().parents[3]
    code = ("import sys; sys.modules['paho'] = None; sys.modules['aiohttp'] = None;"
            "import tools.utt_trace.report")
    subprocess.run([sys.executable, "-c", code], cwd=backend, check=True)


def test_a_client_stamp_just_after_the_server_stamp_is_still_tied():
    """화면 앱 시각은 ms 로 잘려 B 시계로 옮겨진다. localhost 에서는 받은 시각보다 조금 뒤로 찍힐 수 있다."""
    out = [ln(MOD, "client_cmd", 1.0, session=S, cmd_id="c-1", type="session.end"),
           ln(MOD, "screen_cmd", 0.2, session=S, cmd_id="c-1", kind="session.end", target=None),
           ln(MOD, "screen_result", 0.3, session=S, cmd_id="c-1", accepted=False, reason="no_session")]
    [c] = rows.build(out).commands
    assert c["missing"] == [] and c["ws_up"] == pytest.approx(-0.8, abs=0.01)


# ---- 비용 ------------------------------------------------------------------


def sized(who, n, size=200):
    return [{"v": 2, "device": who, "stage": "mqtt_pub", "mono_ns": i, "wall_ms": 0, "utt": f"s/1/{who}/{i}", "extra": {"p": "x" * size}}
            for i in range(n)]


def test_log_size_gives_lines_and_bytes_per_utterance():
    every = sized(SPK, 6) + [{**x, "stage": "mqtt_recv"} for x in sized(LIS, 18)]
    got = cost.log_size(every)
    assert got["utterances"] == 6
    assert got["devices"][SPK]["lines_per_utterance"] == 1
    assert got["devices"][LIS]["lines_per_utterance"] == 3
    assert got["lines_per_utterance"] == 4
    assert got["bytes_per_utterance"] == pytest.approx(got["devices"][SPK]["bytes_per_utterance"] + got["devices"][LIS]["bytes_per_utterance"])


def test_daily_estimate_scales_one_device_and_the_days_until_the_cap():
    got = cost.daily(bytes_per_utterance=1000, per_hour=360, hours=8, cap_mb=200)
    assert got["utterances_per_day"] == 2880
    assert got["mb_per_day"] == pytest.approx(2.88)
    assert got["days_to_cap"] == pytest.approx(200 / 2.88)


def test_the_event_benchmark_runs_on_and_off():
    got = cost.bench_event(n=200)
    assert got["off_ns"]["p50"] > 0 and got["on_pipe_us"]["p50"] > 0
    assert got["line_bytes"] > 50


def test_the_pull_benchmark_runs_with_and_without_marks():
    got = cost.bench_pull(n=200)
    assert got["unwatched_ns"]["p50"] > 0 and got["watched_ns"]["p50"] > 0


# ---- 실제 회차를 돌려 보고 찾은 것 ---------------------------------------------


def test_two_screen_lines_in_the_same_millisecond_are_not_duplicates(tmp_path):
    """화면 앱 줄은 ms 로 찍혀 한 묶음에서 시각이 같을 수 있다. 칸이 다르면 다른 줄이다 (첫 mock 회차에서 26줄을 잃었다)."""
    a = ln(MOD, "client_state", 0, session=S, type="device.info")
    b = ln(MOD, "client_state", 0, session=S, type="connection.status")
    got = lines.load([write(tmp_path, "a", json.dumps(a), json.dumps(b))])
    assert got.lines == [a, b] and got.duplicates == 0


def test_mt_clause_is_empty_for_an_untranslated_utterance():
    assert row_of(rows.build(full()), MOD)["mt_clause"] is None
    assert row_of(rows.build(full()), LIS)["mt_clause"] == 1000


def test_each_row_says_whether_it_was_translated():
    trace = rows.build(full())
    assert row_of(trace, LIS)["translate"] is True and row_of(trace, MOD)["translate"] is False


def test_markdown_splits_the_main_metric_by_translation():
    md = report.markdown(rows.build(full()))
    assert "| 옮김 |" in md and "| 그대로 |" in md


def test_negative_zero_is_not_shown():
    assert report._fmt(-0.2) == "0"
