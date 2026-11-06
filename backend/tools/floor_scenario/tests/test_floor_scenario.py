# 시각표·T0·판정 도우미 시험 (S15P31E111-156). 브로커 없이 돈다. 실제 실행은 local.py 로 본다.

import json

from control.presence import WILL_DELAY
from tools.floor_scenario import plan
from tools.floor_scenario.feeder import RETAINED_GAP, all_online, find_t0, while_alive
from tools.floor_scenario.judge import Judge, NodeLog
from tools.floor_scenario.plan import AT, END, EN, KO, MOD, STEPS, WHO, Cast, steps_for

ACTIONS = {"!kill9", "!start", "!stop", "!cont", "!spawn", "!unspawn"}
T0 = (0.0, "t0", "단조초 0.000")


def write_log(path, rows):
    """rows = (단조초, 표시, 본문). feeder.Log 와 같은 줄 모양."""
    path.write_text("".join(f"2026-11-03T12:00:{int(m):02d}.000 {m:.3f} {tag}| {text}\n" for m, tag, text in rows),
                    encoding="utf-8")


def test_steps_are_in_time_order_and_named_once():
    for who in WHO:
        times = [s.t for s in steps_for(who)]
        assert times == sorted(times)
    assert len(AT) == len(STEPS)  # 이름이 겹치면 판정이 다른 줄의 T 를 읽는다
    assert max(AT.values()) < END


def test_steps_use_known_actions_and_participant_grants():
    cast = Cast()
    for s in STEPS:
        assert s.who in WHO
        if s.line.startswith("!"):
            assert s.line in ACTIONS
        if s.line.startswith("/screen"):
            assert s.line.split()[1] in ("start", "grant", "toggle", "end")  # fake_b.py:150-160
        if s.line.startswith("/screen grant"):
            assert cast.fill(s.line).split()[2] in (cast.ko, cast.en)


def test_mod_and_participants_never_speak_past_silence_limit_except_s4():
    """승인부터 그 단말이 반납·죽음·멈춤까지 무음 한도를 넘기면 무음 반납이 먼저 일어나 다음 확인이 어긋난다."""
    ends = {"/btn", "!kill9", "!stop"}
    for s in STEPS:
        if not s.line.startswith("/screen grant") or s.sid == "S4":
            continue
        who = KO if "{ko}" in s.line else EN
        after = [x for x in steps_for(who) if x.t > s.t]
        talk = [x.t for x in after if not x.line.startswith(("/", "!"))]
        end = next(x.t for x in after if x.line in ends)
        last = max([s.t] + [t for t in talk if t < end])
        assert end - last < plan.SILENCE_LIMIT, s


def test_schedule_moves_steps_after_s4_quiet_by_limit_change():
    """-168 이 무음 한도를 20초로 바꿀 때 plan.SILENCE_LIMIT 만 고치면 S5 뒤 시각표가 무음 반납과 겹치지 않는다."""
    now = {s.key: s.t for s in plan.schedule(10.0)}
    later = {s.key: s.t for s in plan.schedule(20.0)}
    assert later["en_say"] == now["en_say"]
    assert later["en_after"] - later["en_say"] > 20
    assert later["ko_request2"] - now["ko_request2"] == 10
    assert later["end"] - now["end"] == 10


def test_s10_speaker_holds_floor_when_moderator_dies():
    """감지 전 말은 Will Delay 안에, 감지 뒤 말은 offline 을 기다리는 한도 뒤에 넣어야 마이크가 닫힌 때를 가른다."""
    assert AT["grant_ko6"] < AT["mod_kill"] < AT["ko_before_lost"] < AT["ko_after_lost"] < AT["ko_btn_lost"]
    assert AT["ko_before_lost"] - AT["mod_kill"] < WILL_DELAY
    assert AT["ko_after_lost"] - AT["mod_kill"] >= plan.OFFLINE_BAND[1]


def test_find_t0_skips_retained_session_start(tmp_path):
    lines = [
        (1.0, "err", "구독: e111/v1/utterance/+"),
        (1.0 + RETAINED_GAP / 2, "err", "발언권: session_start · 발언자 - · 발언 0 · 대기열 - · 세션 s-old-1 (#2)"),
        (6.0, "in", "/start"),
        (6.1, "err", "발언권: session_start · 발언자 - · 발언 0 · 대기열 - · 세션 s-new-1 (#2)"),
    ]
    assert find_t0(lines) == 6.1
    assert find_t0(lines[:2]) is None


def test_moderator_waits_for_both_participants_and_stops_if_node_died():
    test = all_online("ssafy-02", "ssafy-03")
    one = [(1.0, "err", "presence: ssafy-02 online")]
    assert test(one) is None
    assert test(one + [(2.0, "err", "presence: ssafy-03 online")]) is True

    class Dead:
        def alive(self):
            return False

    assert while_alive(Dead(), test)(one) is False  # Log.wait 가 바로 돌아온다


