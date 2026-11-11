#!/usr/bin/env bash
# offline_capture.sh — 단말 하나에서 외부 접속 시도를 잡아 판정한다 (T-OPS-02, N-01-AC1, S15P31E111-65)
# 절차·결과 읽는 법은 infra/offline-lockdown.md §4. 끄는 쪽은 offline_lockdown.sh 다.
#
# 단말에서 (tcpdump 가 있어야 한다. 없으면 인터넷이 될 때 sudo apt-get install -y --no-install-recommends tcpdump)
#   sudo bash offline_capture.sh arm 30     다음 부팅에 망보다 먼저 시작해 30분 잡고 스스로 해제한다. 정식 측정은 이것으로
#   sudo reboot
#   sudo bash offline_capture.sh disarm     arm 을 취소한다 (두 번 해도 같다)
#   sudo bash offline_capture.sh run 5      지금부터 5분. 부팅 때 나가는 요청은 못 본다. 예행용
#   bash offline_capture.sh filter          tcpdump 필터만 출력한다
#
# 결과 ~/e111-capture/<일시>-<pid>/ : meta.env tcpdump.txt tcpdump.err ss.txt journal.txt state.txt verdict.md verdict.json
# run 의 종료 코드는 offline_judge.py 와 같다: 0 통과 · 1 실패 · 2 판정 불가
#
# 운용 단말에는 기본 경로가 없다(진행자, wifi_profiles.sh 의 참여자). 그러면 외부 시도가 패킷 없이 소켓에서 끝나서(ENETUNREACH) 0건이 거짓이 된다.
# 그래서 기본 경로가 없으면 빈 인터페이스(dummy)로 기본 경로를 잠깐 만든다. 패킷은 거기서 버려져 밖으로 나가지 않고 캡처에는 남는다.
# 기본 경로가 이미 있으면 그대로 둔다. 그 경우 IPv6 외부 시도는 소켓에서 끝날 수 있다(AAAA 질의는 보인다).
set -u
PATH="$PATH:/usr/sbin:/sbin"   # Debian 은 일반 사용자 PATH 에 sbin 이 없다
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SELF="$HERE/$(basename "${BASH_SOURCE[0]}")"
UNIT_NAME=e111-offline-capture.service
UNIT_FILE="${E111_ROOT:-}/etc/systemd/system/$UNIT_NAME"
PROBE=e111probe
CANARY_IP=192.0.2.1   # TEST-NET-1 (RFC 5737). offline_judge.py 와 같은 값
INTERVAL="${E111_CAPTURE_INTERVAL:-2}"
SETTLE="${E111_CAPTURE_SETTLE:-1}"   # 초. tcpdump 가 뜰 때까지, 마지막 카나리가 잡힐 때까지 기다린다. 시험만 줄인다 (-214)
OWNER="${SUDO_USER:-}"
USER_HOME="$(getent passwd "${SUDO_USER:-$(id -un)}" 2>/dev/null | cut -d: -f6)"; USER_HOME="${USER_HOME:-$HOME}"
OUT_PARENT="$USER_HOME/e111-capture"
SECONDS_TOTAL=1800
WHOLE_BOOT=0

log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { log "오류: $*"; exit 1; }
need_root() { [ "$(id -u)" -eq 0 ] || die "sudo 로 실행"; }
# arm 도 먼저 본다. run-boot 가 여기서 죽으면 disarm 까지 못 가서 부팅마다 같은 실패가 되풀이된다
need_tools() {
  command -v tcpdump >/dev/null || die "tcpdump 없음. 인터넷이 될 때 sudo apt-get install -y --no-install-recommends tcpdump (버전을 version-pin.md 에 적는다)"
  command -v ss >/dev/null || die "ss 없음 (iproute2)"
}
# systemd 유닛의 명령 인자 하나. 큰따옴표로 싸고 \ " 는 \ 로, % $ 는 두 번 써서 글자 그대로 넘긴다 (systemd.service "COMMAND LINES")
unit_arg() { printf '"%s"' "$(printf '%s' "$1" | sed -e 's/[\\"]/\\&/g' -e 's/%/%%/g' -e 's/\$/$$/g')"; }

