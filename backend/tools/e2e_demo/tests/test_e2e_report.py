# test_e2e_report.py: 계측 로그를 세고 잇는 부분 — 브로커·모델 없이 (S15P31E111-141)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/tools/e2e_demo -q
#
# 줄은 손으로 만든다. "참 시각" t(ms) 하나를 두고 단말마다 mono 시작점과 벽시계 어긋남을 다르게 준다.
# 그래서 단말 사이를 mono 로 빼면 엉뚱한 값이 나오고, 벽시계로 빼면 어긋남(LIS_SKEW)만큼 더해진다.

import io
import json
import math
import struct

import pytest

from contract.eventlog import EventLog
from tools.e2e_demo import audio_span, report
from tools.e2e_demo.common import DemoLog, settings

S = "e2e-1"
SPK, LIS = "ssafy-01", "ssafy-03"
MONO0 = {SPK: 10_000_000_000, LIS: 999_000_000_000}  # 단말마다 다른 mono 시작점 (ns)
WALL0 = 1_793_000_000_000
LIS_SKEW = 5  # 듣는 쪽 벽시계가 5ms 빠르다


def ln(device, stage, t, utt=None, local_id=None, **extra):
    skew = LIS_SKEW if device == LIS else 0
    return {"v": 1, "device": device, "stage": stage, "mono_ns": MONO0[device] + int(t * 1_000_000),
            "wall_ms": WALL0 + int(t) + skew, "utt": utt, "local_id": local_id, "extra": extra}


def utt(turn, index, session=S):
    return f"{session}/{turn}/{SPK}/{index}"


def speaker_turn(turn, t0, n=1, session=S, wav="ko01.wav"):
    """발언 하나: 말 끝 t0+2000, 문장 n 개. 마지막 문장이 말 끝 700ms 뒤에 확정된다."""
    out = [ln(SPK, "speech_start", t0, session=session, turn=turn, wav=wav, ref="정답"),
           ln(SPK, "speech_end", t0 + 2000, session=session, turn=turn, wav=wav, ref="정답")]
    for i in range(1, n + 1):
        t = t0 + 2000 - 1000 * (n - i) + 700  # 앞 문장은 말 끝 전에 확정된다
        lid = f"L{turn}-{i}"
        out += [ln(SPK, "asr_done", t, local_id=lid, session=session, turn=turn, text=f"문장{i}"),
                ln(SPK, "mqtt_pub", t + 2, utt(turn, i, session), lid, msg_id=f"m{turn}-{i}", rc=0)]
    return out


def listener_utt(u, t_pub):
    """publish 10ms 뒤에 받고(한쪽 10ms), 받은 뒤 3201ms 에 첫 소리."""
    r = t_pub + 10
    return [ln(LIS, "mqtt_recv", r, u, msg_id="x", translate=True),
            ln(SPK, "e2e_ack", t_pub + 20, u, session=S, kind="recv", key="x"),
            ln(LIS, "mt_start", r + 1, u, translate=True),
            ln(LIS, "mt_first_token", r + 501, u),
            ln(LIS, "tts_first_in", r + 2001, u, clause="Please stack it,"),
            ln(LIS, "mt_done", r + 2801, u, text="Please stack it, next to the elevator."),
            ln(LIS, "tts_first_audio", r + 3201, u),
            ln(LIS, "play_done", r + 6000, u, out_start_ms=30.0, out_extra_ms=80.0, out_lead_s=0.2, audio_s=2.5,
               voiced_s=1.9)]


def one_turn():
    return speaker_turn(1, 0) + listener_utt(utt(1, 1), 2702)


# ---------------------------------------------------------------- 구간


