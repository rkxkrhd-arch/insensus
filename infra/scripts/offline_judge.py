#!/usr/bin/env python3
# offline_judge.py: 캡처 폴더 하나를 읽어 외부 접속 0건(T-OPS-02, N-01-AC1)을 판정한다 (S15P31E111-65)
#
# 돌려 보기 (Pi 나 노트북. 표준 라이브러리만 쓴다)
#   python3 offline_judge.py ~/e111-capture/<일시>                 표를 표준 출력에
#   python3 offline_judge.py <폴더> --json verdict.json            같은 값을 JSON 으로
#   python3 offline_judge.py <폴더> --local-net 192.168.30.0/24    개발망에서 예행할 때. 정식 판정이 아니라고 표시한다
#
# 입력은 offline_capture.sh 가 만든다: meta.env · tcpdump.txt · tcpdump.err · ss.txt · journal.txt
# 종료 코드: 0 통과 · 1 실패(외부로 나간 흔적 있음) · 2 판정 불가(캡처를 믿을 수 없음)
#
# 0건은 캡처가 죽어도 0건이다. 그래서 통과에는 아래가 다 있어야 한다.
#   - 확인 신호(canary): 캡처 처음과 끝에 일부러 보낸 패킷이 캡처에 보인다
#   - tcpdump 끝 통계: 정상 종료했고 드롭이 0 이다
#   - 기본 경로: 경로가 없으면 외부 시도는 패킷 없이 소켓에서 끝나서 캡처에 안 보인다 (route=default 또는 probe)
#   - ss 표본이 한 개 이상이다
#   - 해석하지 못한 줄이 없다
# 외부 흔적이 하나라도 있으면 위 조건과 상관없이 실패다.
#
# 세는 것:
#   외부 DNS: 포트 53 으로 나간 질의 중 이름이 단말·무선망 밖인 것. 묻는 서버가 무선망 안이어도 센다(10.42.0.1 의 dnsmasq 등)
#   외부 접속: 목적지가 허용망 밖인 패킷. 목적지:포트마다 센다
#   ss 외부 상대: 연결 상대가 허용망 밖인 소켓. 어느 프로세스인지 같이 적는다
#   저널 의심 줄: 끄기로 한 것이 돌았거나 이름 풀이가 실패한 흔적. 사람이 읽고 정한다

import argparse
import collections
import dataclasses
import ipaddress
import json
import re
import sys
from pathlib import Path

PASS = "통과"
FAIL = "실패"
UNVERIFIABLE = "판정 불가"
EXIT_CODES = {PASS: 0, FAIL: 1, UNVERIFIABLE: 2}

# 확인 신호를 보내는 주소. TEST-NET-1 이라 실제 통신에는 나오지 않는다 (RFC 5737). offline_capture.sh 와 같은 값
CANARY_IP = "192.0.2.1"

# 단말 안 · 무선망 안 · 링크 안. 무선망 대역은 common.json network 값이다 (device-config.md §4)
LOCAL_NETS = (
    "127.0.0.0/8",
    "10.42.0.0/24",
    "169.254.0.0/16",
    "224.0.0.0/4",
    "255.255.255.255/32",
    "0.0.0.0/32",
    "::1/128",
    "::/128",
    "fe80::/10",
    "ff00::/8",
)
LOCAL_NAME_SUFFIXES = (".local", ".localhost", ".home.arpa")

# tcpdump -nn -tttt. -i any 면 시각 뒤에 "인터페이스 방향" 이 붙고, 옛 판은 없다
TCPDUMP_LINE = re.compile(
    r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+\s+"
    r"(?:(?P<iface>\S+)\s+(?:In|Out|M|B|P)\s+)?"
    r"(?P<family>IP6?)\s+(?P<src>\S+)\s+>\s+(?P<dst>\S+):(?:\s+(?P<rest>.*))?$"
)
DNS_QUESTION = re.compile(r"\b(?:A|AAAA|PTR|HTTPS|SVCB|SRV|TXT|CNAME|MX|NS|SOA|ANY)\?\s+(\S+?)\.?\s+\(\d+\)")
DROPPED = re.compile(r"(\d+) packets? dropped by kernel")
SS_PROCESS = re.compile(r'users:\(\("([^"]+)"')

