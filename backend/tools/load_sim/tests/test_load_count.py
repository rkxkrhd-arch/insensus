# test_load_count.py: 부하 시험 로그 세기 — 일부러 만든 줄로 (S15P31E111-140)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/tools/load_sim/tests/test_load_count.py -q

import json

from tools.load_sim.count import main, parse, percentile, problems, render, summarize, write_summary

MOD = "sim-01"
P2 = "sim-02"
P3 = "sim-03"
S = "s-e1-1"
MS = 1_000_000  # ns


def ev(ns, device, stage, utt=None, **extra):
    """계측 로그 한 줄 (contract/eventlog.py 모양). 읽은 시각 = mono_ns 로 둔다."""
    line = {"v": 1, "device": device, "stage": stage, "mono_ns": ns, "wall_ms": 0, "utt": utt,
            "local_id": None, "extra": extra}
    return ns, json.dumps(line, ensure_ascii=False)


def utt(sender, index, turn=1):
    return f"{S}/{turn}/{sender}/{index}"


def recv(ns, device, sender, index, turn=1):
    return ev(ns, device, "mqtt_recv", utt(sender, index, turn), msg_id="m", translate=False)


def drop(ns, device, sender, index, reason, turn=1):
    return ev(ns, device, "mqtt_drop", utt(sender, index, turn), msg_id="m", reason=reason)


def pub(ns, sender, index, turn=1, rc=0):
    return ev(ns, sender, "mqtt_pub", utt(sender, index, turn), msg_id="m", rc=rc)


def unsent(ns, sender, index, turn=1):
    return ev(ns, sender, "mqtt_unsent", utt(sender, index, turn), msg_id="m", reason="too_long", chars=501)


def up(ns, device):
    return ev(ns, device, "link_up", kind="broker", reason="Success")


def down(ns, device, kind="broker", **extra):
    return ev(ns, device, "link_down", kind=kind, **extra)


META = {"moderator": MOD, "devices": [{"name": d} for d in (MOD, P2, P3)]}


def run(outs, errs=None, links=None):
    """단말별 (표준 출력 줄, 표준 오류 줄) → summarize 결과. links 를 안 주면 모두 0 에 브로커와 붙은 것으로 둔다."""
    errs, links = errs or {}, links or {}
    logs = {d: parse(links.get(d, [up(0, d)]) + outs.get(d, []), errs.get(d, [])) for d in (MOD, P2, P3)}
    return summarize(META, logs)


def test_all_delivered():
    s = run({
        P2: [pub(10 * MS, P2, 1), pub(20 * MS, P2, 2)],
        MOD: [recv(12 * MS, MOD, P2, 1), recv(23 * MS, MOD, P2, 2)],
        P3: [recv(11 * MS, P3, P2, 1), recv(24 * MS, P3, P2, 2)],
    })
    total = s["total"]
    assert (total["sent"], total["expected"], total["recv"]) == (2, 4, 4)
    assert (total["missing"], total["dup"], total["reorder"], total["drop_only"]) == (0, 0, 0, 0)
    assert s["devices"][P3]["latency_ms"] == {"n": 2, "p50": 1.0, "p95": 4.0, "max": 4.0}
    assert total["latency_ms"]["max"] == 4.0


def test_missing_is_loss():
    s = run({
        P2: [pub(10 * MS, P2, 1), pub(20 * MS, P2, 2)],
        MOD: [recv(12 * MS, MOD, P2, 1), recv(23 * MS, MOD, P2, 2)],
        P3: [recv(11 * MS, P3, P2, 1)],
    })
    assert s["devices"][P3]["missing"] == 1
    assert s["devices"][MOD]["missing"] == 0
    assert s["total"]["missing"] == 1


def test_barge_in_drop_is_not_loss():
    """끼어들기로 끝난 발언의 발화는 받는 쪽이 규칙대로 버린다(F-07-R13). 유실로 세지 않는다."""
    s = run({
        P2: [pub(10 * MS, P2, 1), pub(20 * MS, P2, 2)],
        MOD: [recv(12 * MS, MOD, P2, 1), drop(23 * MS, MOD, P2, 2, "barge_in")],
        P3: [recv(11 * MS, P3, P2, 1), drop(24 * MS, P3, P2, 2, "barge_in")],
    })
    total = s["total"]
    assert (total["missing"], total["drop_only"], total["recv"]) == (0, 2, 2)
    assert total["drops"] == {"barge_in": 2}
    assert s["devices"][P3]["drops"] == {"barge_in": 1}


