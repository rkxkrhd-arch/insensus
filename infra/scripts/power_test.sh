#!/usr/bin/env bash
# power_test.sh — N-07 언더볼티지·발열 시험 절차 A~D 자동 실행 (infra-spec §4 "N-07 합격 기준", T-HW-02/03)
#
# 사용: bash power_test.sh            # A 5분 / B 10분 / C 10분 / D 5분 (약 30분)
#       bash power_test.sh --quick    # 각 30초 (절차 점검용)
#       bash power_test.sh --stage B  # 한 단계만
# 결과: ~/e111-power/<일시>/power.csv, events.log, summary.md
# 필요: stress-ng (setup_base.sh 가 설치), C 단계는 litert-lm + gemma4-e2b (없으면 stress-ng 로 대체하고 경고)
# 주의: 단계 E(배터리 잔량 낮음)는 자동화하지 않음 — 배터리 구성에서 C·D 를 다시 돌린다.
set -uo pipefail

A_S=300; B_S=600; C_S=600; D_S=300
ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --quick) A_S=30; B_S=30; C_S=30; D_S=30 ;;
    --stage) ONLY="$2"; shift ;;
    *) echo "unknown arg: $1"; exit 2 ;;
  esac; shift
done

HERE="$(cd "$(dirname "$0")" && pwd)"
RUN="$HOME/e111-power/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$RUN"
CSV="$RUN/power.csv"; EV="$RUN/events.log"; SUM="$RUN/summary.md"
export POWER_STAGE_FILE="$RUN/stage"
VENV="${E111_VENV:-$HOME/e111/gemma-translator/venv}"
LL="$VENV/bin/litert-lm"
MODEL="${MODEL_NAME:-gemma4-e2b}"
NCPU="$(nproc)"

ev() { printf '%s %s\n' "$(date '+%H:%M:%S')" "$*" | tee -a "$EV"; }
set_stage() { echo "$1" >"$POWER_STAGE_FILE"; ev "=== 단계 $1 시작 ($2초): $3"; }
has() { command -v "$1" >/dev/null 2>&1; }

# ---- 준비 ----
ev "시험 시작. 결과 디렉터리 $RUN"
ev "host=$(hostname) kernel=$(uname -r) boot_uptime_s=$(cut -d. -f1 /proc/uptime)"
ev "throttled 시작값 $(vcgencmd get_throttled | cut -d= -f2)  temp $(vcgencmd measure_temp | cut -d= -f2)  psu_max_mA $(od -An -tu4 --endian=big /sys/firmware/devicetree/base/chosen/power/max_current 2>/dev/null | tr -d ' ')"
if [ "$(vcgencmd get_throttled | cut -d= -f2)" != "0x0" ]; then
  ev "경고: 시작 전 throttled 가 0x0 이 아님 — 이력 비트가 남아 있음. 재부팅 뒤 다시 시작하는 것이 원칙(N-07 준비 단계)"
fi
has stress-ng || { ev "stress-ng 없음 → sudo apt-get install stress-ng (setup_base.sh)"; exit 1; }
journalctl --disk-usage >/dev/null 2>&1 && ev "journal: $(journalctl --disk-usage 2>/dev/null | tail -1)"
[ -d /var/log/journal ] || ev "경고: persistent journal 없음 — 재부팅하면 원인을 못 봄 (WP-102)"

bash "$HERE/power_monitor.sh" "$CSV" 1 &
MON=$!
trap 'ev "중단"; kill $MON 2>/dev/null; pkill -P $$ 2>/dev/null; exit 130' INT TERM
sleep 2

run_stage() { [ -z "$ONLY" ] || [ "$ONLY" = "$1" ]; }

# ---- A 유휴 ----
if run_stage A; then
  set_stage A "$A_S" "유휴 (화면 앱만)"
  sleep "$A_S"
fi

# ---- B CPU 전부하 ----
if run_stage B; then
  set_stage B "$B_S" "stress-ng --cpu $NCPU"
  stress-ng --cpu "$NCPU" --timeout "${B_S}s" --metrics-brief >>"$EV" 2>&1
fi