def test_nodelog_counts_from_t0(tmp_path):
    p = tmp_path / "ssafy-02.log"
    write_log(p, [(3.0, "err", "구독: x"), (10.0, "t0", "단조초 10.000"), (12.5, "err", "나: 요청 중")])
    log = NodeLog(p)
    assert log.t0 == 10.0
    assert log.first(r"^나: 요청 중$").t == 2.5
    assert log.first(r"^나: 요청 중$", since=3) is None


def test_nodelog_keeps_line_at_step_time_inside_window(tmp_path):
    """11/06 로컬 실행: 4.108 - 2.108 = 1.9999999999999996. T+2 와 같은 ms 에 찍힌 줄이 칸 [2, 3) 밖으로 밀려 S2 가 FAIL 했다."""
    p = tmp_path / "ssafy-02.log"
    write_log(p, [(2.108, "t0", "단조초 2.108"), (4.108, "err", "못 보냄: 마이크 닫힘")])
    assert NodeLog(p).first(r"^못 보냄", since=2, until=3) is not None


def test_plays_checks_count_and_translation(tmp_path):
    t0 = (0.0, "t0", "단조초 0.000")
    write_log(tmp_path / "ssafy-01.log", [t0, (7.1, "out", "[ssafy-02] 출구는 어디에 있나요 (번역 ko→en)")])
    write_log(tmp_path / "ssafy-02.log", [t0])
    write_log(tmp_path / "ssafy-03.log", [t0, (7.1, "out", "[ssafy-02] 출구는 어디에 있나요 (번역 ko→en)")])
    j = Judge(tmp_path)
    j.plays("S3", KO, "출구는 어디에 있나요", {MOD: 1, KO: 0, EN: 1})
    row = j.rows[-1]
    assert row.ok is False  # ssafy-01 은 ko 라 번역 표시가 붙으면 안 된다
    assert "ssafy-01 1 번역 표시 틀림" in row.proof


def test_s9_order_uses_line_order_when_same_millisecond(tmp_path):
    """local-2 (11/03): 두 요청 줄이 같은 ms 에 찍혔다. 시각으로 가르면 먼저 온 쪽을 거꾸로 적는다."""
    both = AT["both"]
    q = " · 발언자 - · 발언 4 · 대기열 {} · 세션 s-x-1 (#{})"
    write_log(tmp_path / "ssafy-01.log", [T0, (both + 0.003, "err", "발언권: request ssafy-03" + q.format("ssafy-03", 15)),
                                          (both + 0.003, "err", "발언권: request ssafy-02" + q.format("ssafy-03,ssafy-02", 16))])
    write_log(tmp_path / "ssafy-02.log", [T0, (both, "err", "나: 요청 중"), (both + 0.04, "err", "나: 대기"),
                                          (both + 0.04, "err", "나: 요청 중")])
    write_log(tmp_path / "ssafy-03.log", [T0, (both, "err", "나: 요청 중")])
    j = Judge(tmp_path)
    j.s9()
    rows = {r.what.split(" (")[0]: r for r in j.rows}
    assert "먼저 온 쪽 ssafy-03" in rows["도착 순서"].proof
    assert rows["도착 순서"].ok is True
    assert rows["둘 다 대기열에 남고 자동 승인 없음"].ok is True
    assert rows["ssafy-02 는 두 요청 알림 뒤 요청 중"].ok is True
    assert rows["ssafy-02 상태 줄"].proof == "요청 중 → 대기 → 요청 중"
    assert rows["ssafy-02 상태 줄"].ok is None  # 깜빡임은 관찰만 한다


def test_s9_fails_when_queue_is_not_arrival_order(tmp_path):
    both = AT["both"]
    q = " · 발언자 - · 발언 4 · 대기열 {} · 세션 s-x-1 (#{})"
    write_log(tmp_path / "ssafy-01.log", [T0, (both + 0.003, "err", "발언권: request ssafy-03" + q.format("ssafy-03", 15)),
                                          (both + 0.004, "err", "발언권: request ssafy-02" + q.format("ssafy-02,ssafy-03", 16))])
    write_log(tmp_path / "ssafy-02.log", [T0])
    write_log(tmp_path / "ssafy-03.log", [T0])
    j = Judge(tmp_path)
    j.s9()
    assert {r.what.split(" (")[0]: r for r in j.rows}["도착 순서"].ok is False


def test_s4_judges_gap_against_limit_constant(tmp_path, monkeypatch):
    monkeypatch.setattr("tools.floor_scenario.judge.SILENCE_LIMIT", 12.0)
    say = AT["en_say"] + 0.1
    write_log(tmp_path / "ssafy-01.log", [T0])
    write_log(tmp_path / "ssafy-02.log", [T0])
    write_log(tmp_path / "ssafy-03.log", [T0, (say, "err", "보냄 #1: quiet after this"),
                                          (say + 12, "err", "보냄: floor_release timeout")])
    j = Judge(tmp_path)
    j.s4()
    row = next(r for r in j.rows if r.what.startswith("마지막 발화"))
    assert row.ok is True
    assert "12.0" in row.what