def test_second_recv_is_duplicate_but_dropped_duplicate_is_not():
    s = run({
        P2: [pub(10 * MS, P2, 1)],
        MOD: [recv(12 * MS, MOD, P2, 1), recv(13 * MS, MOD, P2, 1)],
        P3: [recv(11 * MS, P3, P2, 1), drop(14 * MS, P3, P2, 1, "duplicate")],  # QoS 1 재전송을 거르기가 막았다
    })
    assert s["devices"][MOD]["dup"] == 1
    assert s["devices"][MOD]["reorder"] == 0  # 같은 번호를 또 받은 것은 줄어든 것이 아니다
    assert s["devices"][P3]["dup"] == 0
    assert s["devices"][P3]["drops"] == {"duplicate": 1}
    assert s["devices"][MOD]["latency_ms"] == {"n": 1, "p50": 2.0, "p95": 2.0, "max": 2.0}  # 처음 받은 줄로 잰다


def test_index_going_down_in_same_turn_is_reorder():
    s = run({
        P2: [pub(10 * MS, P2, 1), pub(11 * MS, P2, 2), pub(30 * MS, P2, 1, turn=2)],
        MOD: [recv(12 * MS, MOD, P2, 1), recv(13 * MS, MOD, P2, 2), recv(31 * MS, MOD, P2, 1, turn=2)],
        P3: [recv(13 * MS, P3, P2, 2), recv(14 * MS, P3, P2, 1), recv(31 * MS, P3, P2, 1, turn=2)],
    })
    assert s["devices"][P3]["reorder"] == 1
    assert s["devices"][MOD]["reorder"] == 0  # 새 발언의 1번은 줄어든 것이 아니다
    assert s["total"]["missing"] == 0


def test_every_index_below_the_highest_so_far_is_reorder():
    """3 → 1 → 2: 1 도 2 도 지금까지 받은 가장 큰 번호(3)보다 작다. 둘 다 센다."""
    s = run({
        P2: [pub(10 * MS, P2, 1), pub(11 * MS, P2, 2), pub(12 * MS, P2, 3)],
        MOD: [recv(13 * MS, MOD, P2, 1), recv(14 * MS, MOD, P2, 2), recv(15 * MS, MOD, P2, 3)],
        P3: [recv(13 * MS, P3, P2, 3), recv(14 * MS, P3, P2, 1), recv(15 * MS, P3, P2, 2)],
    })
    assert s["devices"][P3]["reorder"] == 2


def test_device_not_connected_at_pub_is_not_expected():
    s = run(
        {P2: [pub(10 * MS, P2, 1)], MOD: [recv(12 * MS, MOD, P2, 1)]},
        links={P3: [up(20 * MS, P3)]},  # 보낸 뒤에 붙었다
    )
    assert s["devices"][P3]["expected"] == 0
    assert s["total"]["missing"] == 0


def test_device_cut_before_pub_is_not_expected_but_counted():
    s = run(
        {P2: [pub(10 * MS, P2, 1)], MOD: [recv(12 * MS, MOD, P2, 1)]},
        links={P3: [up(0, P3), down(5 * MS, P3, reason="Unspecified error")]},
    )
    assert s["devices"][P3]["expected"] == 0
    assert s["devices"][P3]["link_down"] == 1
    assert problems(s) == 1  # 끊긴 동안 못 받은 것은 유실로 안 세니 끊김으로 알린다


def test_peer_offline_is_not_my_broker_link():
    """link_down 은 다른 단말 presence 에도 찍힌다(kind peer · moderator). 내 연결은 kind broker 만이다."""
    s = run(
        {P2: [pub(10 * MS, P2, 1)], MOD: [recv(12 * MS, MOD, P2, 1)], P3: [recv(12 * MS, P3, P2, 1)]},
        links={P3: [up(0, P3), down(5 * MS, P3, kind="moderator", peer=MOD)]},
    )
    assert s["devices"][P3]["expected"] == 1
    assert s["devices"][P3]["link_down"] == 0


