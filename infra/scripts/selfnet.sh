#!/usr/bin/env bash
# selfnet.sh — 시험 직전에 자체망(진행자 핫스팟)으로 옮기고 끝나면 SSAFY_202 로 돌아오는 전환 (Jira S15P31E111-63, -215)
#
# 망 전환·복귀 보증 타이머·PSK 처리는 hotspot_offline.sh(-155)가 한다. 이 파일은 그 위에 두 가지만 더한다.
#   1. 역할을 device.json 에서 읽어 host(진행자)·join(참여자)을 고른다. 시각을 안 주면 바로 시작한다(-215)
#   2. 시나리오(payload)로 백엔드 브로커를 10.42.0.1 로 바꾸고 백엔드를 다시 띄운다. 끝날 때 원래 값으로 되돌린다
#
#   bash selfnet.sh plan  [--at HH:MM] [--for 분]   미리보기. 아무것도 바꾸지 않는다 (sudo 없음)
#   sudo /usr/local/lib/e111-selfnet/selfnet.sh on [--at HH:MM] [--for 분] [--no-reboot]
#                                     자체망으로. 바로 시작해 단계를 상태 확인으로 넘긴다. PSK 는 hotspot_offline.sh 가 두 번 묻는다
#                                     진행자: 핫스팟 → AP·10.42.0.1:1883 확인 → 백엔드 브로커 전환
#                                     참여자: E111-TEST 보일 때까지 스캔 → 붙음 → ping·1883 확인 → 백엔드 브로커 전환
#                                     --for 는 망이 선 뒤 시험 길이(기본 30분). 시작+F+10분에 복귀 보증 타이머
#                                     --at 을 주면 그 시각까지 기다렸다 시작한다(세 대를 한 시각에)
#   sudo /usr/local/lib/e111-selfnet/selfnet.sh off
#                                     지금 끝냄: 로그 폴더에 stop 표시 → 참여자: SSAFY_202 확인 → 백엔드 되돌림
#                                     진행자: 참여자 0대(최대 2분) → 핫스팟 끔 → SSAFY_202 → 백엔드 되돌림. 참여자 먼저, 진행자 나중
#   bash selfnet.sh status            역할·wlan0·최근 실행·복귀 타이머·백엔드 브로커·설치본 (sudo 없음)
#   bash selfnet.sh restore           백엔드 브로커만 되돌린다(시나리오가 SIGKILL 로 죽어 백업이 남았을 때. sudo 없음)
#   sudo 비밀번호 없이 on·off: install_selfnet_sudo.sh install 이 root 소유 /usr/local/lib/e111-selfnet 에 복사본을 둔다.
#   설치본이 없으면 sudo bash ~/e111/infra/scripts/selfnet.sh on … (비밀번호). 배포 뒤에는 설치를 다시 한다(plan·status 가 알린다)
#
# 시나리오가 SIGKILL 로 죽어도(10초 안에 안 끝남, 복귀 보증의 그룹 종료) 되돌리게, 시나리오가 시작할 때 사용자 유닛
# e111-selfnet-restore.service(restore --auto)를 두고 두 번 부르게 한다: 타이머(복귀 보증 2분 뒤), 다음 부팅(백엔드보다 먼저).
# 시나리오가 아직 돌면 아무것도 안 한다. backend.env 가 전환 뒤에 또 바뀌었으면(sha256 다름) 덮지 않고 알린다.
#
# 브로커는 ~/.config/e111/backend.env 의 E111_BACKEND_ARGS --host 로 바꾼다. /etc/e111/common.json 은 건드리지 않는다:
#   명령 인자가 공통 설정보다 먼저라(backend/control/node.py --host, settings.py apply_config) 02 처럼 backend.env 에
#   --host 가 이미 있으면 common.json 을 바꿔도 소용없고, 시나리오는 사용자 권한으로 돌아 /etc 를 못 쓴다.
# hotspot_offline.sh·hotspot_test.sh(-155 판)는 이 파일과 같은 폴더에 둔다.
set -u
PATH="$PATH:/usr/sbin:/sbin"   # Debian 은 일반 사용자 PATH 에 sbin 이 없다 (hotspot_test.sh 와 같은 이유)
SELF="$(readlink -f "${BASH_SOURCE[0]}")"; HERE="$(dirname "$SELF")"
HO="${E111_HOTSPOT_OFFLINE:-$HERE/hotspot_offline.sh}"
IFACE=wlan0
U="${SUDO_USER:-$(id -un)}"
UH="${E111_SELFNET_HOME:-$(getent passwd "$U" | cut -d: -f6)}"; UH="${UH:-$HOME}"
CONF="$UH/.config/e111"
BENV="$CONF/backend.env"
ORIG="$CONF/backend.env.selfnet-orig"     # 시나리오가 바꾸기 전 backend.env
ABSENT="$CONF/backend.env.selfnet-absent"  # 바꾸기 전에 backend.env 가 없었다
UNIT=e111-backend.service
COMMON="${E111_COMMON:-/etc/e111/common.json}"   # 시험만 바꾼다
SUM="$CONF/backend.env.selfnet-sum"        # 전환 직후 backend.env 의 sha256. 복원 때 다르면 누가 고친 것
PIDF="$CONF/selfnet.payload"               # 시나리오 pid 와 boot_id. 복원 유닛이 「아직 도나」를 본다
RUNIT=e111-selfnet-restore.service         # 복원 유닛 (사용자). 타이머와 부팅이 같은 유닛을 부른다
UNITDIR="${E111_SELFNET_UNIT_DIR:-$UH/.config/systemd/user}"
LOGROOT="${HOTSPOT_LOG_ROOT:-/var/log/e111-hotspot}"   # hotspot_offline.sh 의 로그 자리(root 소유). 시험만 바꾼다
LIB="${E111_SELFNET_LIB:-/usr/local/lib/e111-selfnet}"   # install_selfnet_sudo.sh 의 root 소유 설치본. 시험만 바꾼다
SRC="$HERE"; [ "$HERE" != "$LIB" ] || SRC="$UH/e111/infra/scripts"   # 저장소 판. 설치본에서 돌 때는 배포 자리(~/e111)