# ---- C 실제 추론 반복 ----
if run_stage C; then
  if [ -x "$LL" ] && "$LL" list 2>/dev/null | awk -v m="$MODEL" '$1==m{f=1} END{exit !f}'; then
    set_stage C "$C_S" "litert-lm run $MODEL 반복 (ASR/TTS 는 아직 없음 → 백엔드 연결 뒤 실제 파이프라인으로 교체)"
    end=$(( $(date +%s) + C_S )); n=0
    prompts=("Translate to Korean: The meeting starts at nine tomorrow morning in the main hall."
             "Translate to English: 오늘 오후에 현장 점검이 있으니 안전모를 꼭 착용해 주세요."
             "Translate to Korean: Please keep two meters away from the excavator while it is moving.")
    while [ "$(date +%s)" -lt "$end" ]; do
      t0=$(date +%s.%N)
      "$LL" run "$MODEL" --prompt "${prompts[$((n % 3))]}" >/dev/null 2>&1
      printf '%s C 추론 #%d %.2fs\n' "$(date '+%H:%M:%S')" "$n" "$(echo "$(date +%s.%N) - $t0" | bc)" >>"$EV"
      n=$((n+1))
    done
    ev "C 추론 ${n}회"
  else
    set_stage C "$C_S" "litert-lm/모델 없음 → stress-ng --cpu $NCPU --vm 1 --vm-bytes 1500M 로 대체 (경고)"
    stress-ng --cpu "$NCPU" --vm 1 --vm-bytes 1500M --timeout "${C_S}s" >>"$EV" 2>&1
  fi
fi

# ---- D 부하 급변 ----
if run_stage D; then
  set_stage D "$D_S" "10초 켬 / 10초 끔 반복 (순간 전류)"
  end=$(( $(date +%s) + D_S ))
  while [ "$(date +%s)" -lt "$end" ]; do
    stress-ng --cpu "$NCPU" --timeout 10s >/dev/null 2>&1
    sleep 10
  done
fi

# ---- 정리·요약 ----
echo "done" >"$POWER_STAGE_FILE"
sleep 2; kill $MON 2>/dev/null; wait $MON 2>/dev/null || true
ev "시험 끝. throttled 최종값 $(vcgencmd get_throttled | cut -d= -f2)"

python3 - "$CSV" "$SUM" "$EV" <<'PY'
import csv, sys, datetime
csv_path, out, ev = sys.argv[1:4]
rows = list(csv.DictReader(open(csv_path)))
def f(x):
    try: return float(x)
    except: return None
thr_or = 0; reboots = 0; last_up = None
for r in rows:
    try: thr_or |= int(r["throttled"], 16)
    except: pass
    up = f(r["uptime_s"])
    if last_up is not None and up is not None and up < last_up: reboots += 1
    last_up = up
temps = [f(r["temp_c"]) for r in rows if f(r["temp_c"]) is not None]
ext5 = [f(r["ext5v_v"]) for r in rows if f(r["ext5v_v"]) is not None]
vdd = [f(r["vdd_core_a"]) for r in rows if f(r["vdd_core_a"]) is not None]
bits = {0:"저전압 지금",1:"클럭제한 지금",2:"스로틀 지금",3:"soft온도 지금",16:"저전압 이력",17:"클럭제한 이력",18:"스로틀 이력",19:"soft온도 이력"}
seen = [f"{b}:{n}" for b,n in bits.items() if thr_or>>b & 1]
fail = (thr_or & 0x10001) != 0 or reboots > 0 or (temps and max(temps) >= 85)
per_stage = {}
for r in rows:
    s = r["stage"]; t = f(r["temp_c"]); a = f(r["vdd_core_a"])
    d = per_stage.setdefault(s, {"n":0,"tmax":0,"amax":0,"thr":0})
    d["n"] += 1
    if t is not None: d["tmax"] = max(d["tmax"], t)
    if a is not None: d["amax"] = max(d["amax"], a)
    try: d["thr"] |= int(r["throttled"],16)
    except: pass
lines = [f"# 전원·발열 시험 요약 ({datetime.date.today()})", "",
         f"- 샘플 {len(rows)}개, 재부팅 감지 **{reboots}**회",
         f"- throttled OR = `0x{thr_or:x}` → {', '.join(seen) if seen else '비트 없음'}",
         f"- 온도 최고 **{max(temps) if temps else '-'}°C** (합격 <85, 목표 <80)",
         f"- EXT5V 최저 {min(ext5) if ext5 else '-'} V / VDD_CORE 전류 최대 {max(vdd) if vdd else '-'} A",
         f"- 판정: **{'불합격' if fail else '합격(이 구성에서)'}** — 기준: 비트 0·16 없음, 재부팅 0, 온도 <85°C", "",
         "| 단계 | 샘플 | 온도 max | VDD_CORE A max | throttled OR |", "|---|---|---|---|---|"]
for s,d in per_stage.items():
    lines.append(f"| {s} | {d['n']} | {d['tmax']} | {d['amax']} | 0x{d['thr']:x} |")
lines += ["", "구성(손으로 채움): 전원 ____ / 케이블 ____ / 쿨러 ____ / 주변기기 ____ / 화면 앱 ____", "",
          "이벤트 로그: " + ev]
open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
PY
ev "요약: $SUM"
