# test_dashboard.py: 대시보드 JSON 과 Alloy 라벨, 쿼리가 읽는 칸이 운반기 줄에 있는지, row 배치·표시 규칙 (S15P31E111-207)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/monitoring -q
#
# Grafana·Loki 없이 파일만 본다. 쿼리가 실제로 값을 내는지는 infra/monitoring/README.md "노트북에서 확인하기" 로 본다.
# 칸 이름은 e111-logship sample 이 내는 줄과 맞춘다. sample 의 칸이 진짜 읽기 함수와 같은지는 test_logship.py 가 본다.
# 접힌 row 의 패널은 row 의 "panels" 안에 든다 (Grafana 저장 형식). 그래서 패널을 볼 때는 row 안까지 펼친다.
# 발화 추적 row (S15P31E111-183): 쿼리의 계측 줄 이름이 계약(contract.eventlog.Stage)에 있는지, 발화 키 변수로 거르는지.
# 자체망 2회차 관측 (S15P31E111-220): 재시작은 systemd Started 줄로, 이어폰 출력 재시작, -218 오디오 장치 줄 약속, 새 표 셋.

import importlib.machinery
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO / "backend"))

from contract.eventlog import Stage  # noqa: E402

DASHBOARD = json.loads((ROOT / "ec2/grafana/dashboards/e111-pi.json").read_text(encoding="utf-8"))
ALLOY = (ROOT / "ec2/alloy.alloy").read_text(encoding="utf-8")
LABELS = {"job", "host", "kind", "unit", "level"}  # 스트림 라벨. 늘리면 Loki 스트림이 그만큼 곱절이 된다

# 위에서 아래로 row 순서와 그 안의 패널 (11/10 관제 요청: 한눈에 → … → 로그, 로그만 기본 접힘).
# 발화 추적(-183)은 백엔드를 --log 로 띄운 단말만 차서 로그 바로 위에 접어 둔다
LAYOUT = {
    "한눈에": ["연결 단말", "최저 입력 전압", "최고 온도", "백엔드 재시작 합", "단말 현황"],
    "전원": ["입력 전압·저전압", "코어·레일 합 전력"],
    "열·성능": ["온도·팬", "CPU%·코어 최대", "클럭·스로틀", "스레드 CPU 상위"],
    "메모리·저장": ["남은 메모리 추이", "스왑 사용", "SD 쓰기", "디스크 여유"],
    "오디오·백엔드": ["사운드카드 연결", "USB 끊김·리셋", "오디오 이상", "백엔드 재시작 추이", "오디오 장치", "백엔드 상태"],
    "네트워크": ["단말 주소", "마지막 전송", "Wi-Fi 신호", "접속·끊김", "MQTT 사건"],
    "고정 제원": ["고정 제원표"],
    "발화 추적": ["계측 줄 수", "버림·안 보냄", "말 끝→STT 결과", "재생 지시→첫 샘플", "한 발화의 줄", "화면 명령"],
    "로그": ["백엔드 종료 기록", "E111 로그"],
}
HOST_COLORS = {"ssafy-01": "green", "ssafy-02": "blue", "ssafy-03": "orange", "ssafy-04": "purple"}
# 정상·이상 표시에 쓰는 색 (11/10 「밤티」 피드백: 정상은 무채색, 이상만 색). 회색은 사운드카드 연결 타임라인의 「연결」 칸
STATE_COLORS = {"text", "transparent", "orange", "red", "#6e7079"}
# 「단말 현황」 열 순서 (DESIGN.md)
FLEET_COLUMNS = ["단말", "상태", "마지막 수신 s", "온도 °C", "입력 전압 V", "전력 W", "CPU 최대 %", "남은 메모리 GB",
                 "사운드카드", "백엔드", "자동 재시작", "IP", "Wi-Fi dBm"]

