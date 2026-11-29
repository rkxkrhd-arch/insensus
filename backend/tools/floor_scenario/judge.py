# judge.py: 무인 시나리오 로그를 모아 판정표를 만든다 (S15P31E111-156)
#
#   cd backend && ../.venv/bin/python -m tools.floor_scenario.judge <폴더>
#   폴더 = 세 단말의 <단말>.log · <단말>.meta.json 을 모은 곳(Pi 세 대에서 가져온 것, 또는 local.py 의 폴더)
#   <폴더>/verdict.md 를 쓰고 같은 내용을 찍는다. FAIL 이 하나라도 있으면 종료 코드 1
#
# 기대 줄과 근거 코드는 아래 확인 함수의 주석에 있다. 판정 칸: PASS · FAIL · 관찰(판정하지 않고 적기만 한다)
# 시간: 한 단말 안에서는 단조초 차이를 쓴다. 단말 사이는 T0(같은 floor_state 알림) 기준 초로만 잇는다(A-05).
#   그래서 단말 사이 지연(S6·S10·S11)은 "T0 기준 약 N초"다. 오차 = 그 알림이 두 단말에 닿은 시간 차.

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from control.device_link import SILENCE_LIMIT_S
from control.presence import WILL_DELAY
from control.settings import KEEPALIVE
from tools.floor_scenario.plan import AT, EN, KO, MOD, OFFLINE_BAND, SILENCE_LIMIT, SILENCE_MARGIN, WHO, Cast

LINE = re.compile(r"^(\S+) (\S+) (\w+)\| (.*)$")
SESSION = re.compile(r"세션 (\S+) \(#")
STATE = ("err",)  # 상태 줄은 표준 오류
PLAY = ("out",)  # 재생 줄과 JSON 계측 줄은 표준 출력


@dataclass(frozen=True)
class Line:
    wall: str
    mono: float
    tag: str
    text: str
    t: float | None  # T0 기준 초. T0 가 없으면 None


@dataclass(frozen=True)
class Row:
    sid: str
    what: str
    ok: bool | None  # None = 관찰
    proof: str


class NodeLog:
    """한 단말의 로그 파일."""

    def __init__(self, path):
        self.name = path.stem
        raw = [m.groups() for m in map(LINE.match, path.read_text(encoding="utf-8").splitlines()) if m]
        t0_line = next((text for _, _, tag, text in raw if tag == "t0"), None)  # "단조초 12.345" (feeder.py)
        self.t0 = float(t0_line.split()[-1]) if t0_line else None
        # 로그 시각은 ms 까지다. 반올림하지 않으면 4.108 - 2.108 이 2 보다 작아져 T 와 같은 ms 의 줄이 칸 밖으로 밀린다
        self.lines = [Line(w, float(m), tag, text, round(float(m) - self.t0, 3) if self.t0 is not None else None)
                      for w, m, tag, text in raw]

    def find(self, rx, since=None, until=None, tags=STATE):
        rx = re.compile(rx)
        return [ln for ln in self.lines if ln.tag in tags and ln.t is not None
                and (since is None or ln.t >= since) and (until is None or ln.t < until) and rx.search(ln.text)]

    def first(self, rx, since=None, until=None, tags=STATE):
        got = self.find(rx, since, until, tags)
        return got[0] if got else None


def show(name, ln):
    return f"{name} {ln.wall[11:23]} T{ln.t:+.2f} {ln.text[:110]}"


def play_rx(sender, text):
    return rf"^\[{re.escape(sender)}\] {re.escape(text)}( \(번역 \w+→\w+\))?$"