def test_one_utterance_segments():
    rows, counts, _ = report.build(one_turn())
    (row,) = rows
    assert row["stt"] == 700  # 말 끝 → STT, 말하는 쪽 mono
    assert row["pub"] == 2
    assert row["net_ntp"] == 10 + LIS_SKEW  # 벽시계라 어긋남이 더해진다
    assert row["net_rtt"] == 10  # 왕복 20 의 절반
    assert row["offset"] == LIS_SKEW
    assert row["wait"] == 1
    assert row["mt_first"] == 500
    assert row["mt_clause"] == 2000
    assert row["tts_first"] == 1200
    assert row["listen"] == 3201
    assert row["mt_all"] == 2800
    assert row["total_ntp"] == 2000 - 2000 + 700 + 2 + 10 + 3201 + LIS_SKEW  # 말 끝 → 첫 소리
    assert row["total_rtt"] == 700 + 2 + 10 + 3201  # 시계를 안 쓰면 어긋남이 없다
    # 말 끝 → 소리 끝: 첫 소리 + pw-cat 띄우기 30 + (앞 무음 0.2초 + 소리 2.5초) + 끝 비우기·끊김 80
    assert row["total_end"] == row["total_ntp"] + 30 + 200 + 2500 + 80
    assert (row["out_start"], row["out_extra"], row["audio_s"], row["voiced_s"]) == (30.0, 80.0, 2.5, 1.9)
    assert (row["wav"], row["ref"], row["text"]) == ("ko01.wav", "정답", "문장1")
    assert row["translation"] == "Please stack it, next to the elevator."
    assert counts == {"turns": 1, "empty_turns": 0, "split_turns": 0, "sent": 1, "received": 1, "lost": 0,
                      "duplicate": 0, "dropped": 0, "played": 1, "failed": 0}


def test_mono_is_not_subtracted_across_devices():
    a, b = ln(SPK, "speech_end", 0), ln(LIS, "tts_first_audio", 100)
    assert report.mono_ms(a, b) is None
    assert report.wall_ms(a, b) == 100 + LIS_SKEW


def test_missing_listener_lines_leave_segments_empty():
    rows, counts, _ = report.build(speaker_turn(1, 0))
    (row,) = rows
    assert row["stt"] == 700
    assert row["net_ntp"] is None and row["listen"] is None and row["total_ntp"] is None and row["total_rtt"] is None
    assert row["total_end"] is None
    assert counts["lost"] == 1 and counts["received"] == 0 and counts["played"] == 0


def test_end_of_sound_needs_pw_cat_times():
    """--play off(노트북)면 play_done 에 out_* 가 없다. 합성이 끝난 때를 소리 끝으로 치지 않는다."""
    lines = one_turn()
    lines[-1] = ln(LIS, "play_done", 8712, utt(1, 1), audio_s=2.5, voiced_s=1.9)
    (row,) = report.build(lines)[0]
    assert row["total_ntp"] == 3918 and row["total_end"] is None


# ---------------------------------------------------------------- 세기


def test_duplicate_receive_counts_once_and_uses_first():
    lines = one_turn() + [ln(LIS, "mqtt_recv", 9000, utt(1, 1), msg_id="x", translate=True)]
    rows, counts, _ = report.build(lines)
    assert counts["duplicate"] == 1 and counts["received"] == 1
    assert rows[0]["net_ntp"] == 10 + LIS_SKEW  # 늦게 온 둘째가 아니라 첫째


def test_split_turn_measures_stt_and_total_on_last_sentence_only():
    lines = speaker_turn(1, 0, n=2)
    lines += listener_utt(utt(1, 1), 1702) + listener_utt(utt(1, 2), 2702)
    rows, counts, _ = report.build(lines)
    first, last = rows
    assert (first["last"], last["last"]) == (False, True)
    assert first["stt"] is None and first["total_ntp"] is None and first["total_rtt"] is None
    assert first["total_end"] is None
    assert last["stt"] == 700
    assert first["listen"] == 3201  # 받는 쪽 구간은 둘 다 잰다
    assert counts["split_turns"] == 1 and counts["sent"] == 2


def test_empty_turn_and_drop_and_failure_are_counted():
    lines = one_turn() + speaker_turn(2, 20_000)[:2]  # 발언 2: 말은 했는데 STT 결과 없음
    lines += [ln(LIS, "mqtt_drop", 30_000, reason="schema", detail="JSON 아님"),
              ln(LIS, "mt_failed", 7000, utt(1, 1), error="EngineError: x")]
    _, counts, _ = report.build(lines)
    assert counts["turns"] == 2 and counts["empty_turns"] == 1
    assert counts["dropped"] == 1 and counts["failed"] == 1