# 브로커에 못 붙은 "Network is unreachable" 은 넣지 않는다. 무선망이 뜨기 전에 흔히 나오고 외부 접속이 아니다
JOURNAL_TRACES = (
    ("이름 풀이", r"Temporary failure in name resolution|Name or service not known|Could not resolve|Temporary failure resolving|ERR_NAME_NOT_RESOLVED"),
    ("시간 동기", r"systemd-timesyncd|Contacted time server|Timed out waiting for reply from"),
    ("apt", r"apt-daily|apt\.systemd\.daily|Failed to fetch"),
    ("업데이트 알림", r"PackageKit|packagekit"),
    ("Pi Connect", r"rpi-connect"),
    ("연결성 검사", r"connectivity: |connectivity check"),
    ("로그 운반", r"e111-logship"),
    ("모델 다운로드", r"huggingface\.co|hf_hub"),
)
JOURNAL_TRACE = re.compile("|".join(f"(?P<t{i}>{p})" for i, (_, p) in enumerate(JOURNAL_TRACES)))
JOURNAL_IGNORE = re.compile(r"\bsudo(?:\[\d+\])?:")


@dataclasses.dataclass
class Result:
    verdict: str = PASS
    exit_code: int = 0
    formal: bool = True
    host: str = ""
    canary_seen: int = 0
    canary_sent: int = 0
    samples: int = 0
    unparsed: int = 0
    dns_external: dict = dataclasses.field(default_factory=dict)
    packets_external: dict = dataclasses.field(default_factory=dict)
    ss_external: dict = dataclasses.field(default_factory=dict)
    journal_hits: list = dataclasses.field(default_factory=list)
    problems: list = dataclasses.field(default_factory=list)
    extra_nets: list = dataclasses.field(default_factory=list)

    def lines(self):
        head = self.verdict if self.formal else f"{self.verdict} (허용망을 넓혔다: 정식 T-OPS-02 판정이 아니다. {', '.join(self.extra_nets)})"
        out = [
            f"# 외부 접속 판정: {head}",
            "",
            f"- 단말 {self.host or '?'}",
            f"- 외부 DNS 조회 {sum(self.dns_external.values())}건 · 외부 접속 {sum(self.packets_external.values())}건 · "
            f"ss 외부 상대 {sum(self.ss_external.values())}건 · 저널 의심 {len(self.journal_hits)}줄",
            f"- 캡처 확인: 확인 신호 {self.canary_seen}/{self.canary_sent} · ss 표본 {self.samples}개 · 해석 못 한 줄 {self.unparsed}개",
        ]
        for title, table in (("외부 DNS 조회", self.dns_external), ("외부 접속", self.packets_external), ("ss 외부 상대", self.ss_external)):
            if table:
                out += ["", f"## {title}", ""] + [f"- {n}회 {k}" for k, n in sorted(table.items(), key=lambda kv: (-kv[1], kv[0]))]
        if self.journal_hits:
            out += ["", "## 저널 의심 줄 (앞 20줄)", ""] + [f"- [{label}] {line}" for label, line in self.journal_hits[:20]]
        if self.problems:
            out += ["", "## 캡처를 믿을 수 없는 이유", ""] + [f"- {p}" for p in self.problems]
        return out


def _nets(texts):
    return [ipaddress.ip_network(t) for t in texts]


def _ip(text):
    ip = ipaddress.ip_address(text.split("%")[0])
    return getattr(ip, "ipv4_mapped", None) or ip


def _is_local(ip, nets):
    return any(ip.version == n.version and ip in n for n in nets)


def _split_addr(family, text):
    """tcpdump 주소 칸 → (주소, 포트 또는 None). 포트는 점 뒤에 붙는다."""
    if family == "IP":
        parts = text.split(".")
        if len(parts) == 5:
            return _ip(".".join(parts[:4])), int(parts[4])
        return _ip(text), None
    head, dot, tail = text.rpartition(".")
    if dot and tail.isdigit():
        try:
            return _ip(head), int(tail)
        except ValueError:
            pass  # ::ffff:1.2.3.4 처럼 포트 없는 주소의 마지막 점
    return _ip(text), None


def _is_local_name(name, nets):
    n = name.rstrip(".").lower()
    if "." not in n or n.endswith(LOCAL_NAME_SUFFIXES):
        return True
    try:
        if n.endswith(".in-addr.arpa"):
            return _is_local(_ip(".".join(reversed(n[: -len(".in-addr.arpa")].split(".")))), nets)
        if n.endswith(".ip6.arpa"):
            nibbles = "".join(reversed(n[: -len(".ip6.arpa")].split(".")))
            return _is_local(_ip(":".join(nibbles[i : i + 4] for i in range(0, 32, 4))), nets)
    except ValueError:
        return False  # 주소로 읽히지 않는 역방향 이름은 밖으로 친다
    return False


def _read_tcpdump(path, nets, canary_ip, r):
    dns, packets = collections.Counter(), collections.Counter()
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not raw.strip():
            continue
        m = TCPDUMP_LINE.match(raw)
        if not m:
            r.unparsed += 1
            continue
        try:
            dst, port = _split_addr(m["family"], m["dst"])
        except ValueError:
            r.unparsed += 1
            continue
        if str(dst) == canary_ip:
            r.canary_seen += 1
            continue
        question = DNS_QUESTION.search(m["rest"] or "") if port == 53 else None
        if question and not _is_local_name(question[1], nets):
            dns[question[1]] += 1
        elif not _is_local(dst, nets):
            packets[f"{dst}:{port}" if port is not None else str(dst)] += 1
    r.dns_external, r.packets_external = dict(dns), dict(packets)