# 재배치 전(43175a0) 대시보드가 읽던 것. 재배치 뒤에도 같은 집계로 남아 있어야 한다 ("기존 쿼리는 살린다")
# 뺀 것 (-220): 「백엔드 재시작 추이」의 max(backend_restarts). NRestarts 는 손으로 재시작하면 0 부터라 11/10 자체망의
# systemctl 재시작 4번을 0 으로 보였다. 지금은 systemd Started 줄을 센다 (아래 test_backend_restarts_count_started_lines)
OLD_FIELD_QUERIES = {
    ("max", "avg_over_time", "cpu_pct"), ("max", "avg_over_time", "pmic_core_w"), ("max", "avg_over_time", "pmic_total_w"),
    ("max", "max_over_time", "cap_now"),
    ("max", "max_over_time", "cpu_core_max_pct"), ("max", "max_over_time", "disk_write_mb_min"),
    ("max", "max_over_time", "fan_rpm"), ("max", "max_over_time", "soft_now"), ("max", "max_over_time", "swap_used_mb"),
    ("max", "max_over_time", "temp_c"), ("max", "max_over_time", "thr_now"), ("max", "max_over_time", "uv_now"),
    ("min", "min_over_time", "mem_avail_mb"), ("min", "min_over_time", "pmic_ext5v_v"),
}
OLD_LINE_FILTERS = {"^접속: ", "^끊김: ", "^접속 실패: ", "^보냄 #", "^버림: ", "이어폰 출력 이상", "마이크 입력 이상",
                    "켜 있는 동안 소리가", "Main process exited|Failed with result|Scheduled restart job"}