def test_session_filter():
    other = speaker_turn(1, 0, session="e2e-0")
    rows, counts, _ = report.build(one_turn() + other, session=S)
    assert [r["utt"] for r in rows] == [utt(1, 1)]
    assert counts["turns"] == 1
    rows, counts, _ = report.build(one_turn() + other)
    assert counts["turns"] == 2 and counts["sent"] == 2


def test_pings_rtt_and_clock_offset():
    lines = [ln(SPK, "e2e_ping", 100, session=S, seq=1),
             ln(SPK, "e2e_ack", 120, session=S, kind="pong", key=1, peer_wall_ms=WALL0 + 110 + LIS_SKEW),
             ln(SPK, "e2e_ping", 300, session=S, seq=2)]  # 답 없음
    *_, ping_rows = report.build(lines)
    assert [(p["seq"], p["rtt"], p["offset"]) for p in ping_rows] == [(1, 20.0, float(LIS_SKEW)), (2, None, None)]
    assert ping_rows[0]["span"] == [WALL0 + 100, WALL0 + 120]
    assert ping_rows[1]["span"] == [WALL0 + 300, WALL0 + 2300]  # 답이 없으면 기다린 2초까지


def test_quiet_pings_drop_slow_round_trips():
    rows = [{"seq": i, "rtt": r, "offset": o} for i, (r, o) in
            enumerate([(20, -8), (24, -9), (22, -7), (4072, 2018), (None, None)])]
    assert [p["seq"] for p in report.quiet_pings(rows)] == [0, 1, 2]  # 중앙값 23 → 46 이하만
    assert report.quiet_pings([]) == []
    md = report.table([], {k: 0 for k in ("turns", "sent", "received", "lost", "duplicate", "dropped", "played",
                                          "failed", "split_turns", "empty_turns")}, rows)
    assert "| 시계 차 (ms), RTT ≤ 중앙값×2 만 | -8.0 | -9.0 ~ -7.0 | 3 |" in md


# ---------------------------------------------------------------- Wi-Fi 끊김

JOURNAL = """\
2026-10-30T10:00:16.205779+09:00 ssafy-03 wpa_supplicant[834]: wlan0: CTRL-EVENT-DISCONNECTED bssid=a8 reason=3
2026-10-30T10:00:19.136766+09:00 ssafy-03 wpa_supplicant[834]: wlan0: CTRL-EVENT-CONNECTED - Connection to a8 completed
2026-10-30T10:00:19.141751+09:00 ssafy-03 NetworkManager[833]: <info>  [1.1] dhcp4 (wlan0): state changed no lease
2026-10-30T10:00:19.154525+09:00 ssafy-03 NetworkManager[833]: dhcp4 (wlan0): state changed new lease, address=1
2026-10-30T10:00:19.154702+09:00 ssafy-03 NetworkManager[833]: dhcp4 (wlan0): state changed new lease, address=1
2026-10-30T10:09:00.000000+09:00 ssafy-03 wpa_supplicant[834]: wlan0: CTRL-EVENT-DISCONNECTED bssid=a8 reason=6
"""
T_DOWN = 1793322016205  # 2026-10-30T10:00:16.205+09:00 의 epoch ms


def test_wifi_gaps_run_from_disconnect_to_new_lease():
    gaps = report.wifi_gaps([JOURNAL, "깨진 줄\n"])
    assert gaps == [("ssafy-03", T_DOWN, T_DOWN + 2949), ("ssafy-03", T_DOWN + 523_795, None)]  # 끝 없음 = 아직 끊김


def test_mark_wifi_flags_overlapping_spans_only():
    gaps = report.wifi_gaps([JOURNAL])
    rows = [{"span": [T_DOWN - 5000, T_DOWN + 10]},  # 끊기기 직전에 시작해 걸침
            {"span": [T_DOWN + 3000, T_DOWN + 9000]},  # IP 를 다시 받은 뒤
            {"span": [T_DOWN + 600_000, T_DOWN + 601_000]}]  # 끝이 없는 끊김
    report.mark_wifi(rows, gaps)
    assert rows[0]["wifi"].startswith("ssafy-03 ") and "~" in rows[0]["wifi"]
    assert rows[1]["wifi"] is None
    assert rows[2]["wifi"].endswith("~?")