# 목적지가 단말·무선망·링크 안인 패킷은 뺀다. 포트 53 은 목적지와 상관없이 남긴다: 무선망 안 서버에 외부 이름을 묻는 것도 외부 조회다
bpf() {
  printf '%s' 'port 53 or (ip and not (dst net 127.0.0.0/8 or dst net 10.42.0.0/24 or dst net 169.254.0.0/16 or dst net 224.0.0.0/4 or dst host 255.255.255.255 or dst host 0.0.0.0)) or (ip6 and not (dst net fe80::/10 or dst net ff00::/8 or dst host ::1 or dst host ::))'
}

add_probe() {
  ip link add "$PROBE" type dummy 2>/dev/null || return 1
  ip link set "$PROBE" up || return 1
  ip addr add 192.0.2.2/32 dev "$PROBE" || return 1
  ip route add default dev "$PROBE" metric 4000 || return 1
  ip -6 addr add 2001:db8:e111::2/128 dev "$PROBE" 2>/dev/null
  ip -6 route add default dev "$PROBE" metric 4000 2>/dev/null
  return 0
}
PROBE_ADDED=0
remove_probe() { [ "$PROBE_ADDED" -eq 1 ] || return 0; ip link del "$PROBE" 2>/dev/null; PROBE_ADDED=0; }

snapshot() {
  {
    echo "## $1 $(date -Is)"
    ip route; ip -6 route
    echo "-- resolv.conf"; cat /etc/resolv.conf
    sysctl net.ipv4.ip_forward
    nmcli -t -f NAME,TYPE,DEVICE con show --active
    timedatectl
  } >>"$OUT/state.txt" 2>&1
}

do_run() {
  need_root
  need_tools
  OUT="$OUT_PARENT/$(date +%Y%m%d-%H%M%S)-$$"
  mkdir -p "$OUT" || die "폴더를 못 만듦: $OUT"

  local route=default
  if [ -z "$(ip route show default)" ]; then
    if add_probe; then route=probe; PROBE_ADDED=1
    else route=none; ip link del "$PROBE" 2>/dev/null; log "기본 경로도 dummy 도 없음: 판정 불가로 끝난다 (modinfo dummy 확인)"; fi
  fi
  trap remove_probe EXIT
  {
    echo "host=$(hostname)"
    echo "started=$(date -Is)"
    echo "seconds=$SECONDS_TOTAL"
    echo "route=$route"
    echo "canary_ip=$CANARY_IP"
    echo "canary_sent=2"
  } >"$OUT/meta.env"
  snapshot 시작
  # 시간 동기를 끄면 시계를 믿을 수 없어 --since 를 쓰지 않는다. 부팅 캡처는 그 부팅 전체, run 은 시작 뒤 줄만 본다
  local cursor=""
  [ "$WHOLE_BOOT" -eq 1 ] || cursor="$(journalctl -n 1 --show-cursor -o cat --no-pager 2>/dev/null | sed -n 's/^-- cursor: //p' | tail -1)"

  tcpdump -i any -nn -tttt -l "$(bpf)" >"$OUT/tcpdump.txt" 2>"$OUT/tcpdump.err" &
  local dump=$!
  sleep "$SETTLE"
  ping -c 1 -W 1 "$CANARY_IP" >/dev/null 2>&1
  while :; do printf '# %s\n' "$(date -Is)"; ss -tunapH 2>/dev/null; sleep "$INTERVAL"; done >>"$OUT/ss.txt" &
  local sampler=$!
  # 부팅 캡처: 여기까지 끝나야 NetworkManager 가 시작한다 (Before=, Type=notify)
  if [ -n "${NOTIFY_SOCKET:-}" ] && command -v systemd-notify >/dev/null; then systemd-notify --ready; fi
  log "캡처 시작: ${SECONDS_TOTAL}초, route=$route → $OUT"

  local nap=
  trap '[ -n "$nap" ] && kill "$nap" 2>/dev/null' INT TERM
  sleep "$SECONDS_TOTAL" & nap=$!
  wait "$nap"
  trap - INT TERM

  ping -c 1 -W 1 "$CANARY_IP" >/dev/null 2>&1
  sleep "$SETTLE"
  kill "$sampler" 2>/dev/null
  kill -TERM "$dump" 2>/dev/null   # SIGINT 는 안 된다: bash 가 백그라운드 작업의 SIGINT 를 무시로 넘긴다
  wait "$dump" 2>/dev/null
  echo "stopped=$(date -Is)" >>"$OUT/meta.env"
  snapshot 끝
  remove_probe
  if [ -n "$cursor" ]; then journalctl --after-cursor="$cursor" -o short-iso --no-pager >"$OUT/journal.txt" 2>>"$OUT/state.txt"
  else journalctl -b -o short-iso --no-pager >"$OUT/journal.txt" 2>>"$OUT/state.txt"; fi

  python3 "$HERE/offline_judge.py" "$OUT" --json "$OUT/verdict.json" >"$OUT/verdict.md"
  local rc=$?
  cat "$OUT/verdict.md"
  [ -n "$OWNER" ] && chown -R "$OWNER" "$OUT" 2>/dev/null
  log "결과: $OUT (종료 코드 $rc)"
  return "$rc"
}

