#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""S15P31E111-183: 제품 코드를 한 줄씩 망가뜨려 시험이 fail 하는지 본다. 복사본에서 돈다. 작업 트리는 안 건드린다."""
import shutil, subprocess, sys, tempfile
from pathlib import Path

repo, python, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
TESTS = ["backend/contract", "backend/device/tests/test_device_b_trace.py", "backend/device/tests/test_audio_out.py", "backend/device/tests/test_asr_in.py",
         "backend/device/tests/test_screen_ws.py", "backend/tools/utt_trace", "backend/control/tests/test_mqtt_log.py",
         "backend/tests/test_main.py", "backend/tests/test_device_b_end_to_end.py"]
M = [
 ("잃은 줄: 말하는 단말 줄을 안 본다", "backend/tools/utt_trace/rows.py", 'speaker_lost = (["mqtt_pub"] if pub is None else []) + [s for s in SPEAKER_STAGES if s not in speaker]', "speaker_lost = []"),
 ("잃은 줄: 듣는 단말 줄을 안 본다", "backend/tools/utt_trace/rows.py", "lost = [s for s in expected if s not in got]", "lost = []"),
 ("잃은 줄: 옮기지 않는 발화에도 MT 줄을 기대한다", "backend/tools/utt_trace/rows.py", "expected = LISTENER_STAGES + (MT_STAGES if _translated(got) else ())", "expected = LISTENER_STAGES + MT_STAGES"),
 ("잃은 줄: 아무 줄도 없는 단말을 안 적는다", "backend/tools/utt_trace/rows.py", 'return "no_recv", ["mqtt_recv"]', 'return "ok", []'),
 ("구간: 시계 차를 안 뺀다", "backend/tools/utt_trace/rows.py", "net = _minus(net_raw, clocks.offset(sender, listener)) if listener is not None else None", "net = net_raw"),
 ("구간: 화면 앱 시각 여유를 없앤다", "backend/tools/utt_trace/rows.py", "if -CLIENT_SLACK_MS * before <= gap < best_gap and abs(gap) < best_gap:", "if 0 <= gap < best_gap:"),
 ("시계: 제일 긴 지연을 쓴다", "backend/tools/utt_trace/clock.py", "ab, ba = min(delays[a, b]), min(delays[b, a])", "ab, ba = max(delays[a, b]), max(delays[b, a])"),
 ("시계: 부호를 뒤집는다", "backend/tools/utt_trace/clock.py", '"offset_ms": (ab - ba) / 2', '"offset_ms": (ba - ab) / 2'),
 ("표: p95 를 내림으로 고른다", "backend/tools/utt_trace/report.py", "math.ceil(p / 100 * len(ordered))", "int(p / 100 * len(ordered))"),
 ("읽기: 겹침을 시각으로만 본다", "backend/tools/utt_trace/lines.py", "key = json.dumps(line, sort_keys=True)", 'key = (line["device"], line["stage"], line["mono_ns"])'),
 ("원문: EventLog 가 안 지운다", "backend/contract/eventlog.py", "if not self.keep_text:\n                    del extra[field]", "pass"),
 ("줄: 지나간 시각을 안 찍는다", "backend/contract/eventlog.py", "mono_ns = at_ns\n", "pass\n"),
 ("줄: utt 에서 세션을 안 읽는다", "backend/contract/eventlog.py", "session, turn = split_utt(utt)", "pass"),
 ("줄: 못 쓰면 터진다", "backend/contract/eventlog.py", "except (OSError, ValueError):", "except KeyError:"),
 ("첫 소리: 앞 발화를 안 기다린다", "backend/device/audio_out.py", "self._marks.append((self._in_total + 1, tag))", "self._marks.append((self._out_total + 1, tag))"),
 ("첫 소리: 중단한 소리를 위치에서 안 뺀다", "backend/device/audio_out.py", "self._out_total = self._in_total  #", "pass  #"),
 ("재생 끝: 다 나갔을 때 다음 pull 을 기다린다", "backend/device/audio_out.py", "if self._out_total < self._in_total:\n                self._marks.append((self._in_total, tag))\n                return", "self._marks.append((self._in_total, tag))\n            return"),
 ("말 끝: VAD 구간 끝을 안 옮긴다", "backend/device/device_b.py", "at_ns = last_ns - int(max(0.0, blocks * BLOCK_FRAMES / SAMPLE_RATE - end_s) * 1e9)", "at_ns = last_ns"),
 ("말 끝: 개방의 세션 대신 지금 세션을 쓴다", "backend/device/device_b.py", "session = self._turn_session\n", "session = self._session_id\n"),
 ("재생: 표시를 안 켠다", "backend/device/device_b.py", "ear.watch(lambda tag, at_ns: self._heard.put((tag, at_ns)))", "pass"),
 ("재생: 키를 받은 때가 아니라 꺼낸 때의 세션으로 만든다 (키 없음)", "backend/device/device_b.py", "utt = utt_key(self._session_id, event.turn, event.sender, event.index) if self._tracing else None", "utt = None"),
 ("재생: 첫 소리를 합성 시각으로 찍는다", "backend/device/play_trace.py", "self._ear.mark_first((Stage.PLAY_START, self._utt, {}, self._cmd_ns))", 'self._log.event(Stage.PLAY_START, self._utt, from_cmd_ms=999)'),
 ("사람용 줄: 재생 줄에 원문을 쓴다", "backend/device/device_b.py", 'self._shown(" ".join(said))', '" ".join(said)'),
 ("사람용 줄: 못 넘긴 문장에 원문을 쓴다", "backend/device/device_b.py", '_log.warning("루프가 닫혀 A 에 못 넘겼다: %s", self._brief(event))', '_log.warning("루프가 닫혀 A 에 못 넘겼다: %r", event)'),
 ("화면: 허용 칸을 안 본다", "backend/device/screen_ws.py", "fields |= {k: entry[k] for k in CLIENT_FIELDS if _short_value(entry.get(k))}", 'fields |= {k: v for k, v in entry.items() if k not in ("ev", "t_ms", "turn")}'),
 ("화면: client.log 를 명령으로 본다", "backend/device/screen_ws.py", "if kind == CLIENT_LOG:", "if False:"),
 ("화면: 이상한 ev 에 터진다", "backend/device/screen_ws.py", "stage = CLIENT_STAGES.get(ev) if isinstance(ev, str) else None", "stage = CLIENT_STAGES.get(ev)"),
 ("화면: 결과 줄에 cmd_id 를 안 쓴다", "backend/device/screen_ws.py", "cmd_id=found[2] if found is not None else None", "cmd_id=None"),
 ("A: floor_pub 를 안 쓴다", "backend/control/node.py", "mqtt_log.floor_published(node.log, msg)\n", "pass\n"),
 ("A: floor_recv 를 안 쓴다", "backend/control/node.py", "mqtt_log.floor_received(node.log, data)\n", "pass\n"),
 ("A: 진짜 B 판에도 원문을 쓴다", "backend/control/node.py", "show_text=device is None or args.log_text", "show_text=True"),
 ("main: A 와 B 에 다른 로그를 준다", "backend/main.py", "buttons=GpioInput if args.gpio else None, log=log)", "buttons=GpioInput if args.gpio else None, log=EventLog(args.name))"),
 ("AI: VAD 구간 끝을 안 넘긴다", "ai/src/interp/common/types.py", "speech_end_s: float | None = None", "speech_end_s: float | None = 0.0"),
]
rows, survived = [], 0
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / "repo"
    shutil.copytree(repo, work, ignore=shutil.ignore_patterns(".git", ".venv", "node_modules", "dist", "__pycache__", "models", "data", "power-tests"))
    for name, rel, old, new in M:
        path = work / rel
        text = path.read_text(encoding="utf-8")
        if text.count(old) != 1:
            rows.append((name, rel, f"찾은 수 {text.count(old)}", "-"))
            survived += 1
            continue
        path.write_text(text.replace(old, new), encoding="utf-8")
        try:
            tests = ["ai/tests/unit/test_transcriber.py"] if rel.startswith("ai/") else TESTS
            env_py = sys.argv[4] if rel.startswith("ai/") else python
            cmd = [env_py, "-m", "pytest", *tests, "-q", "-x", "-p", "no:cacheprovider", "--tb=no", "--no-header"]
            env = {"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin", "PYTHONPATH": "ai/src" if rel.startswith("ai/") else ""}
            run = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=300, env=env)
            failed = [x for x in run.stdout.splitlines() if x.startswith("FAILED")]
            verdict = "잡음" if run.returncode == 1 else f"못 잡음 (종료 {run.returncode})"
            survived += run.returncode != 1
            rows.append((name, rel, verdict, failed[0].split("::")[-1][:70] if failed else "-"))
        finally:
            path.write_text(text, encoding="utf-8")
        print(rows[-1], flush=True)
lines = ["| 망가뜨린 것 | 파일 | 결과 | 처음 fail 한 시험 |", "|---|---|---|---|"] + [f"| {a} | `{b}` | {c} | {d} |" for a, b, c, d in rows]
lines += ["", f"{len(rows)}곳 중 못 잡은 곳 {survived}"]
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(lines[-1])