log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { log "오류: $*" >&2; exit 1; }
need_root() { [ -n "${E111_SELFNET_TEST:-}" ] || [ "$(id -u)" -eq 0 ] || die "sudo 로 실행 (sudo bash $0 $*)"; }
# 사용자 매니저(systemctl --user)는 그 사용자로 불러야 한다. sudo 로 돌 때는 runuser 로 내려간다
as_user() {
  if [ "$(id -u)" -eq 0 ] && [ "$U" != root ]; then
    runuser -u "$U" -- env XDG_RUNTIME_DIR="/run/user/$(id -u "$U")" "$@"
  else "$@"; fi
}

read_role() {   # device.json 의 role. 없거나 틀리면 빈 글자
  # python3 -I(이 파일의 python 모두): on 은 root 로 돌고 sudo 는 현재 폴더를 그대로 둔다. -I 가 없으면
  # python3 - 가 현재 폴더를 sys.path 맨 앞에 넣어, 거기 둔 json.py 를 root 로 import 한다 (-215, 노트북에서 재현)
  python3 -I - "$CONF/device.json" <<'PY' 2>/dev/null
import json, sys
role = json.load(open(sys.argv[1], encoding="utf-8")).get("role")
print(role if role in ("moderator", "participant") else "")
PY
}

mode_of() { case "$1" in moderator) echo host ;; participant) echo join ;; *) echo "" ;; esac; }

