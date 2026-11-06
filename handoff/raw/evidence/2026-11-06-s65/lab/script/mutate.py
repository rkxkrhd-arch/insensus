#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# mutate.py: 스크립트를 한 줄씩 망가뜨려 시험이 잡는지 본다 (S15P31E111-65). 저장소 사본에서만 고친다.
import shutil, subprocess, sys, tempfile
from pathlib import Path
SRC = Path(sys.argv[1])
CASES = [
 ("offline_judge.py", 'if r.canary_sent < 1 or r.canary_seen < r.canary_sent:', 'if False:', "test_offline_judge.py", "canary"),
 ("offline_judge.py", 'question = DNS_QUESTION.search(m["rest"] or "") if port == 53 else None', 'question = None', "test_offline_judge.py", "external_name"),
 ("offline_judge.py", 'if meta.get("route") not in ("default", "probe"):', 'if False:', "test_offline_judge.py", "no_route"),
 ("offline_judge.py", 'elif int(dropped[1]):', 'elif False:', "test_offline_judge.py", "capture_stats"),
 ("offline_judge.py", 'if JOURNAL_IGNORE.search(raw):', 'if False:', "test_offline_judge.py", "journal_noise"),
 ("offline_judge.py", 'if str(dst) == canary_ip:', 'if False:', "test_offline_judge.py", "canary or clean"),
 ("offline_capture.sh", '  remove_probe\n  if [ -n "$cursor" ]', '  if [ -n "$cursor" ]', "test_offline_capture.py", "probe", "trap remove_probe EXIT", "true"),
 ("offline_capture.sh", 'ping -c 1 -W 1 "$CANARY_IP" >/dev/null 2>&1\n  sleep 1\n  kill "$sampler"', 'sleep 1\n  kill "$sampler"', "test_offline_capture.py", "clean_run or invisible"),
 ("offline_capture.sh", '[ "$WHOLE_BOOT" -eq 1 ] || cursor=', 'true || cursor=', "test_offline_capture.py", "journal"),
 ("offline_capture.sh", 'WHOLE_BOOT=1; do_run; do_disarm ;;', 'WHOLE_BOOT=1; do_run; exit $? ;;', "test_offline_capture.py", "boot_run"),
 ("offline_lockdown.sh", 'state_has "unit $scope $unit" || state_add "unit $scope $unit $now"', 'state_add "unit $scope $unit $now"', "test_offline_lockdown.py", "recording_it_twice"),
 ("offline_lockdown.sh", '  [ "$MODE" = apply ] || return 0\n  state_has "unit', '  state_has "unit', "test_offline_lockdown.py", "default_is_plan"),
 ("offline_lockdown.sh", '[ "$kind" = unit ] && [ "$c" != masked ] && sc "$a" unmask "$b"', 'true', "test_offline_lockdown.py", "revert_turns_on or revert_restores"),
 ("offline_lockdown.sh", '[ "$2" = "$3" ] && return 0\n', '', "test_offline_lockdown.py", "ssid_comes"),
 ("offline_lockdown.sh", 'if [ "$ac" = no ]', 'if [ "$ac" = never ]', "test_offline_lockdown.py", "second_apply_profiles", "elif [ \"$ac\" = no ]", "elif [ \"$ac\" = never ]"),
 ("offline_lockdown.sh", 'if [ -e "$LOGSHIP_ENV" ]; then bad', 'if false; then bad', "test_offline_lockdown.py", "logship_env_back"),
 ("kiosk.sh", '--host-resolver-rules="$NO_OUTSIDE"', '--host-resolver-rules=$NO_OUTSIDE', "test_offline_lockdown.py", "one_argument"),
 ("kiosk.sh", '*) NO_OUTSIDE="$NO_OUTSIDE, EXCLUDE $APP_HOST" ;;', '*) ;;', "test_offline_lockdown.py", "screen_app_host"),
 ("kiosk.sh", '--host-resolver-rules="$NO_OUTSIDE" \\\n  --user-data-dir="$RUNTIME/e111-kiosk" ${E111_KIOSK_FLAGS:-} "$START"', '${E111_KIOSK_FLAGS:-} --host-resolver-rules="$NO_OUTSIDE" \\\n  --user-data-dir="$RUNTIME/e111-kiosk" "$START"', "test_offline_lockdown.py", "extra_flags"),
]
caught = 0
for case in CASES:
    name, old, new, test, key, *more = case
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "scripts"
        shutil.copytree(SRC, root, ignore=shutil.ignore_patterns("__pycache__", "mosquitto"))
        text = (root / name).read_text(encoding="utf-8")
        if old not in text:
            print(f"못 찾음 {name}: {old[:50]!r}"); caught = -999; continue
        text = text.replace(old, new)
        if more:
            text = text.replace(more[0], more[1])
        (root / name).write_text(text, encoding="utf-8")
        r = subprocess.run([sys.executable, "-m", "pytest", str(root / "tests" / test), "-q", "-x", "-k", key, "-p", "no:cacheprovider"], capture_output=True, text=True)
        result = "잡음" if r.returncode == 1 else f"못 잡음(rc={r.returncode})"
        caught += r.returncode == 1
        print(f"{result:8} {name:22} {old.splitlines()[0][:60]}", flush=True)
print(f"{caught}/{len(CASES)} 잡음")