def test_unsent_number_is_not_loss():
    """mqtt_unsent: 발화 번호만 쓰고 보내지 않았다(text 한도). 받는 쪽에서 그 번호가 비어도 유실·순서 뒤바뀜이 아니다."""
    s = run({
        P2: [pub(10 * MS, P2, 1), unsent(15 * MS, P2, 2), pub(20 * MS, P2, 3)],
        MOD: [recv(12 * MS, MOD, P2, 1), recv(22 * MS, MOD, P2, 3)],
        P3: [recv(12 * MS, P3, P2, 1), recv(22 * MS, P3, P2, 3)],
    })
    total = s["total"]
    assert (total["sent"], total["unsent"], total["expected"], total["missing"], total["reorder"]) == (2, 1, 4, 0, 0)
    assert s["devices"][P2]["unsent"] == 1


def test_own_pub_is_not_expected_from_self():
    s = run({P2: [pub(10 * MS, P2, 1)], MOD: [recv(12 * MS, MOD, P2, 1)], P3: [recv(12 * MS, P3, P2, 1)]})
    assert s["devices"][P2]["expected"] == 0
    assert s["devices"][P2]["sent"] == 1


def test_pub_not_ok_is_counted():
    s = run({P2: [pub(10 * MS, P2, 1, rc=4)], MOD: [recv(12 * MS, MOD, P2, 1)], P3: [recv(12 * MS, P3, P2, 1)]})
    assert s["devices"][P2]["pub_not_ok"] == 1


def test_schema_drop_without_utt_is_counted_by_reason():
    s = run({MOD: [ev(5 * MS, MOD, "mqtt_drop", reason="schema", detail="JSON 아님")]})
    assert s["devices"][MOD]["drops"] == {"schema": 1}
    assert s["total"]["expected"] == 0


def test_play_lines_are_counted():
    s = run({P3: [(1, "[sim-02] 안녕하세요"), (2, "[sim-01] hello (번역 en→ko)"), (3, "아무 줄")]})
    assert s["devices"][P3]["plays"] == 2


def test_json_lines_that_are_not_events_are_skipped():
    s = run({P3: [(1, '{"stage": 깨짐'), (2, '{"not": "an event"}')]})
    assert s["devices"][P3]["expected"] == 0
    assert s["devices"][P3]["drops"] == {}


def speaking(*spans):
    """(시작 ms, 끝 ms) 마다 '나: 발언 중' → '나: 대기' 줄."""
    lines = []
    for start, end in spans:
        lines += [(start * MS, "나: 발언 중"), (end * MS, "나: 대기")]
    return lines


def test_overlap_with_moderator_after_barge_in():
    """끼어들기: 진행자는 바로 발언 중이 되고, 참여자는 floor_state 를 받을 때까지 발언 중으로 남는다."""
    s = run({}, {MOD: speaking((50, 80)), P2: speaking((10, 52))})
    assert s["overlaps"] == [{"start_s": 0.05, "ms": 2.0, "devices": [MOD, P2], "barge_in": True}]


def test_overlap_between_participants():
    s = run({}, {P2: speaking((10, 30)), P3: speaking((25, 40))})
    assert s["overlaps"] == [{"start_s": 0.025, "ms": 5.0, "devices": [P2, P3], "barge_in": False}]


def test_participants_overlapping_when_moderator_barges_in_are_not_barge_in():
    """참여자 둘이 이미 겹쳐 있었다. 진행자가 그 위에 끼어들어도 참여자끼리 겹친 것은 그대로 문제다."""
    s = run({}, {P2: speaking((10, 60)), P3: speaking((20, 60)), MOD: speaking((50, 80))})
    assert s["overlaps"] == [{"start_s": 0.02, "ms": 40.0, "devices": [MOD, P2, P3], "barge_in": False}]
    assert problems(s) == 1


def test_participant_joining_after_barge_in_is_not_barge_in():
    """진행자가 끼어들어 연 겹침이라도, 그 사이 다른 참여자가 발언 중이 되면 끼어들기 직후가 아니다."""
    s = run({}, {P2: speaking((10, 60)), MOD: speaking((50, 80)), P3: speaking((55, 60))})
    assert s["overlaps"] == [{"start_s": 0.05, "ms": 10.0, "devices": [MOD, P2, P3], "barge_in": False}]
    assert problems(s) == 1