effective_host() {   # 백엔드가 지금 쓸 브로커 주소와 출처 (node.py: --host > common.json mqtt.host > localhost)
  python3 -I - "$BENV" "$COMMON" <<'PY'
import json, re, shlex, sys
try:
    for line in open(sys.argv[1], encoding="utf-8"):
        m = re.match(r"\s*E111_BACKEND_ARGS=(.*)$", line)
        if m:
            words = shlex.split(m.group(1))
            words = shlex.split(words[0]) if len(words) == 1 else words
            for i, w in enumerate(words):
                if w == "--host" and i + 1 < len(words):
                    print(f"{words[i + 1]} (backend.env --host)"); sys.exit()
                if w.startswith("--host="):
                    print(f"{w[7:]} (backend.env --host)"); sys.exit()
except (OSError, ValueError):   # ValueError: 따옴표가 안 맞는 줄. 백엔드(systemd)도 못 읽으니 공통 설정으로 넘어간다
    pass
try:
    host = json.load(open(sys.argv[2], encoding="utf-8"))["mqtt"]["host"]
    if isinstance(host, str) and host:
        print(f"{host} (/etc/e111/common.json)"); sys.exit()
except (OSError, ValueError, KeyError, TypeError):
    pass
print("localhost (기본값)")
PY
}

set_host() {   # backend.env 의 E111_BACKEND_ARGS 에서 --host 를 빼고 --host <주소> 를 붙인다. 다른 줄·인자는 그대로
  python3 -I - "$BENV" "$1" <<'PY'
import os, re, sys
path, host = sys.argv[1], sys.argv[2]
try:
    lines = open(path, encoding="utf-8").read().splitlines()
    mode = os.stat(path).st_mode & 0o777
except FileNotFoundError:
    lines, mode = [], 0o600
drop = re.compile(r"(^|\s)--host(=|\s+)\S+")
out, done = [], False
for line in lines:
    m = re.match(r"^(\s*E111_BACKEND_ARGS=)([\"']?)(.*)\2\s*$", line)
    if m and not done:
        quote = m.group(2) or '"'
        words = drop.sub(" ", m.group(3)).split() + ["--host", host]
        line, done = f"{m.group(1)}{quote}{' '.join(words)}{quote}", True
    out.append(line)
if not done:
    out.append(f'E111_BACKEND_ARGS="--host {host}"')
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
    f.flush()
    os.fsync(f.fileno())
os.chmod(tmp, mode)
os.replace(tmp, path)
PY
}

backup_left() { [ -e "$ORIG" ] || [ -e "$ABSENT" ]; }

env_sum() { [ -e "$BENV" ] && sha256sum "$BENV" | cut -d' ' -f1; }

restore_env() {   # 0 되돌림 · 1 백업 없음 · 2 전환 뒤에 누가 고쳐서 덮지 않음
  backup_left || return 1
  if [ -s "$SUM" ] && [ -e "$BENV" ] && [ "$(env_sum)" != "$(cat "$SUM")" ]; then
    log "backend.env 가 전환 뒤에 또 바뀌었다 → 덮지 않는다. 지금 브로커 $(effective_host)"
    if [ -e "$ORIG" ]; then log "  전환 전 파일: $ORIG → 그것으로 되돌리려면: mv $ORIG $BENV && rm -f $SUM"
    else log "  전환 전에는 backend.env 가 없었다 → 지우려면: rm -f $BENV $ABSENT $SUM"; fi
    return 2
  fi
  if [ -e "$ORIG" ]; then mv -f "$ORIG" "$BENV"; log "backend.env 되돌림 → 브로커 $(effective_host)"
  else rm -f "$BENV" "$ABSENT"; log "backend.env 지움(원래 없었다) → 브로커 $(effective_host)"; fi
  rm -f "$SUM"
  disarm
}

boot_id() { cat /proc/sys/kernel/random/boot_id 2>/dev/null; }

payload_alive() {   # 시나리오가 이 부팅에서 아직 도나. 다른 부팅의 pid 는 다른 프로세스일 수 있어 boot_id 도 본다
  local pid bid
  [ -r "$PIDF" ] || return 1
  read -r pid bid _ <"$PIDF"   # 셋째 칸은 전환 전 백엔드 상태 (payload_setup)
  [ -n "$pid" ] && [ "$bid" = "$(boot_id)" ] && alive "$pid"
}