def test_general_fails_when_limit_constant_differs_from_code(tmp_path, monkeypatch):
    """-168 뒤 plan.SILENCE_LIMIT 을 안 고치면 시각표가 무너져 FAIL 이 줄줄이 난다. 원인을 한 줄로 바로 보인다."""
    code = plan.SILENCE_LIMIT + 10
    monkeypatch.setattr("tools.floor_scenario.judge.SILENCE_LIMIT_S", code)
    j = Judge(tmp_path)
    j.general()
    row = next(r for r in j.rows if r.what.startswith("무음 한도"))
    assert row.ok is False
    assert f"코드 {code}" in row.proof


def test_s8_checks_warnings_only_with_number_no_real_device_uses(tmp_path):
    """진행자 1명 고정 결정이라 참여자 상태 줄은 적지 않는다. ssafy-04 는 실제 4호기와 겹친다."""
    assert Cast().extra == "ssafy-99"
    on, off = AT["spawn"] + 1, AT["unspawn"] + 1
    warn = "경고: 진행자 둘 ssafy-01,ssafy-99"
    write_log(tmp_path / "ssafy-01.log", [T0, (on, "err", warn), (off, "err", "경고 풀림")])
    write_log(tmp_path / "ssafy-02.log", [T0, (on, "err", "나: 대기")])
    write_log(tmp_path / "ssafy-03.log", [T0, (on, "xerr", warn)])
    j = Judge(tmp_path)
    j.s8()
    assert [r.ok for r in j.rows] == [True, True, True]


def test_s11_time_has_no_pass_line(tmp_path):
    """옛 합격선(10초 이상)보다 빨라도 FAIL 이 아니다. 시간은 관찰값으로만 적는다."""
    stop = AT["en_stop"]
    write_log(tmp_path / "ssafy-01.log", [T0, (stop + 9, "err", "presence: ssafy-03 offline")])
    write_log(tmp_path / "ssafy-02.log", [T0])
    write_log(tmp_path / "ssafy-03.log", [T0, (stop, "act", "!stop pid 1")])
    j = Judge(tmp_path)
    j.s11()
    assert not any("10초 이상" in r.what for r in j.rows)
    row = next(r for r in j.rows if r.what.startswith("멈춘 뒤 offline 까지 시간"))
    assert row.ok is None
    assert row.proof == "약 9.0초"


def s10_logs(path, ko_mic):
    """진행자가 죽고 5초 뒤 참여자 둘이 감지한다. ko 의 마이크 줄만 시험마다 바꾼다."""
    kill = AT["mod_kill"]
    lost = [(kill + 5, "err", "presence: ssafy-01 offline"), (kill + 5, "err", "나: 연결 끊김")]
    write_log(path / "ssafy-01.log", [T0, (kill, "act", "!kill9 pid 1")])
    write_log(path / "ssafy-02.log", sorted([T0, *lost, *ko_mic]))
    write_log(path / "ssafy-03.log", [T0, *lost])


def s10_row(path, start):
    j = Judge(path)
    j.s10("s-first-1")
    return next(r for r in j.rows if r.what.startswith(start))


def test_s10_mic_closes_after_detection(tmp_path):
    s10_logs(tmp_path, [(AT["ko_before_lost"], "err", "보냄 #1: 진행자 끊긴 직후 말"),
                        (AT["ko_after_lost"], "err", "못 보냄: 마이크 닫힘")])
    assert s10_row(tmp_path, "감지 전").ok is True
    assert s10_row(tmp_path, "감지 뒤").ok is True


def test_s10_fails_when_mic_closes_before_detection(tmp_path):
    s10_logs(tmp_path, [(AT["ko_before_lost"], "err", "못 보냄: 마이크 닫힘")])
    assert s10_row(tmp_path, "감지 전").ok is False


def test_s10_fails_when_mic_stays_open_after_detection(tmp_path):
    s10_logs(tmp_path, [(AT["ko_before_lost"], "err", "보냄 #1: 진행자 끊긴 직후 말"),
                        (AT["ko_after_lost"], "err", "보냄 #2: 끊김 감지 뒤 말")])
    assert s10_row(tmp_path, "감지 뒤").ok is False


def test_report_on_missing_logs_fails_without_crash(tmp_path):
    meta = {"who": MOD, "cast": vars(Cast()), "code": "abc", "common": {}}
    (tmp_path / "ssafy-01.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    text, n_fail = Judge(tmp_path).report()
    assert n_fail > 0
    assert "로그 또는 T0 없음" in text