def load_logship():
    loader = importlib.machinery.SourceFileLoader("e111_logship_dash", str(ROOT / "pi/e111-logship"))
    spec = importlib.util.spec_from_loader("e111_logship_dash", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def sample_lines(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sample")
    load_logship().sample(folder, ["ssafy-91", "ssafy-92"], minutes=60)
    got = []
    for f in sorted(folder.glob("*/*.jsonl")):
        got += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
    return got


def rows():
    return [p for p in DASHBOARD["panels"] if p["type"] == "row"]


def panels():
    """row 가 아닌 패널 전부. 접힌 row 안의 것까지."""
    got = []
    for p in DASHBOARD["panels"]:
        if p["type"] == "row":
            got += p.get("panels", [])
        else:
            got.append(p)
    return got


def panel(title):
    [p] = [p for p in panels() if p["title"] == title]
    return p


def exprs():
    return [t["expr"] for p in panels() for t in p.get("targets", [])]


def json_fields(expr):
    """'| json v="temp_c"' · '| json ip="wlan0_ip", mac="wlan0_mac"' → {뽑은 이름: 줄의 칸 이름}."""
    m = re.search(r"\| json ((?:\w+=\"\w+\"(?:, )?)+)", expr)
    return dict(re.findall(r'(\w+)="(\w+)"', m.group(1))) if m else {}


def kind_of(expr):
    m = re.search(r'kind="(\w+)"', expr)
    return m.group(1) if m else None


def layout():
    """화면에 놓인 순서대로 {row 제목: [패널 제목 …]}. 펼친 row 는 다음 row 까지의 패널, 접힌 row 는 안에 든 패널."""
    got, current = {}, None
    for p in DASHBOARD["panels"]:
        if p["type"] == "row":
            current = p["title"]
            got[current] = [c["title"] for c in sorted(p.get("panels", []), key=lambda c: (c["gridPos"]["y"], c["gridPos"]["x"]))]
        else:
            assert current is not None, f"row 밖 패널: {p['title']}"
            got[current].append(p["title"])
    return got


def defaults(p):
    return p.get("fieldConfig", {}).get("defaults", {})


def steps(p):
    return [(s["value"], s["color"]) for s in defaults(p)["thresholds"]["steps"]]


# ---------- Alloy·라벨 ----------


def test_alloy_labels_stay_low_cardinality():
    """제원·상태 칸을 라벨로 올리지 않는다. 조회할 때 | json 으로 펼친다."""
    block = re.search(r"stage\.labels \{\s*values = \{([^}]*)\}", ALLOY).group(1)
    assert {k.split("=")[0].strip() for k in block.split(",") if k.strip()} == {"host", "kind", "unit", "level"}
    assert 'values = {job = "e111"}' in ALLOY


def test_alloy_keeps_non_log_lines_as_json():
    """msg 만 남기는 것은 kind=log 줄뿐이다. status·spec 줄은 JSON 그대로 남아야 | json 으로 읽힌다."""
    assert re.search(r'stage\.match \{\s*selector = "\{kind=\\"log\\"\}"', ALLOY)
    assert ALLOY.count("stage.output") == 1


def test_queries_select_only_low_cardinality_labels():
    for expr in exprs():
        for selector in re.findall(r"\{([^{}]*)\}", expr.replace("{{", "").replace("}}", "")):
            names = {part.split("=")[0].rstrip("!~ ").strip() for part in re.split(r",\s*", selector) if "=" in part}
            assert names <= LABELS, expr


def test_every_queried_field_is_in_the_lines(sample_lines):
    """쿼리가 | json 으로 읽는 칸이 그 kind 의 줄에 있어야 한다. 이름이 어긋나면 패널이 말없이 빈다."""
    have = {}
    for line in sample_lines:
        have.setdefault(line["kind"], set()).update(line)
    for expr in exprs():
        fields = set(json_fields(expr).values())
        if fields:
            assert fields <= have[kind_of(expr)], (expr, fields - have[kind_of(expr)])


def test_old_queries_are_kept():
    """재배치 전 쿼리가 같은 집계·같은 칸·같은 거르는 문구로 남아 있다."""
    now = set()
    for expr in exprs():
        m = re.match(r'(\w+) by \(host\) \((\w+)\(\{[^}]*\} \| json v="(\w+)"', expr)
        if m:
            now.add(m.groups())
    assert OLD_FIELD_QUERIES <= now, OLD_FIELD_QUERIES - now
    filters = {f for e in exprs() for f in re.findall(r'\|~ "([^"]+)"', e)}
    assert OLD_LINE_FILTERS <= filters, OLD_LINE_FILTERS - filters


# ---------- 배치 ----------


def test_rows_in_order_and_every_panel_in_a_row():
    assert layout() == LAYOUT


def test_only_trace_and_logs_rows_are_collapsed_and_logs_last():
    assert [(r["title"], r["collapsed"]) for r in rows()][-2:] == [("발화 추적", True), ("로그", True)]
    assert all(not r["collapsed"] and r["panels"] == [] for r in rows()[:-2])
    assert DASHBOARD["panels"][-1]["title"] == "로그"


def test_panel_ids_are_unique():
    ids = [p["id"] for p in DASHBOARD["panels"]] + [c["id"] for r in rows() for c in r.get("panels", [])]
    assert len(ids) == len(set(ids))


def cells(p):
    g = p["gridPos"]
    assert g["x"] + g["w"] <= 24, p["title"]
    return {(x, y) for x in range(g["x"], g["x"] + g["w"]) for y in range(g["y"], g["y"] + g["h"])}


def test_panels_do_not_overlap():
    """화면에 펼쳐진 것(row 줄 + 펼친 row 의 패널)끼리, 접힌 row 안의 패널끼리 겹치지 않는다."""
    taken = set()
    for p in DASHBOARD["panels"]:
        c = cells(p)
        assert not c & taken, p["title"]
        taken |= c
    for r in rows():
        inner = set()
        for p in r.get("panels", []):
            c = cells(p)
            assert not c & inner, p["title"]
            assert p["gridPos"]["y"] > r["gridPos"]["y"], p["title"]
            inner |= c


def test_titles_are_short():
    for p in panels() + rows():
        assert len(p["title"]) <= 12, p["title"]
        assert ":" not in p["title"], p["title"]  # 묶음 이름은 row 가 맡는다


# ---------- 표시: 단위·소수점·임계·색 ----------


@pytest.mark.parametrize("kind", ["stat", "timeseries", "state-timeline"])
def test_numeric_panels_set_unit_and_decimals(kind):
    for p in (p for p in panels() if p["type"] == kind):
        assert defaults(p).get("unit"), p["title"]
        assert isinstance(defaults(p).get("decimals"), int), p["title"]


def walk(obj):
    """dict·list 안의 dict 를 모두 돈다."""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def test_no_background_fill():
    """배경 칠하기 없음: stat 은 글자 색만, 표 칸은 글자 색만, 시계열 임계는 점선만."""
    for p in panels():
        if p["type"] == "stat":
            assert p["options"]["colorMode"] in ("value", "none"), p["title"]
        for node in walk(p.get("fieldConfig", {})):
            cell = node.get("cellOptions") if isinstance(node.get("cellOptions"), dict) else None
            if node.get("id") == "custom.cellOptions":
                cell = node["value"]
            if cell:
                assert cell["type"] in ("auto", "color-text"), p["title"]
            style = node.get("thresholdsStyle")
            if style:
                assert style["mode"] in ("off", "dashed"), p["title"]


def test_normal_is_neutral_and_only_trouble_has_color():
    """임계·매핑의 색은 무채색·주황·빨강뿐이다. 초록 같은 「정상」 색은 없다 (단말 색 고정은 따로)."""
    for p in panels():
        fc = p.get("fieldConfig", {})
        host_props = [o for o in fc.get("overrides", []) if o["matcher"]["options"].startswith("^ssafy-0")]
        for node in walk({k: v for k, v in fc.items() if k != "overrides"} | {"o": [o for o in fc.get("overrides", []) if o not in host_props]}):
            if "steps" in node:
                assert {s["color"] for s in node["steps"]} <= STATE_COLORS, p["title"]
            if "text" in node and "color" in node and isinstance(node["color"], str):
                assert node["color"] in STATE_COLORS, (p["title"], node)
            if node.get("id") == "color" and isinstance(node.get("value"), dict) and "fixedColor" in node["value"]:
                assert node["value"]["fixedColor"] in STATE_COLORS, p["title"]


def test_input_voltage_red_below_4_9():
    assert steps(panel("최저 입력 전압")) == [(None, "red"), (4.9, "text")]
    assert steps(panel("입력 전압·저전압")) == [(None, "transparent"), (4.9, "red")]  # 4.9 V 빨간 점선 하나
    assert fleet_prop("입력 전압 V", "thresholds")["steps"] == [{"color": "red", "value": None}, {"color": "text", "value": 4.9}]


def test_temperature_70_80():
    assert steps(panel("최고 온도")) == [(None, "text"), (70, "orange"), (80, "red")]
    assert steps(panel("온도·팬")) == [(None, "transparent"), (70, "orange"), (80, "red")]
    assert [(s["value"], s["color"]) for s in fleet_prop("온도 °C", "thresholds")["steps"]] == [
        (None, "text"), (70, "orange"), (80, "red")]


def override_props(p, pattern):
    return [prop for o in defaults_overrides(p) if o["matcher"]["options"] == pattern for prop in o["properties"]]


def defaults_overrides(p):
    return p["fieldConfig"]["overrides"]


def fixed_color(props):
    return [x["value"]["fixedColor"] for x in props if x["id"] == "color"]


@pytest.mark.parametrize("title,suffix", [("입력 전압·저전압", "저전압 비트"), ("클럭·스로틀", "저전압")])
def test_undervoltage_bit_is_red(title, suffix):
    assert fixed_color(override_props(panel(title), f".* {suffix}$")) == ["red"]


def test_hosts_have_the_same_color_everywhere():
    """시계열마다 단말 색이 같다. 단말 색 다음에 오는 덮어쓰기(저전압 빨강 등)가 이긴다."""
    assert "red" not in HOST_COLORS.values()  # 빨강은 경보(저전압)에만 쓴다
    series = [p for p in panels() if p["type"] == "timeseries"]
    assert len(series) >= 12
    for p in series:
        for host, color in HOST_COLORS.items():
            assert fixed_color(override_props(p, f"^{host}( .*)?$")) == [color], (p["title"], host)


def test_host_colors_only_on_timeseries():
    for p in panels():
        if p["type"] != "timeseries":
            assert not any(o["matcher"]["options"].startswith("^ssafy-0") for o in p.get("fieldConfig", {}).get("overrides", [])), p["title"]


def test_timeseries_style():
    """얇은 부드러운 선, 옅은 채움, 표 범례(값 패널은 last·min·max, 횟수 막대는 합), 툴팁 전체·내림차순."""
    for p in (p for p in panels() if p["type"] == "timeseries"):
        c = defaults(p)["custom"]
        assert c["lineWidth"] == 1, p["title"]
        if c.get("drawStyle") != "bars":
            assert c["lineInterpolation"] == "smooth" and c["fillOpacity"] <= 10, p["title"]
        legend = p["options"]["legend"]
        assert legend["displayMode"] == "table" and legend["calcs"] in (["lastNotNull", "min", "max"], ["sum"]), p["title"]
        assert p["options"]["tooltip"] == {"mode": "multi", "sort": "desc"}, p["title"]


def test_same_line_same_height():
    lines = {}
    for p in DASHBOARD["panels"]:
        if p["type"] != "row":
            lines.setdefault(p["gridPos"]["y"], set()).add(p["gridPos"]["h"])
    assert all(len(h) == 1 for h in lines.values()), lines


def test_descriptions_are_one_short_line():
    for p in panels():
        desc = p.get("description", "")
        assert desc and "\n" not in desc and len(desc) <= 60, (p["title"], len(desc))


# ---------- 한눈에: KPI 4개 + 단말 현황 표 ----------


def test_kpis_are_small_quiet_stats():
    for title in LAYOUT["한눈에"][:4]:
        p = panel(title)
        assert p["type"] == "stat" and p["gridPos"]["h"] == 3 and p["gridPos"]["w"] == 6, title
        o = p["options"]
        assert (o["colorMode"], o["graphMode"], o["textMode"]) == ("value", "area", "value"), title
        assert p["targets"][0]["queryType"] == "range", title  # instant 는 화면 앱에서 표 한 장으로 합쳐진다


def test_connected_kpi_shows_ok_over_total():
    """값 = 연결 수 × 100 + 전체 수 → 「2 / 3」. 모두 연결이면 기본 글자색, 하나라도 끊기면 빨강."""
    p = panel("연결 단말")
    expr = p["targets"][0]["expr"]
    assert "[3m]" in expr and "[$__range]" in expr and ") * 100 + " in expr
    [m] = defaults(p)["mappings"]
    assert m["options"]["203"] == {"text": "2 / 3", "color": "red", "index": m["options"]["203"]["index"]}
    assert m["options"]["404"]["text"] == "4 / 4" and m["options"]["404"]["color"] == "text"
    assert m["options"]["0"]["text"] == "0 / 0"


def fleet_prop(column, pid):
    [value] = [x["value"] for x in override_props(panel("단말 현황"), column) if x["id"] == pid]
    return value


def test_fleet_table_one_row_per_host_in_order():
    p = panel("단말 현황")
    assert p["gridPos"]["w"] == 24 and 7 <= p["gridPos"]["h"] <= 8
    tr = {t["id"]: t["options"] for t in p["transformations"]}
    assert tr["groupBy"]["fields"]["host"]["operation"] == "groupby"  # 단말마다 한 줄
    org = tr["organize"]
    shown = [n for n in sorted(org["indexByName"], key=org["indexByName"].get) if not org["excludeByName"].get(n)]
    assert [org["renameByName"].get(n, n) for n in shown] == FLEET_COLUMNS
    assert p["options"]["sortBy"] == [{"displayName": "단말", "desc": False}]
    for column in FLEET_COLUMNS:  # 줄바꿈 없게 열마다 최소 폭
        assert fleet_prop(column, "custom.minWidth") >= 70, column


def test_fleet_table_marks_down_hosts_by_last_line_age():
    """마지막 수신 = 화면 시간 끝(${__to}) − 마지막 줄 시각. 180초 넘으면 끊김(빨강)."""
    calcs = [t["options"] for t in panel("단말 현황")["transformations"] if t["id"] == "calculateField"]
    first = calcs[0]["binary"]
    assert first["left"] == {"fixed": "${__to}"} and first["right"]["matcher"]["options"] == "Time (max)"
    [down] = [m for m in fleet_prop("상태", "mappings") if m["options"].get("result", {}).get("text") == "끊김"]
    assert down["options"]["from"] > 180 and down["options"]["result"]["color"] == "red"


def test_sound_card_timeline_grey_when_connected_red_when_missing():
    [m] = defaults(panel("사운드카드 연결"))["mappings"]
    assert m["options"]["1"]["color"] == "#6e7079" and m["options"]["0"]["color"] == "red"


# ---------- 표·로그 패널 ----------


def test_spec_table_looks_back_a_week():
    """제원 줄은 하루 한 번·부팅 때만 온다. 대시보드 기본 6시간으로는 표가 빈다."""
    table = panel("고정 제원표")
    assert table["timeFrom"] == "7d"
    assert kind_of(table["targets"][0]["expr"]) == "spec"


@pytest.mark.parametrize("title", ["단말 주소", "고정 제원표", "백엔드 상태"])
def test_table_columns_are_the_extracted_fields(title):
    """표의 묶기·이름 바꾸기가 쿼리에서 뽑은 이름을 그대로 가리킨다."""
    table = panel(title)
    extracted = set(json_fields(table["targets"][0]["expr"]))
    group = next(t for t in table["transformations"] if t["id"] == "groupBy")["options"]["fields"]
    assert set(group) - {"host", "Time"} == extracted
    rename = next(t for t in table["transformations"] if t["id"] == "organize")["options"]["renameByName"]
    assert {k.removesuffix(" (last)") for k in rename} - {"host", "Time (max)"} == extracted


AUDIO_FORMATS = {  # 백엔드가 내는 경고 문구 (이 문구가 바뀌면 「오디오 이상」 패널이 0 이 된다)
    "backend/device/audio_out.py": ["이어폰 출력 이상 %d회 (그중 못 받은 것 %d회, 누적 %d회)", "켜 있는 동안 소리가 %d번 끊겼다"],
    "backend/device/audio_in.py": ["마이크 입력 이상 %d회 (그중 유실 %d회, 유실 누적 %d회)"],
}


def test_audio_panel_regexes_match_backend_messages():
    regexes = [m.group(1) for t in panel("오디오 이상")["targets"] if (m := re.search(r'\| regexp "([^"]+)"', t["expr"]))]
    assert len(regexes) == 3
    messages = []
    for rel, formats in AUDIO_FORMATS.items():
        source = (REPO / rel).read_text(encoding="utf-8")
        for fmt in formats:
            assert fmt in source, (rel, fmt)
            messages.append("2026-11-10 09:00:00,000 WARNING device.x " + fmt % ((3,) * fmt.count("%d")))
    for rx in regexes:
        hits = [re.search(rx, msg) for msg in messages]
        assert [h.group("n") for h in hits if h] == ["3"], rx  # 문구 하나에만, 앞 숫자를 뽑는다


EAR_RESTART = "이어폰 출력이 죽었다 - 장치가 %.1f초 동안 소리를 안 가져갔다. 닫고 쌓인 소리 %.1f초를 버린다"


def test_earphone_restart_is_counted_from_the_device_b_warning():
    """11/10 01 의 「이어폰 출력이 죽었다」 4번이 「오디오 이상」에 안 잡혔다 (-220). 이 경고 한 줄 = 출력 한 번 다시 열기."""
    assert EAR_RESTART in (REPO / "backend/device/device_b.py").read_text(encoding="utf-8")
    [t] = [t for t in panel("오디오 이상")["targets"] if t["legendFormat"].endswith("이어폰 출력 재시작")]
    assert "count_over_time" in t["expr"]
    pattern = re.search(r'\|~ "([^"]+)"', t["expr"]).group(1)
    line = "2026-11-10 17:16:48,026 WARNING device.device_b " + EAR_RESTART % (54.9, 0.0)  # 11/10 ssafy-01 첫 번째
    assert re.search(pattern, line)
    assert not re.search(pattern, "2026-11-10 17:16:48,045 INFO device.device_b 이어폰 출력을 다시 열었다 (44100Hz, …)")


# 11/11 노트북 systemd 255 사용자 유닛으로 뽑은 관리자 줄. 자동 재시작(Restart=on-failure)에는 Stopped 줄이 없다.
# 그래서 손 재시작·자동 재시작·부팅을 다 잡는 줄은 Started 하나다
SYSTEMD_LINES = {
    "start": "Started e111-backend.service - E111 단말 백엔드 (MQTT 제어 + 버튼·LED).",
    "stopping": "Stopping e111-backend.service - E111 단말 백엔드 (MQTT 제어 + 버튼·LED)...",
    "stopped": "Stopped e111-backend.service - E111 단말 백엔드 (MQTT 제어 + 버튼·LED).",
    "exited": "e111-backend.service: Main process exited, code=dumped, status=6/ABRT",
    "failed": "e111-backend.service: Failed with result 'core-dump'.",
    "scheduled": "e111-backend.service: Scheduled restart job, restart counter is at 1.",
}


def line_filter(expr):
    m = re.search(r'\|~ "((?:[^"\\]|\\.)+)"', expr)
    return m.group(1).replace("\\\\", "\\")  # LogQL 문자열 안의 \\. → 정규식 \.


def test_backend_restarts_count_started_lines():
    """KPI·추이가 NRestarts 대신 백엔드 유닛의 Started 줄을 센다. 추이의 둘째 값은 비정상 종료(Main process exited)."""
    kpi = panel("백엔드 재시작 합")["targets"][0]["expr"]
    start, crash = (t["expr"] for t in panel("백엔드 재시작 추이")["targets"])
    for expr in (kpi, start, crash):
        assert 'kind="log", unit="e111-backend.service"' in expr and "backend_restarts" not in expr
    assert "[$__range]" in kpi and "[$__interval]" in start
    for expr, want in ((kpi, {"start"}), (start, {"start"}), (crash, {"exited"})):
        assert {k for k, line in SYSTEMD_LINES.items() if re.search(line_filter(expr), line)} == want, expr


CARD_LINES = [  # -218 과 정한 줄 약속 (11/11 관제 지시). 백엔드 로거 INFO 한 줄. 바꾸려면 -218 과 같이 바꾼다
    ("2026-11-11 10:00:00,000 INFO device.alsa_card 오디오 장치 빠짐 card=2 id=Device",
     {"event": "빠짐", "card": "2", "alsa_id": "Device", "gone_s": None}),
    ("2026-11-11 10:06:17,000 INFO device.alsa_card 오디오 장치 돌아옴 card=3 id=Device 빠져 있던 시간=377.0s",
     {"event": "돌아옴", "card": "3", "alsa_id": "Device", "gone_s": "377.0"}),
]


def test_audio_device_table_reads_the_218_line_contract():
    expr = panel("오디오 장치")["targets"][0]["expr"]
    regex = re.search(r'\| regexp "([^"]+)"', expr).group(1)
    for line, want in CARD_LINES:
        assert re.search(line_filter(expr), line)
        assert re.search(regex, line).groupdict() == want
    assert not re.search(regex, "2026-11-10 17:16:02,563 INFO device.alsa_card 마이크 카드가 돌아왔다: card2 (…)")
    names = next(t for t in panel("오디오 장치")["transformations"] if t["id"] == "filterFieldsByName")
    assert set(names["options"]["include"]["names"]) == {"Time", "host"} | set(re.findall(r"\(\?P<(\w+)>", regex))


@pytest.mark.parametrize("title,kind", [("스레드 CPU 상위", "threads"), ("오디오 장치", "log")])
def test_event_tables_list_lines_newest_first_with_only_chosen_columns(title, kind):
    """한 줄 = 한 사건이라 묶지 않는다. 고른 열만 남기고(라벨·원문 줄은 뺀다) 새것이 위."""
    table = panel(title)
    assert kind_of(table["targets"][0]["expr"]) == kind
    tr = {t["id"]: t["options"] for t in table["transformations"]}
    assert "groupBy" not in tr
    shown = tr["filterFieldsByName"]["include"]["names"]
    assert set(tr["organize"]["indexByName"]) == set(shown) and set(tr["organize"]["renameByName"]) == set(shown)
    if kind != "log":
        assert set(json_fields(table["targets"][0]["expr"])) == set(shown) - {"Time", "host"}
    assert table["options"]["sortBy"] == [{"displayName": "시각", "desc": True}]


def test_last_ship_table_one_row_per_host_with_age_and_longest_gap():
    """마지막 전송 = 단말마다 마지막 kind=ship 줄 시각. 지난 s 180 넘으면 빨강, 범위 안 최대 간격 180 넘으면 주황."""
    table = panel("마지막 전송")
    expr = table["targets"][0]["expr"]
    assert kind_of(expr) == "ship" and json_fields(expr) == {"sent": "sent_bytes", "gap": "gap_s"}
    group = next(t for t in table["transformations"] if t["id"] == "groupBy")["options"]["fields"]
    assert {k: v["aggregations"] for k, v in group.items()} == {"host": [], "sent": ["last"], "gap": ["max"], "Time": ["max"]}
    calc = next(t for t in table["transformations"] if t["id"] == "calculateField")["options"]["binary"]
    assert calc["left"] == {"fixed": "${__to}"} and calc["right"]["matcher"]["options"] == "Time (max)"
    assert threshold_steps(table, "지난 s") == [(None, "text"), (180, "red")]
    assert threshold_steps(table, "최대 간격 s") == [(None, "text"), (180, "orange")]


def threshold_steps(table, column):
    [value] = [x["value"] for x in override_props(table, column) if x["id"] == "thresholds"]
    return [(s["value"], s["color"]) for s in value["steps"]]


def test_usb_panel_sums_the_per_minute_counts():
    queries = [t["expr"] for t in panel("USB 끊김·리셋")["targets"]]
    assert [json_fields(e)["v"] for e in queries] == ["usb_disconnect", "usb_hub_reset"]
    assert all(e.startswith("sum by (host) (sum_over_time(") for e in queries)  # 칸이 이미 1분 동안의 수다


def test_exit_panel_matches_systemd_manager_lines():
    """「백엔드 종료 기록」이 거르는 문구가 운반기 표본(11/10 노트북 systemd 255 모양)의 관리자 줄에 걸린다."""
    expr = panel("백엔드 종료 기록")["targets"][0]["expr"]
    assert 'unit="e111-backend.service"' in expr
    pattern = re.search(r'\|~ "([^"]+)"', expr).group(1)
    assert re.search(pattern, "e111-backend.service: Main process exited, code=dumped, status=6/ABRT")


# ---------- 발화 추적 (S15P31E111-183) ----------


def trace_panels():
    [row] = [r for r in rows() if r["title"] == "발화 추적"]
    return row["panels"]


def test_the_utterance_panel_filters_by_the_key_variable():
    assert "$utt" in panel("한 발화의 줄")["targets"][0]["expr"]
    assert "utt" in [v["name"] for v in DASHBOARD["templating"]["list"]]


def test_stage_names_in_queries_exist_in_the_contract():
    known, seen = {s.value for s in Stage}, set()
    for p in trace_panels():
        for target in p.get("targets", []):
            for name in re.findall(r'\\"stage\\":\\"\(?([a-z_|]+)\)?\\"', target["expr"]):  # LogQL 안의 \"stage\":\"이름\"
                assert set(name.split("|")) <= known, target["expr"]
                seen |= set(name.split("|"))
    assert {"asr_done", "play_start", "dropped", "screen_cmd"} <= seen  # 이름을 하나도 못 찾고 통과하지 않게