def test_table_marks_wifi_rows_and_reports_clean_median():
    lines = one_turn() + speaker_turn(2, 20_000) + listener_utt(utt(2, 1), 22_702)
    rows, counts, ping_rows = report.build(lines)
    rows[1]["wifi"] = "ssafy-03 10:00:16.2~10:00:19.2"
    ping_rows += [{"seq": 9, "rtt": 20.0, "offset": 1.0, "span": [0, 1], "wifi": "ssafy-03 x"}]
    md = report.table(rows, counts, ping_rows)
    assert "Wi-Fi 끊김에 걸친 발화 1 · ping 1" in md
    assert "| total_ntp | 말 끝 → TTS 첫 소리 (NTP) | 3918 ms | 3918 ~ 3918 | 2 | 3918 ms | 1 |" in md
    assert "| 2-1 | ko01.wav |" in md and "⚠ ssafy-03 10:00:16.2~10:00:19.2 |" in md
    assert "Wi-Fi 끊김에 걸친 ping: #9 RTT 20.0ms (ssafy-03 x)" in md
    assert report.quiet_pings(ping_rows) == []  # 끊김에 걸친 ping 은 시계 차에서 뺀다


def test_stats_skips_none():
    assert report.stats([3, None, 1, 2]) == (3, 2, 1, 3)
    assert report.stats([None]) == (0, None, None, None)


def test_load_skips_human_lines_and_counts_broken_json(tmp_path):
    path = tmp_path / "ssafy-01.jsonl"
    good = json.dumps(ln(SPK, "speech_end", 0, session=S, turn=1))
    path.write_text(f"접속: Success\n{good}\n{{깨짐\n[1]\n", encoding="utf-8")
    lines, bad = report.load([path])
    assert len(lines) == 1 and bad == 1  # [1] 은 { 로 시작하지 않아 사람용 줄로 본다


def test_table_has_every_segment_and_sentence_row():
    rows, counts, ping_rows = report.build(one_turn())
    md = report.table(rows, counts, ping_rows)
    for key, _ in report.SEGMENTS + report.AUDIO:
        assert f"| {key} |" in md
    assert "| total_ntp | 말 끝 → TTS 첫 소리 (NTP) | 3918 ms | 3918 ~ 3918 | 1 |" in md
    assert "| ko01.wav | 정답 | 문장1 | Please stack it, next to the elevator. | 3918 ms | 1 |" in md


def test_main_writes_rows_and_table(tmp_path):
    spk, lis = tmp_path / f"{SPK}.jsonl", tmp_path / f"{LIS}.jsonl"
    lines = one_turn()
    spk.write_text("".join(json.dumps(x) + "\n" for x in lines if x["device"] == SPK), encoding="utf-8")
    lis.write_text("".join(json.dumps(x) + "\n" for x in lines if x["device"] == LIS), encoding="utf-8")
    report.main([str(spk), str(lis), "--out", str(tmp_path / "out")])
    (row,) = [json.loads(x) for x in (tmp_path / "out" / "rows.jsonl").read_text(encoding="utf-8").splitlines()]
    assert row["total_rtt"] == 3913
    assert json.loads((tmp_path / "out" / "counts.json").read_text(encoding="utf-8"))["bad_lines"] == 0


# ---------------------------------------------------------------- 로그 줄 모양


def test_demo_log_line_has_eventlog_shape():
    a, b = io.StringIO(), io.StringIO()
    EventLog(SPK, a).event("speech_end", turn=1)
    DemoLog(SPK, b).event("e2e_ping", session=S, seq=1)
    plain, demo = json.loads(a.getvalue()), json.loads(b.getvalue())
    assert list(demo) == list(plain)
    assert demo["stage"] == "e2e_ping" and demo["session"] == S and demo["extra"] == {"seq": 1}