arm_restore() {   # arm_restore <초>: 복원 유닛을 쓰고 enable(다음 부팅) + <초> 뒤 타이머(이 부팅). 실패해도 시험은 그대로 간다
  local v
  mkdir -p "$UNITDIR"
  {
    echo "# selfnet.sh(S15P31E111-63)가 시나리오를 시작할 때 쓴다. 백업이 없으면 아무것도 안 한다"
    printf '[Unit]\nDescription=E111 selfnet: 남은 backend.env 백업 되돌리기\nBefore=%s\n\n[Service]\nType=oneshot\n' "$UNIT"
    for v in E111_SELFNET_HOME E111_COMMON E111_SELFNET_UNIT_DIR; do [ -z "${!v:-}" ] || echo "Environment=$v=${!v}"; done   # 시험 때만
    printf 'ExecStart=/bin/bash %s restore --auto\n\n[Install]\nWantedBy=default.target\n' "$SELF"
  } >"$UNITDIR/$RUNIT"
  if as_user systemctl --user daemon-reload && as_user systemctl --user enable "$RUNIT" >/dev/null 2>&1; then
    log "부팅 복원: $RUNIT enable (다음 부팅 때 백업이 남아 있으면 백엔드보다 먼저 되돌린다)"
  else log "부팅 복원 유닛 enable 실패 → 다음 부팅 뒤 백업이 남으면 손으로 bash $SELF restore"; fi
  as_user systemctl --user stop "${RUNIT%.service}.timer" >/dev/null 2>&1   # 지난 실행의 타이머가 남아 있으면 이름이 겹친다
  if as_user systemd-run --user --unit="$RUNIT" --on-active="${1}s" --timer-property=AccuracySec=1s >/dev/null 2>&1; then
    log "복원 타이머: $(date -d "@$(( $(date +%s) + $1 ))" +%H:%M:%S) (${RUNIT%.service}.timer)"
  else log "복원 타이머 못 걸었다 → 시나리오가 강제 종료되면 손으로 bash $SELF restore"; fi
}

disarm() {   # 복원 타이머를 내리고 부팅 복원을 끈다. 유닛 파일은 남긴다(다음 시나리오가 다시 쓴다)
  as_user systemctl --user stop "${RUNIT%.service}.timer" >/dev/null 2>&1
  as_user systemctl --user disable "$RUNIT" >/dev/null 2>&1
  return 0
}

restart_backend() {   # restart_backend <restart|stop>
  if as_user systemctl --user "$1" "$UNIT" >/dev/null 2>&1; then log "$UNIT $1"
  else log "$UNIT $1 실패 (유닛이 없나? journalctl --user -u e111-backend -n 30)"; fi
}