def test_summary_md_marks_barge_in_overlaps():
    s = run({}, {MOD: speaking((50, 80)), P2: speaking((10, 52)), P3: speaking((60, 70))})
    md = render(s, META["devices"])
    assert "2번 (끼어들기 직후 1 · 그 밖 1)" in md
    assert "| 0.050 | 2.00 | sim-01, sim-02 | 예 |" in md
    assert "| 0.060 | 10.00 | sim-01, sim-03 | 아니오 |" in md


def test_participant_speaking_while_moderator_speaks_is_not_barge_in():
    """진행자가 말하는 중에 참여자가 발언 중이 됐다. 진행자가 연 겹침이 아니다."""
    s = run({}, {MOD: speaking((10, 100)), P3: speaking((40, 50))})
    assert s["overlaps"] == [{"start_s": 0.04, "ms": 10.0, "devices": [MOD, P3], "barge_in": False}]
    assert problems(s) == 1


def test_handoff_at_same_instant_is_not_overlap():
    s = run({}, {P2: speaking((10, 30)), P3: speaking((30, 40))})
    assert s["overlaps"] == []


def test_speaking_until_log_end_closes_at_last_line():
    """끝날 때까지 발언 중이면 그 단말의 마지막 줄에서 구간을 닫는다."""
    s = run({}, {
        P2: [(10 * MS, "나: 발언 중"), (45 * MS, "끝")],
        MOD: [(30 * MS, "나: 발언 중"), (40 * MS, "끝")],
    })
    assert s["overlaps"] == [{"start_s": 0.03, "ms": 10.0, "devices": [MOD, P2], "barge_in": True}]


def test_problems_leave_out_only_overlap_right_after_barge_in():
    barge = run({}, {MOD: speaking((50, 80)), P2: speaking((10, 52))})
    apart = run({}, {P2: speaking((10, 30)), P3: speaking((25, 40))})
    assert (problems(barge), problems(apart)) == (0, 1)


def test_problems_count_loss_duplicate_and_reorder():
    loss = run({P2: [pub(10 * MS, P2, 1)], MOD: [recv(12 * MS, MOD, P2, 1)]})
    dup = run({
        P2: [pub(10 * MS, P2, 1)],
        MOD: [recv(12 * MS, MOD, P2, 1), recv(13 * MS, MOD, P2, 1)],
        P3: [recv(12 * MS, P3, P2, 1)],
    })
    reorder = run({
        P2: [pub(10 * MS, P2, 1), pub(11 * MS, P2, 2)],
        MOD: [recv(12 * MS, MOD, P2, 1), recv(13 * MS, MOD, P2, 2)],
        P3: [recv(12 * MS, P3, P2, 2), recv(13 * MS, P3, P2, 1)],
    })
    assert (problems(loss), problems(dup), problems(reorder)) == (1, 1, 1)


def test_percentile_nearest_rank():
    assert percentile([], 50) is None
    assert percentile([3.0], 95) == 3.0
    values = [float(v) for v in range(1, 101)]
    assert (percentile(values, 50), percentile(values, 95), percentile(values, 100)) == (50.0, 95.0, 100.0)


def write(path, lines):
    path.write_text("".join(f"{ns}\t{text}\n" for ns, text in lines), encoding="utf-8")


def test_write_summary_reads_run_folder(tmp_path):
    (tmp_path / "run.json").write_text(json.dumps({**META, "failures": []}), encoding="utf-8")
    write(tmp_path / f"{P2}.out", [up(0, P2), pub(10 * MS, P2, 1)])
    write(tmp_path / f"{MOD}.out", [up(0, MOD), recv(12 * MS, MOD, P2, 1), (13 * MS, "[sim-02] 안녕")])
    write(tmp_path / f"{P3}.out", [up(0, P3)])
    for d in (MOD, P2, P3):
        write(tmp_path / f"{d}.err", [(0, "접속: Success")])

    s = write_summary(tmp_path)

    assert s["total"]["missing"] == 1  # sim-03 이 못 받았다
    assert json.loads((tmp_path / "summary.json").read_text(encoding="utf-8")) == s
    md = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "| sim-03 |" in md
    assert "유실" in md and "끊김" in md
    assert main([str(tmp_path)]) == 1  # 다시 세기의 종료 코드. 유실이 있으면 1

    write(tmp_path / f"{P3}.out", [up(0, P3), recv(12 * MS, P3, P2, 1)])
    assert main([str(tmp_path)]) == 0