do_arm() {
  need_root
  need_tools
  local owner_arg=""
  [ -n "$OWNER" ] && owner_arg=" --owner $(unit_arg "$OWNER")"
  mkdir -p "$(dirname "$UNIT_FILE")"
  cat >"$UNIT_FILE" <<EOF
# e111-offline-capture.service: 다음 부팅 한 번만 외부 접속을 잡는다 (T-OPS-02, S15P31E111-65). 끝나면 스스로 지운다
[Unit]
Description=E111 외부 접속 캡처, 부팅 한 번
DefaultDependencies=no
After=local-fs.target
Before=network-pre.target NetworkManager.service shutdown.target
Wants=network-pre.target
Conflicts=shutdown.target

[Service]
Type=notify
NotifyAccess=all
TimeoutStartSec=20
ExecStart=/bin/bash $(unit_arg "$SELF") run-boot --seconds $SECONDS_TOTAL --out $(unit_arg "$OUT_PARENT")$owner_arg

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable "$UNIT_NAME" >/dev/null 2>&1 || die "systemctl enable 실패"
  log "다음 부팅에 ${SECONDS_TOTAL}초 잡는다. 지금 sudo reboot → 시나리오 → 결과는 $OUT_PARENT/. 취소: sudo bash $SELF disarm"
}

do_disarm() {
  need_root
  systemctl disable "$UNIT_NAME" >/dev/null 2>&1
  rm -f "$UNIT_FILE"
  systemctl daemon-reload
  log "부팅 캡처 해제"
}

parse_opts() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --seconds) SECONDS_TOTAL="$2"; shift 2 ;;
      --out) OUT_PARENT="$2"; shift 2 ;;
      --owner) OWNER="$2"; shift 2 ;;
      *[!0-9]*|"") die "모르는 인자: $1" ;;
      *) SECONDS_TOTAL=$(( $1 * 60 )); shift ;;
    esac
  done
}

CMD="${1:-}"; [ $# -gt 0 ] && shift
case "$CMD" in
  filter) bpf; echo ;;
  run) parse_opts "$@"; do_run ;;
  # 자기 유닛을 지우므로 판정을 종료 코드로 돌려주지 않는다. 시스템이 degraded 로 남는다. 판정은 verdict.md 에 있다
  run-boot) parse_opts "$@"; WHOLE_BOOT=1; do_run; do_disarm ;;
  arm) parse_opts "$@"; do_arm ;;
  disarm) do_disarm ;;
  *) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