latest_run() {   # hotspot_offline.sh 의 가장 최근 실행 폴더 (/var/log/e111-hotspot/<일시>-host|join, root 소유라 off 가 믿고 쓴다)
  local d last=""
  for d in "$LOGROOT"/*-host "$LOGROOT"/*-join; do [ -d "$d" ] && last="$(printf '%s\n%s\n' "$last" "$d" | sort | tail -n 1)"; done
  printf '%s' "$last"
}

lib_state() {   # root 소유 설치본이 저장소 판(SRC)과 같은가: same · differ · none
  local f
  [ -f "$LIB/selfnet.sh" ] || { echo none; return; }
  for f in selfnet.sh hotspot_offline.sh hotspot_test.sh; do cmp -s "$SRC/$f" "$LIB/$f" || { echo differ; return; }; done
  echo same
}

on_cmd() {   # 사람이 칠 on 명령. 설치본이 이 판과 같으면 비밀번호가 필요 없는 그 경로
  local args="on${AT:+ --at $AT} --for $FOR${NOREBOOT:+ --no-reboot}"
  case "$(lib_state)" in
    same) echo "sudo $LIB/selfnet.sh $args   (비밀번호 없음)" ;;
    differ) echo "sudo bash $SRC/selfnet.sh $args   (설치본이 이 판과 다르다 → 먼저 sudo bash $SRC/install_selfnet_sudo.sh install)" ;;
    *) echo "sudo bash $SRC/selfnet.sh $args   (비밀번호. 없이 하려면 sudo bash $SRC/install_selfnet_sudo.sh install)" ;;
  esac
}

alive() { local s; s="$(sed 's/.*) //' "/proc/$1/stat" 2>/dev/null | cut -c1)"; [ -n "$s" ] && [ "$s" != Z ]; }   # root 프로세스도 sudo 없이 본다 (hotspot_offline.sh 와 같은 방식)

running_pid() {   # 최근 실행의 본 실행 pid 가 살아 있으면 출력
  local run pid; run="$(latest_run)"; [ -n "$run" ] || return 1
  pid="$(cat "$run/main.pid" 2>/dev/null)"; [ -n "$pid" ] && alive "$pid" && printf '%s' "$pid"
}

same_ssid() {   # F-14-R13: 진행자가 켜려는 SSID 가 이미 보이면 경고만 한다(다른 팀·다른 단말의 같은 이름)
  local ssid="${HOTSPOT_SSID:-E111-TEST}"
  if nmcli -t -f SSID device wifi list ifname "$IFACE" 2>/dev/null | grep -qxF "$ssid"; then
    log "  주의: $ssid 가 이미 보인다. 다른 핫스팟이 같은 이름이면 참여자가 그쪽에 붙으려 한다 → 그쪽을 끄거나 HOTSPOT_SSID 를 바꾼다"
  fi
}

parse_opts() {
  AT=""; FOR=30; NOREBOOT=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --at) AT="${2:-}"; shift ;;
      --for) FOR="${2:-}"; shift ;;
      --no-reboot) NOREBOOT=1 ;;
      *) die "모르는 인자: $1 (도움말: bash $0)" ;;
    esac; shift
  done
  case "$FOR" in ''|*[!0-9]*) die "--for 는 분(정수)" ;; esac
  [ "$FOR" -ge 5 ] || die "--for 는 5분 이상"
}

do_plan() {
  parse_opts "$@"
  local role mode; role="$(read_role)"; mode="$(mode_of "$role")"
  log "단말 $(hostname) · 역할 ${role:-없음} → hotspot_offline.sh ${mode:-?}"
  [ -n "$mode" ] || log "  device.json role 이 없다 → 노트북에서 e111 role N moderator|participant"
  [ -f "$HO" ] && log "  $HO 있음" || log "  $HO 없음 → RUNBOOK-1110 의 「-155 파일 복사」"
  [ "$mode" != host ] || grep -q 'psk-flags 2' "$(dirname "$HO")/hotspot_test.sh" 2>/dev/null \
    || log "  주의: $(dirname "$HO")/hotspot_test.sh 가 -155 판이 아니다(PSK 저장 안 함 판). 같이 복사"
  [ "$mode" != host ] || same_ssid
  log "  wlan0 지금: $(nmcli -g GENERAL.CONNECTION device show "$IFACE" 2>/dev/null || echo ?)"
  log "  백엔드 브로커 지금: $(effective_host) → 시험 동안 10.42.0.1 (backend.env --host)"
  backup_left && log "  주의: 지난 실행의 백업이 남아 있다 → 먼저 bash $0 restore"
  [ "$(lib_state)" != differ ] || log "  주의: $LIB 설치본이 이 판과 다르다(배포 뒤 설치 안 함) → sudo bash $SRC/install_selfnet_sudo.sh install"
  if [ -n "$AT" ]; then log "흐름 ($AT 에 시작, F=${FOR}분은 망이 선 뒤부터)"; else log "흐름 (바로 시작, F=${FOR}분은 망이 선 뒤부터)"; fi
  log "  진행자  핫스팟 켬 → AP·10.42.0.1:1883 확인 → 백엔드 브로커 10.42.0.1 로 다시 띄움"
  log "  참여자  E111-TEST 보일 때까지 스캔(최대 5분) → 붙음 → 10.42.0.1 ping·1883 확인 → 백엔드 브로커 10.42.0.1"
  log "  끝      F분 뒤 또는 off: 참여자 SSAFY_202 확인 → 백엔드 되돌림 · 진행자 참여자 0대(최대 2분) → 핫스팟 끔 → SSAFY_202 → 백엔드 되돌림"
  log "  시작+F+10분(+$(( FOR + 10 ))분) 아직 안 돌아왔으면 복귀 보증 타이머"
  log "실행: $(on_cmd)"
}

do_on() {
  need_root on
  parse_opts "$@"
  local role mode; role="$(read_role)"; mode="$(mode_of "$role")"
  [ -n "$mode" ] || die "$CONF/device.json 의 role 이 moderator·participant 가 아니다 → 노트북에서 e111 role N <역할>"
  [ -f "$HO" ] || die "$HO 가 없다 → -155 의 hotspot_offline.sh·hotspot_test.sh 를 이 폴더에 복사 (RUNBOOK-1110)"
  ! backup_left || die "지난 실행의 백엔드 백업이 남아 있다($ORIG). 먼저 bash $0 restore 로 되돌린 뒤 다시"
  local pid; if pid="$(running_pid)"; then die "도는 실행이 있다 (본 실행 pid $pid, $(latest_run)). 끝내려면 sudo $SELF off, 끝난 뒤 다시"; fi
  [ "$mode" != host ] || same_ssid
  log "역할 $role → hotspot_offline.sh $mode ${AT:+--at $AT }--for $FOR${AT:+. 다른 단말에도 같은 --at $AT}"
  log "끝내기: 노트북을 E111-TEST 에 붙여 ssh 로 들어와 sudo $SELF off (참여자 먼저, 진행자 나중)"
  exec bash "$HO" "$mode" ${AT:+--at "$AT"} --for "$FOR" ${NOREBOOT:+--no-reboot} -- bash "$SELF" payload --for "$FOR"
}

payload_end() {   # 되돌리기(본 셸의 trap). 백업이 없으면(바꾸기 전에 신호가 왔으면) backend.env 는 그대로다
  trap '' TERM INT   # 되돌리는 동안 또 오는 신호는 버린다: 아래 $(...) 를 파싱하는 도중 trap 이 다시 돌면 bash 5.2 가 깨진다
  # 바꾸기(자식)가 끝나거나 죽을 때까지 기다린다: 도는 중에 되돌리면 자식이 그 뒤에 다시 바꾼다. SETUP=$! 직전 신호는 $! 로 찾는다
  local s="${SETUP:-${!:-}}" pid bid was=""
  [ -z "$s" ] || wait "$s" 2>/dev/null
  [ -r "$PIDF" ] && read -r pid bid was <"$PIDF"
  log "끝내라는 신호 → 되돌림"
  restore_env
  # 되돌릴 것이 없었어도 다시 띄운다: 끝 상태를 「전환 전처럼 돈다」 한 가지로 둔다 (!114 리뷰 막지 않는 것 2)
  # was 가 비었으면 재기 전에 신호가 왔다 → 띄운 채로 둔다
  if [ "${was:-active}" = active ]; then restart_backend restart; else restart_backend stop; fi
  rm -f "$PIDF"
  exit 0
}

payload_setup() {   # payload_setup <주소> <분>: do_payload 의 자식 셸에서 돈다. trap 이 없어 그룹 신호를 받으면 그냥 죽는다(되돌리기는 본 셸 몫)
  local host="$1" f="$2" bid was
  bid="$(boot_id)"
  # pid 를 먼저 적는다: 지난 실행의 복원 타이머가 백업·전환 사이에 울려도 「아직 돈다」로 보고 손대지 않게. $$ 는 본 셸 pid
  printf '%s %s\n' "$$" "$bid" >"$PIDF"
  was="$(as_user systemctl --user is-active "$UNIT" 2>/dev/null)"
  printf '%s %s %s\n' "$$" "$bid" "${was:--}" >"$PIDF"   # 셋째 칸: 끝날 때 다시 띄울지 멈출지 (payload_end)
  if backup_left; then log "백업이 이미 있다 → 그대로 두고 쓴다 (지난 실행이 못 되돌린 것)"
  elif [ -e "$BENV" ]; then cp -p "$BENV" "$ORIG"
  else : >"$ABSENT"; fi
  set_host "$host" || die "backend.env 를 못 바꿨다"
  env_sum >"$SUM"
  log "백엔드 브로커 → $(effective_host) (전: $UNIT ${was:-?})"
  restart_backend restart
  arm_restore "$(restore_after "$f")"
}

restore_after() {   # 복원 타이머까지 초: 복귀 보증(hotspot_offline.sh 가 넘긴 E111_HOTSPOT_GUARD_AT) 2분 뒤.
  # 그 값이 없으면(손으로 부른 시나리오) 지금부터 F+12분. HOTSPOT_MINUTE 는 시험용 1분 길이
  local m="${HOTSPOT_MINUTE:-60}" g="${E111_HOTSPOT_GUARD_AT:-}" s
  case "$g" in ''|*[!0-9]*) echo $(( ($1 + 12) * m )); return ;; esac
  s=$(( g + 2 * m - $(date +%s) )); [ "$s" -ge 1 ] || s=1
  echo "$s"
}

do_payload() {   # hotspot_offline.sh 가 망을 확인한 뒤 사용자 권한으로 부른다. 끝(참여자는 SSAFY_202 확인 뒤)에 SIGTERM 을 받으면 10초 안에 되돌리고 끝낸다
  local host="${E111_BROKER:-10.42.0.1}" f=30 rc
  [ "${1:-}" != --for ] || f="${2:-30}"
  case "$f" in ''|*[!0-9]*) f=30 ;; esac
  mkdir -p "$CONF"
  # 신호 처리를 먼저 걸고, 바꾸는 일은 자식 셸에 맡긴다. 본 셸은 끝날 때까지 wait 만 한다($(...) 를 펼치지 않는다):
  # bash 5.2 는 $(...) 를 파싱하는 도중에 trap 이 돌면 파서가 깨져 trap 이 「unexpected EOF while looking for matching `)'」
  # 로 실패한다 → rc 1 로 끝나거나 신호를 잃고 계속 돈다. 어느 쪽이든 backend.env 가 10.42.0.1 로 남는다 (5.3 은 안 깨진다)
  trap payload_end TERM INT
  payload_setup "$host" "$f" & SETUP=$!
  wait "$SETUP"; rc=$?
  # 바꾸기 실패(die, rc 1~128)면 지금과 같이 백업을 남기고 끝낸다 → status 경고, restore.
  # >128 은 자식이 신호로 죽은 것(hotspot_offline 은 그룹째 SIGTERM): 본 셸에도 온 신호라 trap 이 되돌린다
  [ "$rc" -eq 0 ] || [ "$rc" -gt 128 ] || exit "$rc"
  while :; do sleep 5 & wait $!; done
}

do_off() {   # 본 실행에 신호를 보내지 않고 root 소유 로그 폴더에 stop 을 만든다. 본 실행이 1초마다 본다
  # 신호를 안 쓰는 까닭: bash 5.2 는 $(...) 를 펼치는 도중 온 신호의 trap 을 잃는다(!129, hotspot_offline.sh 머리말)
  need_root off
  local pid run; run="$(latest_run)"
  if pid="$(running_pid)"; then
    : >"$run/stop" || die "$run/stop 을 못 만들었다"
    log "본 실행(pid $pid)에 끝내라고 표시함 ($run/stop). 1초 안에 본다"
    log "  참여자: SSAFY_202 확인 → 백엔드 되돌림 · 진행자: 참여자 0대(최대 2분) → 핫스팟 끔 → SSAFY_202 → 백엔드 되돌림. 이 SSH 는 곧 끊긴다"
    log "결과: $run/summary.md (SSAFY_202 에서 다시 들어와 bash $0 status)"
    return 0
  fi
  log "도는 실행이 없다${run:+ (최근: $run)}"
  # 백업 되돌리기는 사용자 권한으로: root 가 사용자 폴더(~/.config/e111)의 파일을 옮기거나 지우지 않게
  if backup_left; then as_user bash "$SELF" restore; fi
  log "wlan0: $(nmcli -g GENERAL.CONNECTION device show "$IFACE" 2>/dev/null || echo ?)  (SSAFY_202 가 아니면 sudo nmcli con up SSAFY_202)"
}

do_restore() {   # restore [--auto]. --auto 는 복원 유닛(타이머·부팅)이 부른다
  local auto="" rc
  [ "${1:-}" != --auto ] || auto=1
  if [ -n "$auto" ] && payload_alive; then log "시나리오가 아직 돈다 → 그쪽이 끝날 때 되돌린다. 할 일 없음"; return 0; fi
  restore_env; rc=$?
  case $rc in
    0) rm -f "$PIDF"
       if [ -n "$auto" ]; then
         # 부팅 때는 백엔드가 이 유닛 뒤에 뜬다. --no-block: 백엔드 시작 작업을 기다리다 서로 멈추지 않게
         as_user systemctl --user --no-block try-restart "$UNIT" >/dev/null 2>&1; log "$UNIT try-restart (돌고 있을 때만)"
       else restart_backend restart; fi ;;
    1) log "되돌릴 백업 없음. 브로커 $(effective_host)"; [ -z "$auto" ] || disarm ;;
    *) return 1 ;;
  esac
}

do_status() {
  local role run pid
  role="$(read_role)"
  log "단말 $(hostname) · 역할 ${role:-없음}"
  log "wlan0: $(nmcli -g GENERAL.CONNECTION device show "$IFACE" 2>/dev/null || echo ?) $(ip -4 -o addr show "$IFACE" 2>/dev/null | awk '{print $4}')"
  run="$(latest_run)"
  if [ -n "$run" ]; then
    if pid="$(running_pid)"; then log "최근 실행: $run (본 실행 pid $pid 도는 중)"; else log "최근 실행: $run (끝남)"; fi
    tail -n 3 "$run/run.log" 2>/dev/null | sed 's/^/    /'
  else log "최근 실행: 없음"; fi
  log "복귀 보증 타이머: $(systemctl list-timers 'e111-hotspot-guard-*' --no-legend 2>/dev/null | awk '{print $NF}' | tr '\n' ' ')"
  log "백엔드 브로커: $(effective_host) · $UNIT $(as_user systemctl --user is-active "$UNIT" 2>/dev/null)"
  if backup_left; then log "백업 남음 → 실행이 끝났는데 남아 있으면 bash $0 restore"; fi
  log "복원 유닛: 타이머 $(as_user systemctl --user is-active "${RUNIT%.service}.timer" 2>/dev/null || true) · 부팅 $(as_user systemctl --user is-enabled "$RUNIT" 2>/dev/null || true)"
  case "$(lib_state)" in
    same) log "설치본: $LIB 이 판과 같음 → sudo $LIB/selfnet.sh on|off (비밀번호 없음)" ;;
    differ) log "설치본: $LIB 이 판과 다르다 → sudo bash $SRC/install_selfnet_sudo.sh install" ;;
    *) log "설치본: 없음 (sudo 비밀번호로 on·off. 없이 하려면 install_selfnet_sudo.sh install)" ;;
  esac
  if [ "$role" = moderator ] && [ -r /var/lib/NetworkManager/dnsmasq-wlan0.leases ]; then
    log "핫스팟에 붙은 기기 (시각 MAC IP 이름):"; sed 's/^/    /' /var/lib/NetworkManager/dnsmasq-wlan0.leases
  fi
}

case "${1:-}" in
plan) shift; do_plan "$@" ;;
on) shift; do_on "$@" ;;
off) do_off ;;
status) do_status ;;
restore) shift; do_restore "$@" ;;
payload) shift; do_payload "$@" ;;
*) sed -n '2,31p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac; exit $?   # 같은 줄에서 끝낸다: 도는 동안 배포로 이 파일이 바뀌어도 bash 가 뒷부분을 다시 읽지 않게
