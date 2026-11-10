# clock.py: 단말 사이 벽시계 차를 로그만으로 추정한다.
#
# 왜 필요한가. 말 끝 → 첫 소리는 단말 둘에 걸친다. mono_ns 는 단말마다 시작점이 달라 뺄 수 없고, wall_ms 는 NTP 로
# 맞췄을 때만 믿는다. 핫스팟에는 NTP 가 없을 수 있다 (infra/version-pin.md "오프라인 운용 시 시계 기준은 미정").
#
# 방법. NTP 와 같다. 단말 A → B 와 B → A 의 지연을 벽시계로 재면
#   재서 얻은 값   d_ab = 진짜 지연(ab) + θ      d_ba = 진짜 지연(ba) − θ      θ = B 시계 − A 시계
#   추정값         θ ≈ (d_ab − d_ba) / 2
#   오차 상한      |오차| ≤ (d_ab + d_ba) / 2     두 쪽 지연이 다른 만큼 틀린다. 그래서 표에 이 값을 같이 적는다
#
# 자료는 새로 안 만든다. 진짜 경로에 이미 있는 mqtt_pub → mqtt_recv 와 floor_pub → floor_recv 를 쓴다.
# 쪽마다 **제일 짧은 값**을 쓴다. 앞 사건에 밀려 늦게 받은 표본은 시계 차가 아니다.
#
# ⚠️ 세션 동안 시계 차가 일정하다고 본다. 시계가 도중에 움직이면(NTP 가 붙는 순간) 틀린다. 안 쟀다.
# ⚠️ 두 단말이 직접 주고받지 않았으면 제3 단말을 거쳐 더한다. 오차 상한도 그만큼 는다.

from collections import defaultdict, deque


def _pub_key(line):
    extra = line.get("extra") or {}
    if line["stage"] == "mqtt_pub":
        return "utt", line.get("utt")
    if line["stage"] == "floor_pub":
        return "floor", extra.get("epoch"), extra.get("seq")
    return None


def _recv_key(line):
    extra = line.get("extra") or {}
    if line["stage"] == "mqtt_recv":
        return "utt", line.get("utt")
    if line["stage"] == "floor_recv":
        return "floor", extra.get("epoch"), extra.get("seq")
    return None


def one_way(lines):
    """{(보낸 단말, 받은 단말): [벽시계 지연 ms, …]}."""
    pubs = {}
    for line in lines:
        key = _pub_key(line)
        if key is not None:
            pubs.setdefault(key, line)
    delays = defaultdict(list)
    for line in lines:
        key = _recv_key(line)
        pub = pubs.get(key) if key is not None else None
        if pub is not None and pub["device"] != line["device"]:
            delays[pub["device"], line["device"]].append(line["wall_ms"] - pub["wall_ms"])
    return delays


class Clocks:
    """offset(a, b) = b 시계 − a 시계 (ms). 잴 수 없으면 None."""

    def __init__(self, pairs):
        self.pairs = pairs  # 직접 잰 쌍. {"a", "b", "offset_ms", "half_rtt_ms", "n_ab", "n_ba"}
        self._edges = defaultdict(dict)
        for p in pairs:
            self._edges[p["a"]][p["b"]] = p["offset_ms"]
            self._edges[p["b"]][p["a"]] = -p["offset_ms"]

    def offset(self, a, b):
        if a == b:
            return 0
        seen = {a: 0.0}
        todo = deque([a])
        while todo:
            at = todo.popleft()
            for next_, step in self._edges[at].items():
                if next_ not in seen:
                    seen[next_] = seen[at] + step
                    todo.append(next_)
        return seen.get(b)


def estimate(lines):
    """줄에서 Clocks 를 만든다."""
    delays = one_way(lines)
    pairs = []
    for a, b in sorted(delays):
        if a < b and (b, a) in delays:
            ab, ba = min(delays[a, b]), min(delays[b, a])
            pairs.append({"a": a, "b": b, "offset_ms": (ab - ba) / 2, "half_rtt_ms": (ab + ba) / 2,
                          "n_ab": len(delays[a, b]), "n_ba": len(delays[b, a])})
    return Clocks(pairs)