def _read_ss(path, nets, canary_ip, r):
    found = collections.Counter()
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.startswith("# "):
            r.samples += 1
            continue
        fields = raw.split()
        if not fields:
            continue
        if len(fields) < 6 or fields[0] not in ("tcp", "udp"):
            r.unparsed += 1
            continue
        host, _, port = fields[5].rpartition(":")
        if port == "*":
            continue  # 듣고만 있는 소켓
        try:
            peer = _ip(host.strip("[]"))
        except ValueError:
            r.unparsed += 1
            continue
        if str(peer) == canary_ip or _is_local(peer, nets):
            continue
        process = SS_PROCESS.search(raw)
        found[f"{peer}:{port} {process[1] if process else '?'}"] += 1
    r.ss_external = dict(found)


def _read_journal(path, r):
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if JOURNAL_IGNORE.search(raw):
            continue
        m = JOURNAL_TRACE.search(raw)
        if m:
            label = JOURNAL_TRACES[int(m.lastgroup[1:])][0]
            r.journal_hits.append((label, raw.strip()))


def _read_meta(path):
    meta = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        key, eq, value = raw.partition("=")
        if eq:
            meta[key.strip()] = value.strip()
    return meta


def judge(folder, extra_nets=()):
    folder = Path(folder)
    r = Result()
    missing = [n for n in ("meta.env", "tcpdump.txt", "tcpdump.err", "ss.txt", "journal.txt") if not (folder / n).is_file()]
    if missing:
        r.problems.append(f"파일 없음: {', '.join(missing)}")

    meta = _read_meta(folder / "meta.env") if (folder / "meta.env").is_file() else {}
    r.host = meta.get("host", "")
    r.extra_nets = list(extra_nets)
    r.formal = not r.extra_nets
    nets = _nets(LOCAL_NETS) + _nets(r.extra_nets)
    canary_ip = meta.get("canary_ip") or CANARY_IP
    r.canary_sent = int(meta.get("canary_sent") or 0)

    if (folder / "tcpdump.txt").is_file():
        _read_tcpdump(folder / "tcpdump.txt", nets, canary_ip, r)
    if (folder / "ss.txt").is_file():
        _read_ss(folder / "ss.txt", nets, canary_ip, r)
    if (folder / "journal.txt").is_file():
        _read_journal(folder / "journal.txt", r)

    if r.canary_sent < 1 or r.canary_seen < r.canary_sent:
        r.problems.append(f"확인 신호가 캡처에 다 안 보인다 ({r.canary_seen}/{r.canary_sent}). tcpdump 가 죽었거나 경로가 없다")
    if meta.get("route") not in ("default", "probe"):
        r.problems.append(f"기본 경로가 없다 (route={meta.get('route', '')!r}). 외부 시도가 패킷 없이 소켓에서 끝나 캡처에 안 보인다")
    if r.samples < 1:
        r.problems.append("ss 표본이 없다")
    if r.unparsed:
        r.problems.append(f"해석하지 못한 줄 {r.unparsed}개")
    if (folder / "tcpdump.err").is_file():
        dropped = DROPPED.search((folder / "tcpdump.err").read_text(encoding="utf-8", errors="replace"))
        if not dropped:
            r.problems.append("tcpdump 끝 통계가 없다. 정상 종료하지 않았다")
        elif int(dropped[1]):
            r.problems.append(f"tcpdump 가 패킷 {dropped[1]}개를 놓쳤다")

    if r.dns_external or r.packets_external or r.ss_external or r.journal_hits:
        r.verdict = FAIL
    elif r.problems:
        r.verdict = UNVERIFIABLE
    r.exit_code = EXIT_CODES[r.verdict]
    return r


def main(argv=None):
    ap = argparse.ArgumentParser(description="외부 접속 0건 판정 (T-OPS-02)")
    ap.add_argument("folder", help="offline_capture.sh 가 만든 폴더")
    ap.add_argument("--local-net", action="append", default=[], help="허용망을 더한다. 개발망 예행용이고 정식 판정이 아니라고 표시한다")
    ap.add_argument("--json", help="결과를 JSON 파일로도 쓴다")
    args = ap.parse_args(argv)
    r = judge(args.folder, args.local_net)
    print("\n".join(r.lines()))
    if args.json:
        Path(args.json).write_text(json.dumps(dataclasses.asdict(r), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return r.exit_code


if __name__ == "__main__":
    sys.exit(main())