def test_report_reads_session_and_turn_from_the_line_itself():
    """EventLog 가 session·turn 을 줄 맨 위에 쓴다 (-183). 옛 로그는 extra 에 있다. 둘 다 읽는다."""
    out = io.StringIO()
    log = DemoLog(SPK, out, keep_text=True)
    log.event("speech_end", session=S, turn=1, wav="a.wav")
    log.event("asr_done", local_id="L", session=S, turn=1, text="문장")
    log.event("mqtt_pub", f"{S}/1/{SPK}/1", local_id="L", msg_id="m", rc=0)
    lines = [json.loads(x) for x in out.getvalue().splitlines()]
    (row,), counts, _ = report.build(lines, S)
    assert counts["turns"] == 1 and counts["empty_turns"] == 0
    assert row["wav"] == "a.wav" and row["text"] == "문장" and row["stt"] is not None


def test_demo_log_still_rejects_unknown_stage():
    with pytest.raises(ValueError):
        DemoLog(SPK, io.StringIO()).event("speech_ended")


class FakeConfig:
    """interp Config 의 get·path 만. CI 에 PyYAML 이 없어 진짜 Config 를 올리지 않는다."""

    def __init__(self, data, root):
        self.data, self.root = data, root

    def get(self, path, default=None):
        node = self.data
        for key in path.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def path(self, path):
        value = self.get(path)
        return None if value is None else self.root / value


def test_settings_keeps_engine_values_and_resolves_model_links(tmp_path, monkeypatch):
    (tmp_path / "real-quickmt").mkdir()
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "quickmt-e111-v3").symlink_to(tmp_path / "real-quickmt")
    config = FakeConfig({"mt": {"engine": "quickmt", "quickmt": {"model_dir": "models/quickmt-e111-v3", "threads": 4},
                                "gemma": {"model_path": "x"}},
                         "tts": {"engine": "supertonic", "threads": 2, "supertonic": {"steps": 5}}}, tmp_path)
    monkeypatch.setenv("INTERP_PROFILE", "pi")
    got = settings(config, "mt", "tts")
    assert got == {"profile": "pi",
                   "mt.engine": "quickmt",
                   "mt.quickmt": {"model_dir": str(tmp_path / "real-quickmt"), "threads": 4},
                   "tts.engine": "supertonic", "tts.threads": 2, "tts.supertonic": {"steps": 5}}
    assert settings(config, "mt", profile="mock")["profile"] == "mock"  # --profile 이 INTERP_PROFILE 보다 앞선다
    json.dumps(got)  # 로그 줄에 그대로 들어간다


# ---------------------------------------------------------------- 말소리 구간


def tone(seconds, samplerate, amp=0.3):
    n = int(seconds * samplerate)
    return struct.pack(f"<{n}h", *(int(amp * 32767 * math.sin(2 * math.pi * 440 * i / samplerate)) for i in range(n)))


def silence(seconds, samplerate):
    return b"\0\0" * int(seconds * samplerate)


@pytest.mark.parametrize("samplerate", [16_000, 44_100])
def test_summary_finds_voiced_span(samplerate):
    pcm = silence(0.3, samplerate) + tone(0.5, samplerate) + silence(0.2, samplerate)
    got = audio_span.summary(pcm, samplerate)
    assert got["audio_s"] == pytest.approx(1.0, abs=0.001)
    assert got["voiced_s"] == pytest.approx(0.5, abs=0.011)
    assert got["lead_s"] == pytest.approx(0.3, abs=0.011)
    assert got["tail_s"] == pytest.approx(0.2, abs=0.011)


def test_quiet_noise_below_30db_is_not_voice():
    sr = 16_000
    pcm = tone(0.2, sr, amp=0.003) + tone(0.4, sr) + tone(0.2, sr, amp=0.003)  # -40dB 차이
    assert audio_span.summary(pcm, sr)["voiced_s"] == pytest.approx(0.4, abs=0.011)


def test_voice_blocks_and_silence():
    sr = 16_000
    pcm = silence(0.1, sr) + tone(0.5, sr) + silence(0.3, sr)  # 말소리 창 10..59 → 20ms 블록 5..29
    assert audio_span.voice_blocks(pcm, sr, 20) == (5, 29)
    assert audio_span.voice_blocks(silence(1, sr), sr, 20) is None
    assert audio_span.summary(silence(1, sr), sr)["voiced_s"] == 0.0