class Judge:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.cast = Cast()
        self.meta = {}
        for p in sorted(self.folder.glob("*.meta.json")):
            meta = json.loads(p.read_text(encoding="utf-8"))
            self.meta[meta["who"]] = meta
            self.cast = Cast(**meta["cast"])
        self.logs = {}
        for who in WHO:
            path = self.folder / f"{self.cast.name(who)}.log"
            self.logs[who] = NodeLog(path) if path.exists() else None
        self.rows = []

    # ---- 기록 ----

    def add(self, sid, what, ok, proof):
        self.rows.append(Row(sid, what, ok, proof))
        return ok

    def seen(self, sid, who, rx, since, until, what, tags=STATE):
        """그 칸 안에 줄이 나와야 한다. 찾은 줄을 돌려준다."""
        log = self.logs[who]
        if log is None or log.t0 is None:
            self.add(sid, what, False, f"{self.cast.name(who)} 로그 또는 T0 없음")
            return None
        ln = log.first(rx, since, until, tags)
        self.add(sid, what, ln is not None,
                 show(log.name, ln) if ln else f"{log.name} T{since:+.0f}~{until:+.0f} 에 /{rx}/ 없음")
        return ln

    def absent(self, sid, who, rx, since, until, what, tags=STATE):
        log = self.logs[who]
        if log is None or log.t0 is None:
            return self.add(sid, what, False, f"{self.cast.name(who)} 로그 또는 T0 없음")
        got = log.find(rx, since, until, tags)
        return self.add(sid, what, not got, show(log.name, got[0]) if got else f"{log.name} T{since:+.0f}~{until:+.0f} 에 없음")

    def plays(self, sid, sender, text, want):
        """원문 한 줄이 단말마다 재생된 횟수. want = {누구: 횟수}. 언어가 다르면 번역 표시가 붙어야 한다 (fake_b.py:53-55)."""
        got, bad = [], False
        for who, n in want.items():
            log = self.logs[who]
            if log is None or log.t0 is None:
                bad = True
                got.append(f"{self.cast.name(who)} 로그 또는 T0 없음")
                continue
            hits = log.find(play_rx(self.cast.name(sender), text), tags=PLAY)
            translated = all(("(번역 " in h.text) == (Cast.lang(who) != Cast.lang(sender)) for h in hits)
            bad |= len(hits) != n or not translated
            got.append(f"{self.cast.name(who)} {len(hits)}{'' if translated else ' 번역 표시 틀림'}")
        want_s = ", ".join(f"{self.cast.name(w)} {n}" for w, n in want.items())
        self.add(sid, f"'{text}' 재생 횟수 (기대 {want_s})", not bad, " · ".join(got))

    def cross(self, who_a, key_rx_a, who_b, ln_b):
        """단말 a 의 줄(정규식)부터 단말 b 의 줄까지 T0 기준 초. 둘 중 하나가 없으면 None."""
        a = self.logs[who_a].first(key_rx_a, tags=("act",)) if self.logs[who_a] else None
        return None if a is None or ln_b is None else ln_b.t - a.t

    # ---- 시나리오 ----

    def s1(self):
        # 진행자 /screen start → node.on_screen(node.py:370-371) → SessionStart(floor.py:178-180) → 모든 단말 「발언권: session_start」(node.py:270-277)
        ids = {}
        for who in WHO:
            ln = self.seen("S1", who, r"^발언권: session_start ", -0.01, 0.01, f"{self.cast.name(who)} 세션 시작 줄 = T0")
            m = SESSION.search(ln.text) if ln else None
            ids[who] = m.group(1) if m else None
        same = None not in ids.values() and len(set(ids.values())) == 1
        self.add("S1", "세 단말의 세션 ID 가 같다", same, " · ".join(f"{self.cast.name(w)} {i}" for w, i in ids.items()))
        return ids.get(MOD)

    def s2(self):
        ko = self.cast.ko
        # 발언권 없이 친 말: 가짜 B 마이크가 닫혀 있다 (fake_b.py:142-143)
        self.seen("S2", KO, r"^못 보냄: 마이크 닫힘$", AT["ko_no_floor"], AT["ko_request"], "발언권 없이 친 말은 안 나감")
        # 참여자 버튼: IDLE → 요청 중 표시를 먼저 바꾸고 floor_request 를 보낸다 (floor_link.py:283-285, node.py:316-324)
        self.seen("S2", KO, r"^나: 요청 중$", AT["ko_request"], AT["grant_ko"], "버튼 → 바로 요청 중")
        self.seen("S2", MOD, rf"^발언권: request {ko} ", AT["ko_request"], AT["grant_ko"], "진행자 대기열에 들어감 (floor.py:212-213)")
        self.seen("S2", MOD, rf"^발언권: grant {ko} · 발언자 {ko} ", AT["grant_ko"], AT["ko_say1"], f"/screen grant {ko} 승인 (node.py:366-367, floor.py:230-232)")
        self.seen("S2", KO, r"^나: 발언 중$", AT["grant_ko"], AT["ko_say1"], "승인 → 발언 중 (floor_link.py:274-275)")

    def s3(self):
        # 받는 쪽 거르기 #6 자기 발화는 재생 안 함, #7 언어가 다르면 번역 표시 (receive_filter.py:256-260)
        for text in ("출구는 어디에 있나요", "두 번째 문장입니다"):
            self.plays("S3", KO, text, {MOD: 1, KO: 0, EN: 1})
        self.plays("S3", KO, "아직 발언권 없음", {MOD: 0, KO: 0, EN: 0})
        # 계측 로그: 보낸 utt 마다 받은 단말에 mqtt_recv 정확히 한 번 (mqtt_log.py:35-48)
        pubs = self.json(KO, "mqtt_pub", AT["ko_say1"], AT["ko_release"])
        ok = len(pubs) == 2
        detail = [f"{self.cast.ko} mqtt_pub {len(pubs)}"]
        for who in (MOD, EN):
            recv = self.json(who, "mqtt_recv", AT["ko_say1"], AT["ko_release"])
            once = all(recv.count(u) == 1 for u in pubs)
            ok &= once
            detail.append(f"{self.cast.name(who)} mqtt_recv {len(recv)}{'' if once else ' (utt 가 한 번이 아님)'}")
        self.add("S3", "계측 로그 mqtt_pub 2 = 받은 단말마다 같은 utt 의 mqtt_recv 1", ok, " · ".join(detail))

    def json(self, who, stage, since, until):
        """그 칸 안의 계측 로그 줄 utt 목록."""
        log = self.logs[who]
        out = []
        for ln in log.find(r"^\{", since, until, tags=PLAY) if log else []:
            try:
                row = json.loads(ln.text)
            except json.JSONDecodeError:
                continue
            if row.get("stage") == stage:
                out.append(row.get("utt"))
        return out

    def s4(self):
        ko, en = self.cast.ko, self.cast.en
        # 발언 중 버튼 = 본인 반납 (floor_link.py:289-291, floor.py:224-227)
        self.seen("S4", MOD, rf"^발언권: release {ko} self ", AT["ko_release"], AT["en_request"], "버튼 반납")
        self.seen("S4", EN, r"^나: 발언 중$", AT["grant_en"], AT["en_say"], f"{en} 승인")
        # 무음 한도: 가짜 B 가 마지막 발화부터 잰다 (fake_b.py:166-174, device_link.py:24), A 가 floor_release timeout 을 보낸다 (node.py:437-440)
        said = self.seen("S4", EN, r"^보냄 #1: quiet after this$", AT["en_say"], AT["en_say"] + 2, "한 줄 말하고 멈춤")
        quiet = self.seen("S4", EN, r"^보냄: floor_release timeout$", AT["en_say"], AT["en_after"], "무음 반납을 보냄")
        if said and quiet:
            gap = quiet.mono - said.mono
            early, late = SILENCE_MARGIN
            self.add("S4", f"마지막 발화 → 무음 반납 (같은 로그 안, 기대 {SILENCE_LIMIT:.1f}초)",
                     SILENCE_LIMIT - early <= gap <= SILENCE_LIMIT + late, f"{en} {gap:.3f}초")
        self.seen("S4", MOD, rf"^발언권: release {en} timeout ", AT["en_say"], AT["en_after"], "진행자가 무음 반납을 받음")
        self.seen("S4", EN, r"^못 보냄: 마이크 닫힘$", AT["en_after"], AT["ko_request2"], "반납 뒤 친 말은 안 나감")
        self.plays("S4", EN, "after release", {MOD: 0, KO: 0, EN: 0})

    def s5(self):
        ko, mod = self.cast.ko, self.cast.mod
        lo, hi = AT["barge"], AT["ko_after_barge"]
        # 진행자 버튼 + 다른 발언자 = 끼어들기: 즉시 회수하고 진행자 발언 (floor.py:287-289)
        self.seen("S5", MOD, rf"^발언권: revoke {ko} barge_in · 발언자 {mod} ", lo, hi, "끼어들기 회수")
        self.seen("S5", KO, r"^나: 대기$", lo, hi, "회수된 단말이 대기")
        self.seen("S5", MOD, r"^나: 발언 중$", lo, hi, "진행자가 발언 중")
        # 끼어들기 · 진행자 회수 때 회수된 단말 말고 모두 재생 멈춤 (device_link.py STOPS, -242)
        for who in (MOD, EN):
            self.seen("S5", who, rf"^재생 멈춤: {ko}$", lo, hi, f"{self.cast.name(who)} 재생 멈춤")
        self.absent("S5", KO, r"^재생 멈춤: ", lo, hi, "회수된 단말 자신은 재생 멈춤 없음")
        self.seen("S5", KO, r"^못 보냄", AT["ko_after_barge"], AT["mod_say"], "회수 뒤 친 말은 안 나감 (device_link.py:26)")
        self.plays("S5", KO, "끼어들기 전 말", {MOD: 1, KO: 0, EN: 1})
        self.plays("S5", KO, "끼어든 뒤 말", {MOD: 0, KO: 0, EN: 0})
        self.plays("S5", MOD, "진행자 공지입니다", {MOD: 0, KO: 1, EN: 1})
        self.seen("S5", MOD, rf"^발언권: release {mod} self ", AT["mod_release"], AT["both"], "/screen toggle = 진행자 버튼: 반납 (floor.py:238-239, 284-286)")

    def s9(self):
        ko, en = self.cast.ko, self.cast.en
        lo, hi = AT["both"], AT["grant_en2"]
        a = self.seen("S9", MOD, rf"^발언권: request {ko} ", lo, hi, f"{ko} 요청이 대기열에")
        b = self.seen("S9", MOD, rf"^발언권: request {en} ", lo, hi, f"{en} 요청이 대기열에")
        if a and b:
            lines = self.logs[MOD].lines  # 같은 ms 에 찍힐 수 있어 시각이 아니라 줄 순서로 가른다
            first, second = (a, b) if lines.index(a) < lines.index(b) else (b, a)
            both = re.search(r"대기열 (\S+) ·", second.text)
            queue = both.group(1) if both else "-"
            came_first = first.text.split()[2]
            self.add("S9", "둘 다 대기열에 남고 자동 승인 없음 (floor.py:212)",
                     sorted(queue.split(",")) == sorted([ko, en]) and " 발언자 - " in second.text, show(self.cast.mod, second))
            # 도착 순서 대기가 기대 동작이다. 누구를 승인할지는 진행자가 고른다 (floor.py:263)
            self.add("S9", "도착 순서 (대기열 맨 앞이 먼저 온 쪽, floor.py:62·212)", queue.split(",")[0] == came_first,
                     f"대기열 {queue} · 먼저 온 쪽 {came_first} ({(second.mono - first.mono) * 1000:.0f}ms 차)")
        for who in (KO, EN):
            log, name = self.logs[who], self.cast.name(who)
            self.seen("S9", who, r"^나: 요청 중$", lo, hi, f"{name} 요청 중")
            # 늦게 닿은 쪽은 앞사람 요청 알림을 받을 때 버튼 표시가 지워져(floor_link.py:247) 잠깐 대기로 보인다
            found = log.find(r"^나: ", lo, hi) if log else []
            self.add("S9", f"{name} 상태 줄 (늦게 닿은 쪽은 요청 중 → 대기 → 요청 중 으로 깜빡인다)", None,
                     " → ".join(ln.text.removeprefix("나: ") for ln in found) or "-")
            last = found[-1] if found else None
            self.add("S9", f"{name} 는 두 요청 알림 뒤 요청 중", bool(last) and last.text == "나: 요청 중",
                     show(name, last) if last else "상태 줄 없음")
        # 승인은 대기열에 있는 아무나 (floor.py:258-264). 남은 쪽은 계속 요청 중
        self.seen("S9", MOD, rf"^발언권: grant {en} · 발언자 {en} · 발언 \d+ · 대기열 {ko} ", hi, AT["en_say2"], f"{en} 승인, {ko} 는 대기열에 남음")
        self.absent("S9", KO, r"^나: 대기$", hi, AT["grant_ko3"], f"{ko} 는 승인될 때까지 요청 중")
        self.plays("S9", EN, "동시 요청 뒤 말", {MOD: 1, KO: 1, EN: 0})

    def s6(self):
        ko = self.cast.ko
        kill = AT["ko_kill"]
        self.seen("S6", KO, r"^나: 발언 중$", AT["grant_ko3"], kill, f"{ko} 발언 중 (대기열에서 승인)")
        self.seen("S6", KO, r"^-9$", kill, kill + 3, "SIGKILL 로 죽음", tags=("exit",))
        # 강제 종료 → 브로커가 Will Delay(5초) 뒤 offline (presence.py:17, 46) → 진행자 Disconnect → 발언자면 회수 (floor.py:187-193)
        off = self.seen("S6", MOD, rf"^presence: {ko} offline$", kill, kill + 12, "진행자가 offline 을 받음")
        d = self.cross(KO, r"^!kill9", MOD, off)
        if d is not None:
            self.add("S6", "죽인 뒤 offline 까지 (T0 기준, 기대 Will Delay 5초 근처)", OFFLINE_BAND[0] <= d <= OFFLINE_BAND[1], f"약 {d:.1f}초")
        for who in (MOD, EN):
            self.seen("S6", who, rf"^발언권: revoke {ko} disconnect ", kill, AT["en_request3"], f"{self.cast.name(who)} 회수 알림")

    def s7(self):
        ko = self.cast.ko
        r = AT["ko_restart"]
        # 꺼진 동안 en 이 한 말: 진행자만 받고, 다시 켠 ko 는 받지 않는다(새 프로그램의 첫 접속은 Clean Start, node.py:541 paho 기본값)
        self.plays("S7", EN, "큐시험 하나", {MOD: 1, KO: 0, EN: 0})
        self.seen("S7", KO, r"^구독: ", r, AT["ko_request4"], "다시 켬 → 구독")
        self.seen("S7", KO, r"^발언권: resync ", r, AT["ko_request4"], "남은 상태 뒤 resync 를 받음")
        self.seen("S7", MOD, rf"^presence: {ko} online$", r, AT["ko_request4"], "진행자가 online 을 받음")
        # 다시 붙은 단말 → 진행자가 지금 상태를 다시 알림 (floor.py:199-201)
        self.seen("S7", MOD, r"^발언권: resync ", r, AT["ko_request4"], "진행자가 resync 를 보냄")
        self.absent("S7", KO, r"^버림: ", r, AT["en_request5"], "다시 켠 뒤 버린 발화 없음 (쌓인 발화가 안 옴)")
        self.seen("S7", KO, r"^나: 발언 중$", AT["grant_ko4"], AT["ko_again"], "다시 요청·승인")
        self.plays("S7", KO, "다시 켠 뒤 말", {MOD: 1, KO: 0, EN: 1})

    def s11(self):
        en = self.cast.en
        stop, cont = AT["en_stop"], AT["en_cont"]
        # 멈춤: TCP 는 열린 채 응답만 없다 → 브로커가 Keep Alive×1.5 뒤 끊고 Will Delay 뒤 offline (presence.py:18)
        # 시간은 합격선 없이 관찰값만 적는다. 멈춘 동안 offline·회수가 오는지만 판정한다.
        # 멈추기 1초 전에 발화를 보내므로(plan.py en_say5) 브로커가 마지막으로 받은 때 ≈ 멈춘 때 - 1초
        off = self.seen("S11", MOD, rf"^presence: {en} offline$", stop, cont, "진행자가 offline 을 받음 (멈춘 동안)")
        keep, will = self.link_values(EN)
        d = self.cross(EN, r"^!stop", MOD, off)
        if d is not None:
            self.add("S11", f"멈춘 뒤 offline 까지 시간 (T0 기준, 합격선 없음). 식 Keep Alive {keep}×1.5 + Will {will} = {1.5 * keep + will:.1f}초 "
                     "(presence.py:18), 문서 10.7~16.7초 (settings.py:20), 11/03 노트북 19~20초", None, f"약 {d:.1f}초")
        self.seen("S11", MOD, rf"^발언권: revoke {en} disconnect ", stop, cont, "발언 중이던 단말 회수")
        self.seen("S11", EN, r"^접속: ", cont, AT["mod_kill"], "다시 움직이면 스스로 다시 접속 (paho 재접속)")
        self.seen("S11", MOD, rf"^presence: {en} online$", cont, AT["mod_kill"], "진행자가 online 을 받음")
        log = self.logs[EN]
        dropped = log.find(r"^버림: ", cont, AT["mod_kill"]) if log else []
        self.add("S11", "다시 붙은 뒤 버린 줄 (같은 프로그램 재접속이라 쌓인 메시지가 올 수 있다)", None,
                 " · ".join(ln.text for ln in dropped) or "없음")

    def link_values(self, who):
        common = (self.meta.get(who) or {}).get("common") or {}
        return common.get("keepalive", KEEPALIVE), common.get("will_delay", WILL_DELAY)

    def s10(self, first_session):
        mod, ko = self.cast.mod, self.cast.ko
        kill, back = AT["mod_kill"], AT["mod_restart"]
        self.seen("S10", KO, r"^나: 발언 중$", AT["grant_ko6"], kill, f"{ko} 발언 중일 때 진행자가 죽음")
        lost = {}
        for who in (KO, EN):
            name = self.cast.name(who)
            off = self.seen("S10", who, rf"^presence: {mod} offline$", kill, back, f"{name} 가 진행자 offline 을 받음")
            d = self.cross(MOD, r"^!kill9", who, off)
            if d is not None:
                self.add("S10", f"{name}: 진행자 죽은 뒤 offline 까지 (T0 기준, 기대 5초 근처)", OFFLINE_BAND[0] <= d <= OFFLINE_BAND[1], f"약 {d:.1f}초")
            # 진행자 offline → 연결 끊김 (floor_link.py:259-262, 268-269)
            lost[who] = self.seen("S10", who, r"^나: 연결 끊김$", kill, back, f"{name} 연결 끊김")
        # 감지 뒤 mic 닫힘: 죽은 때가 아니라 offline 을 받아 연결 끊김이 된 때 닫는다 (node.py:517, device_link.py:95-97)
        edge = lost[KO].t if lost[KO] else AT["ko_after_lost"]
        self.seen("S10", KO, r"^보냄 #\d+: 진행자 끊긴 직후 말$", AT["ko_before_lost"], edge, "감지 전: 마이크 열림, 발화가 나감")
        self.seen("S10", KO, r"^못 보냄: 마이크 닫힘$", edge, AT["ko_btn_lost"], "감지 뒤: 마이크 닫힘")
        self.plays("S10", KO, "진행자 끊긴 직후 말", {KO: 0, EN: 1})
        self.plays("S10", KO, "끊김 감지 뒤 말", {KO: 0, EN: 0})
        self.seen("S10", KO, r"^버튼 무시 \(나: 연결 끊김\)$", AT["ko_btn_lost"], back, "끊긴 동안 버튼은 무시 (node.py:316-319)")
        # 진행자를 다시 켜면 새 epoch, 세션 없음 (node.py:501-503)
        for who in (KO, EN):
            self.seen("S10", who, r"^나: 세션 대기$", back, AT["restart_session"], f"{self.cast.name(who)} 세션 대기로 돌아옴")
        for who in WHO:
            ln = self.seen("S10", who, r"^발언권: session_start ", AT["restart_session"], AT["spawn"], f"{self.cast.name(who)} 새 세션")
            if who == MOD and ln:
                m = SESSION.search(ln.text)
                self.add("S10", "새 세션 ID 가 처음 것과 다르다", bool(m) and m.group(1) != first_session,
                         f"{first_session} → {m.group(1) if m else '-'}")

    def s8(self):
        # 진행자 1명 고정 결정이라 경고만 본다. 진행자 둘일 때 참여자 상태는 판정하지 않는다
        mod, extra = self.cast.mod, self.cast.extra
        a, b = sorted((mod, extra))
        lo, hi = AT["spawn"], AT["unspawn"]
        # 진행자 단말은 device_info 로 진행자 수를 센다. 접속한 진행자가 둘이면 경고 (device_info.py:154-160)
        self.seen("S8", MOD, rf"^경고: .*진행자 둘 {a},{b}", lo, hi, f"{mod} 경고")
        self.seen("S8", EN, rf"^경고: .*진행자 둘 {a},{b}", lo, hi, f"{extra} 경고 ({self.cast.en} Pi 에서 켬)", tags=("xerr",))
        self.seen("S8", MOD, r"^경고 풀림$", hi, AT["end"], "더 켠 진행자를 끄면 풀림")

    def general(self):
        for who in WHO:
            log, name = self.logs[who], self.cast.name(who)
            if log is None:
                self.add("공통", f"{name} 로그", False, "파일 없음")
                continue
            notes = [ln for ln in log.lines if ln.tag == "note"]
            self.add("공통", f"{name} 시각표 끝까지", any(ln.text == "시각표 끝" for ln in notes),
                     show(name, notes[-1]) if notes and notes[-1].t is not None else (notes[-1].text if notes else "-"))
            tb = [ln for ln in log.lines if "Traceback" in ln.text]
            self.add("공통", f"{name} Traceback 없음", not tb, show(name, tb[0]) if tb else "없음")
            bad = 0
            for ln in log.lines:
                if ln.tag in ("out", "xout") and ln.text.startswith("{"):
                    try:
                        json.loads(ln.text)
                    except json.JSONDecodeError:
                        bad += 1
            self.add("공통", f"{name} 계측 로그 JSON 줄이 모두 읽힘", bad == 0, f"못 읽은 줄 {bad}")
        mod = self.logs[MOD]
        refused = [ln for ln in mod.lines if ln.text.startswith("화면 조작 거부: ")] if mod else []
        # 화면 명령이 거부되면 가짜 B 가 사유를 찍는다 (node.py:377, fake_b.py:122-123)
        self.add("공통", f"{self.cast.mod} 화면 명령 거부 없음", mod is not None and not refused,
                 show(self.cast.mod, refused[0]) if refused and refused[0].t is not None else "없음")
        codes = {self.cast.name(w): m.get("code") for w, m in self.meta.items()}
        self.add("공통", "세 단말의 코드 해시가 같다", len(set(codes.values())) == 1 and len(codes) == 3,
                 " · ".join(f"{n} {c}" for n, c in codes.items()) or "meta 없음")
        # 코드 값이 바뀌었는데 plan.SILENCE_LIMIT 을 안 고치면 시각표가 무너져 S4 뒤가 줄줄이 FAIL 한다. 원인을 여기서 바로 보인다
        self.add("공통", "무음 한도: plan.SILENCE_LIMIT = 코드 값 (device_link.py:24)", SILENCE_LIMIT == SILENCE_LIMIT_S,
                 f"plan {SILENCE_LIMIT} · 코드 {SILENCE_LIMIT_S}")

    def run(self):
        first = self.s1()
        for check in (self.s2, self.s3, self.s4, self.s5, self.s6, self.s7, self.s8, self.s9, self.s11):
            check()
        self.s10(first)
        self.general()
        order = {f"S{i}": i for i in range(1, 12)}
        self.rows.sort(key=lambda r: order.get(r.sid, 99))
        return self.rows

    def report(self):
        rows = self.run()
        n_pass = sum(r.ok is True for r in rows)
        n_fail = sum(r.ok is False for r in rows)
        out = ["# 발언권 시나리오 판정 (S15P31E111-156)", "", f"폴더: {self.folder}", ""]
        for who in WHO:
            m = self.meta.get(who, {})
            keep, will = self.link_values(who)
            out.append(f"- {self.cast.name(who)} ({who}): 호스트 {m.get('hostname', '-')} · 코드 {m.get('code', '-')} · "
                       f"브로커 {m.get('broker', '-')} · Keep Alive {keep} · Will Delay {will} · T0 {m.get('t0', '-')}")
        out += ["", f"결과: PASS {n_pass} · FAIL {n_fail} · 관찰 {len(rows) - n_pass - n_fail}", "",
                "| S | 확인 | 판정 | 근거 (단말 시각 T0기준초 줄) |", "|---|---|---|---|"]
        for r in rows:
            verdict = "관찰" if r.ok is None else ("PASS" if r.ok else "**FAIL**")
            out.append(f"| {r.sid} | {r.what} | {verdict} | {r.proof.replace('|', '/')} |")
        return "\n".join(out) + "\n", n_fail


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("쓰는 법: python -m tools.floor_scenario.judge <로그 폴더>", file=sys.stderr)
        return 2
    text, n_fail = Judge(argv[0]).report()
    (Path(argv[0]) / "verdict.md").write_text(text, encoding="utf-8")
    print(text)
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
