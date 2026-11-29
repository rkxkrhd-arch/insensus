# cost.py: 계측 로그 비용을 잰다 (S15P31E111-183)
#
# 돌려 보기 (backend/ 에서)
#   python -m tools.utt_trace.cost [--log <로그 파일 …>] [--n 20000] [--per-hour 360] [--hours 8] [--cap-mb 200] [--out cost.json]
#
# 재는 것
#   줄당 시간     꺼져 있을 때 · 켜졌을 때. 켠 쪽은 파이프 뒤의 cat 에 쓴다. systemd 아래 표준 출력이 파이프다
#   장치 스레드   이어폰 _pull 한 번. 표시를 안 켠 것과 켠 것
#   발화당 줄 수 · 바이트, 하루치 크기   --log 로 준 진짜 회차의 줄에서 센다
#
# ⚠️ 하루치 크기는 줄의 바이트로 잰 값이다. journald 는 메타데이터를 더하고 압축도 한다. 200MB 상한과의 비교는 눈금이다.
# ⚠️ 표준 라이브러리만 쓴다. 단말에서 그대로 돌린다.

import argparse
import io
import json
import statistics
import subprocess
import time
from collections import Counter
from pathlib import Path

from contract.eventlog import EventLog, Stage
from device.audio_out import EarOutput
from tools.utt_trace import lines as lines_mod

BLOCK = 960  # 24kHz 모노 16비트 20ms. 이어폰이 한 번에 꺼내 가는 양


def _spread(samples):
    ordered = sorted(samples)
    return {"n": len(ordered), "p50": ordered[len(ordered) // 2], "p99": ordered[int(len(ordered) * 0.99)],
            "max": ordered[-1], "mean": round(statistics.fmean(ordered), 1)}


def _time_ns(n, call):
    samples = []
    for _ in range(n):
        started = time.perf_counter_ns()
        call()
        samples.append(time.perf_counter_ns() - started)
    return samples


def bench_event(n=20_000):
    """EventLog.event 한 번의 시간. 꺼짐은 ns, 켬(파이프)은 µs 다."""
    fields = dict(msg_id="9f3c2b7a1d4e4f6a8b0c1d2e3f405162", translate=True)
    utt = "s-e0000001-1/12/ssafy-02/3"
    off = EventLog("ssafy-01")
    off_ns = _time_ns(n, lambda: off.event(Stage.MQTT_RECV, utt, **fields))

    cat = subprocess.Popen(["cat"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, encoding="utf-8")
    try:
        on = EventLog("ssafy-01", cat.stdin)
        on_ns = _time_ns(n, lambda: on.event(Stage.MQTT_RECV, utt, **fields))
    finally:
        cat.stdin.close()
        cat.wait()

    sample = io.StringIO()
    EventLog("ssafy-01", sample).event(Stage.MQTT_RECV, utt, **fields)
    return {"off_ns": _spread(off_ns), "on_pipe_us": _spread([x / 1000 for x in on_ns]),
            "line_bytes": len(sample.getvalue().encode("utf-8"))}


class _NoSink:
    samplerate = 24_000

    def open(self, pull):
        self.pull = pull

    def close(self):
        pass


def bench_pull(n=20_000):
    """이어폰 _pull 한 번의 시간 (ns). 예산은 20 ms 다. 켠 쪽은 시작·끝 표시를 번갈아 단다."""

    def run(watched):
        sink = _NoSink()
        ear = EarOutput(sink)
        utterance = ear.open()
        if watched:
            ear.watch(lambda tag, at_ns: None)
        samples, pcm = [], b"\x01\x00" * (BLOCK // 2)
        for i in range(n):
            if i % 50 == 0:
                ear.mark_first("시작")
            ear.write(pcm, utterance)
            if i % 50 == 49:
                ear.mark_last("끝")
            started = time.perf_counter_ns()
            sink.pull(BLOCK)
            samples.append(time.perf_counter_ns() - started)
        ear.close()
        return _spread(samples)

    return {"unwatched_ns": run(False), "watched_ns": run(True)}


def log_size(lines):
    """진짜 회차의 줄에서 발화당 줄 수 · 바이트. 발화 하나 = mqtt_pub 하나다. 발언권·마이크·화면 줄도 나눠 넣는다."""
    utterances = sum(1 for x in lines if x["stage"] == "mqtt_pub")
    bytes_by, lines_by = Counter(), Counter()
    for line in lines:
        lines_by[line["device"]] += 1
        bytes_by[line["device"]] += len(json.dumps(line, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) + 1
    per = max(utterances, 1)
    return {
        "utterances": utterances,
        "lines": len(lines),
        "lines_per_utterance": round(len(lines) / per, 2),
        "bytes_per_utterance": round(sum(bytes_by.values()) / per, 1),
        "mean_line_bytes": round(sum(bytes_by.values()) / max(len(lines), 1), 1),
        "devices": {d: {"lines_per_utterance": round(lines_by[d] / per, 2), "bytes_per_utterance": round(bytes_by[d] / per, 1)}
                    for d in sorted(lines_by)},
        "stages": dict(Counter(x["stage"] for x in lines).most_common()),
    }


def daily(bytes_per_utterance, per_hour, hours, cap_mb):
    """한 단말 하루치. 줄 크기만 본다 (머리 ⚠️)."""
    utterances = per_hour * hours
    mb = bytes_per_utterance * utterances / 1_000_000
    return {"per_hour": per_hour, "hours": hours, "utterances_per_day": utterances, "mb_per_day": mb,
            "cap_mb": cap_mb, "days_to_cap": cap_mb / mb if mb else None}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="계측 로그 비용")
    p.add_argument("--log", nargs="*", default=[], help="진짜 회차의 로그 파일. 주면 발화당 줄 수와 하루치 크기를 낸다")
    p.add_argument("--n", type=int, default=20_000, help="시간을 잴 횟수")
    p.add_argument("--per-hour", type=int, default=360, help="시간당 발화 수. 기본은 10초에 하나")
    p.add_argument("--hours", type=int, default=8, help="하루 운용 시간")
    p.add_argument("--cap-mb", type=int, default=200, help="journald 상한 (infra/scripts/setup_base.sh)")
    p.add_argument("--out", help="결과 JSON 을 쓸 파일")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    result = {"event": bench_event(args.n), "pull": bench_pull(args.n)}
    if args.log:
        size = log_size(lines_mod.load(args.log).lines)
        result["log"] = size
        result["daily_by_device"] = {d: daily(v["bytes_per_utterance"], args.per_hour, args.hours, args.cap_mb)
                                     for d, v in size["devices"].items()}
    text = json.dumps(result, ensure_ascii=False, indent=1)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
