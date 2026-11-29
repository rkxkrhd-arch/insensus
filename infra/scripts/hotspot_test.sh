#!/usr/bin/env bash
# hotspot_test.sh — 핫스팟 동시 접속 실측 (Jira S15P31E111-17, WP-08, R-07, F-14-R8, T-NET-11)
#
# 질문: Pi 5 내장 Wi-Fi 로 연 NetworkManager 핫스팟에 단말(STA) 9대가 30분 동안 붙어서 MQTT 트래픽을 유지하는가?
#
# 진행자 Pi(핫스팟을 여는 기기)에서. 필요 패키지: iw, mosquitto, mosquitto-clients (setup_base.sh 에 포함. 없으면 sudo apt install iw)
#   sudo bash hotspot_test.sh run 30     # 권장. PSK 를 프롬프트로 받고 start→monitor 30분→stop 을 SSH 와 떼어서(setsid) 실행.
#                                        # SSH 가 끊겨도 계속 돌고, 끝나면 핫스팟을 내려 SSAFY_202 로 돌아온다. 로그 ~/e111-hotspot/<일시>/run.log
#   sudo bash hotspot_test.sh start      # 핫스팟 + mosquitto 켬 (SSID 기본 E111-TEST, 2.4GHz ch6). PSK 는 프롬프트(명령줄·history·NM 프로필에 안 남음)
#   bash hotspot_test.sh monitor 30      # 30분 동안 10초마다 접속 수·신호·브로커 클라이언트 수 → CSV + 요약
#   sudo bash hotspot_test.sh stop       # 핫스팟 내림 (SSAFY_202 로 돌아감). start 가 켠 mosquitto 도 내림
#   주의: Pi 는 wlan0 하나로 SSAFY_202 에 붙어 있고 start 가 그 wlan0 을 AP 로 바꾸므로, SSAFY_202 경유 SSH 는 start 순간 끊긴다.
#         start/monitor/stop 을 따로 칠 때는 노트북을 E111-TEST 에 붙여 ssh <user>@10.42.0.1 로 다시 들어온다. run 은 이 문제가 없다.
# 참여 기기(다른 Pi·노트북·휴대폰)에서: SSID 에 붙은 뒤
#   bash hotspot_test.sh client <이름>   # 연결 1개로 2초마다 QoS 1 발행 + 구독 유지 (mosquitto-clients 필요). 휴대폰은 접속만으로 STA 1대로 센다
#
# 결과: ~/e111-hotspot/<일시>/stations.csv, summary.md  → infra/hotspot-test-results.md 로 옮기고 risk-register R-07 갱신
set -u
PATH="$PATH:/usr/sbin:/sbin"   # Debian 은 일반 사용자 PATH 에 sbin 이 없다. iw 는 /usr/sbin/iw (!53 리뷰: sudo 없는 monitor 에서 iw 를 못 찾던 원인)
SSID="${HOTSPOT_SSID:-E111-TEST}"; CON="${HOTSPOT_CON:-e111-hotspot}"; BAND="${HOTSPOT_BAND:-bg}"; CHAN="${HOTSPOT_CHANNEL:-6}"
BROKER="${BROKER:-10.42.0.1}"; IFACE="${HOTSPOT_IFACE:-wlan0}"; INTERVAL="${HOTSPOT_INTERVAL:-10}"
USER_HOME="$(getent passwd "${SUDO_USER:-${USER:-$(id -un)}}" | cut -d: -f6)"; USER_HOME="${USER_HOME:-$HOME}"
OUT="${HOTSPOT_OUT:-$USER_HOME/e111-hotspot/$(date +%Y%m%d-%H%M%S)}"
MARK=/run/e111-hotspot.mosquitto-started   # start 가 mosquitto 를 켰을 때만 생김 → stop 이 내림
log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { log "오류: $*"; exit 1; }
need_root() { [ "$(id -u)" -eq 0 ] || die "sudo 로 실행"; }
need_iw() { command -v iw >/dev/null || die "iw 가 없음 → ls -l /usr/sbin/iw 로 확인, 정말 없으면 sudo apt install iw (setup_base.sh 에 포함). 없으면 STA 수가 계속 0 으로 찍힌다"; }
read_psk() {
  if [ -z "${HOTSPOT_PSK:-}" ]; then
    read -rsp "핫스팟 PSK (8자 이상, 입력 안 보임): " HOTSPOT_PSK </dev/tty; echo
  fi
  [ "${#HOTSPOT_PSK}" -ge 8 ] || die "PSK 는 8자 이상"
}

do_start() {
  need_root; need_iw; read_psk
  # PSK 를 nmcli 인자(ps 에 보임)와 NM 프로필 파일(system-connections)에 남기지 않는다 (CLAUDE.md §5, -155).
  # 프로필은 psk-flags 2(저장 안 함)로 만들고, 켤 때 passwd-file 로 파이프를 넘긴다(printf 는 셸 내장이라 인자가 안 보임).
  # 예전 프로필에는 PSK 가 저장돼 있을 수 있어 지우고 새로 만든다
  if nmcli -t -f NAME con show | grep -qx "$CON"; then nmcli con delete "$CON" >/dev/null || die "nmcli con delete 실패"; fi
  nmcli con add type wifi ifname "$IFACE" con-name "$CON" autoconnect no ssid "$SSID" \
    802-11-wireless.mode ap 802-11-wireless.band "$BAND" 802-11-wireless.channel "$CHAN" \
    ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled \
    wifi-sec.key-mgmt wpa-psk wifi-sec.psk-flags 2 >/dev/null || die "nmcli con add 실패"
  log "프로필 생성: $CON ($SSID, $BAND ch$CHAN, PSK 는 저장 안 함)"
  # 브로커: 서비스가 꺼져 있는데 1883 을 누가 잡고 있으면(손으로 띄운 mosquitto 등) 서비스가 못 뜬다 → 먼저 알린다
  if ! systemctl is-active --quiet mosquitto; then
    if ss -ltnH 'sport = :1883' | grep -q .; then
      die "mosquitto 서비스는 꺼져 있는데 1883 을 다른 프로세스가 듣고 있음: $(ss -ltnpH 'sport = :1883' | sed 's/.*users://' | head -1). 그 프로세스를 내리고 다시"
    fi
    systemctl start mosquitto || die "mosquitto 시작 실패"
    touch "$MARK"
  fi
  log "mosquitto: $(systemctl is-active mosquitto) (0.0.0.0:1883)"
  log "핫스팟 켬 (SSAFY_202 경유 SSH 는 지금 끊김)"
  if ! nmcli con up "$CON" passwd-file <(printf '802-11-wireless-security.psk:%s\n' "$HOTSPOT_PSK") >/dev/null; then
    unset HOTSPOT_PSK
    # 다시 시도할지 묻지 않는다(run 은 터미널이 없다). 사람이 고를 수 있게 손 명령만 적는다 (!112 리뷰)
    die "nmcli con up 실패 (위 nmcli 오류). 이 NM 이 AP 에서 저장 안 하는 PSK(psk-flags 2 + passwd-file)를 안 받았을 수 있다.
  손으로 1) PSK 를 프롬프트로:  sudo nmcli --ask con up $CON
  손으로 2) 1 도 안 되면 저장 방식(옛 start):  sudo nmcli con modify $CON wifi-sec.psk-flags 0 && sudo nmcli --ask con up $CON
           PSK 가 /etc/NetworkManager/system-connections/$CON.nmconnection 에 남는다. 다음 start 가 프로필을 지우고 새로 만든다"
  fi
  unset HOTSPOT_PSK
  log "SSID=$SSID 게이트웨이=$(ip -4 -o addr show "$IFACE" | awk '{print $4}')"
  log "이제 다른 기기를 $SSID 에 붙이고, 이 Pi 에서  bash $0 monitor 30"
}

do_monitor() {
  need_iw
  MIN="${1:-30}"; mkdir -p "$OUT"; CSV="$OUT/stations.csv"
  echo "ts,stations,min_signal_dbm,broker_clients,temp_c,throttled,macs" >"$CSV"
  log "모니터 ${MIN}분, ${INTERVAL}초 간격 → $CSV"
  end=$(( $(date +%s) + MIN*60 )); prev_macs=""; drops=0; maxsta=0; iwfail=0
  while [ "$(date +%s)" -lt "$end" ]; do
    iwok=1
    if ! dump="$(iw dev "$IFACE" station dump 2>&1)"; then
      iwfail=$((iwfail+1)); iwok=0; [ "$iwfail" -le 3 ] && log "iw 실패: $(printf '%s' "$dump" | head -1)"; dump=""
    fi
    n="$(printf '%s' "$dump" | grep -c '^Station')"
    sig="$(printf '%s' "$dump" | awk '/signal:/{print $2}' | sort -n | head -1)"
    macs="$(printf '%s' "$dump" | awk '/^Station/{print $2}' | sort | tr '\n' ' ')"
    # $SYS 값은 sys_interval(기본 10초)마다 갱신되고, 이 mosquitto_sub 자신이 +1 로 잡힐 수 있다 → 결과 표에 옮길 때 감안
    clients="$(timeout 4 mosquitto_sub -V 5 -h 127.0.0.1 -t '$SYS/broker/clients/connected' -C 1 2>/dev/null || echo '-')"
    t="$(vcgencmd measure_temp 2>/dev/null | sed "s/temp=//;s/'C//")"; thr="$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2)"
    ncsv="$n"; [ "$iwok" -eq 1 ] || ncsv="-"   # iw 가 실패한 샘플은 0 대가 아니라 빈 값
    echo "$(date '+%Y-%m-%dT%H:%M:%S'),$ncsv,${sig:--},$clients,$t,$thr,$macs" >>"$CSV"
    # 끊김: 직전 샘플에 있던 MAC 이 사라지면 1회 (한 대 나가고 한 대 들어와 STA 수가 같아도 잡힌다)
    # shellcheck disable=SC2086
    gone="$(comm -23 <(printf '%s\n' $prev_macs) <(printf '%s\n' $macs) | tr '\n' ' ')"
    if [ "$iwok" -eq 1 ] && [ -n "${gone// /}" ]; then
      for _ in $gone; do drops=$((drops+1)); done
      log "끊김: $gone(STA $(printf '%s\n' $prev_macs | grep -c .) → $n)"
    fi
    [ "$n" -gt "$maxsta" ] && maxsta=$n
    [ "$iwok" -eq 1 ] && prev_macs="$macs"   # iw 가 실패한 샘플은 비교에서 뺀다(전부 나간 것으로 세지 않음)
    printf '\r%s STA=%s 최저신호=%s dBm broker=%s %s°C   ' "$(date +%H:%M:%S)" "$n" "${sig:--}" "$clients" "$t"
    sleep "$INTERVAL"
  done; echo
  {
    echo "# 핫스팟 동시 접속 실측 요약 ($(date +%F), $(hostname))"; echo
    echo "- 시간: ${MIN}분, 샘플 $(( $(wc -l <"$CSV") - 1 ))개, SSID $SSID ($BAND ch$CHAN), iw 실패 ${iwfail}회"
    echo "- 동시 접속 최대 **${maxsta}대**, 끊김(직전 샘플의 MAC 이 사라진 횟수) **${drops}회**"
    echo "- 신호 최저: $(awk -F, 'NR>1 && $3!="-"{print $3}' "$CSV" | sort -n | head -1) dBm, 브로커 클라이언트 최대: $(awk -F, 'NR>1 && $4!="-"{print $4}' "$CSV" | sort -n | tail -1) (\$SYS 10초 갱신, 모니터 자신 +1 가능)"
    echo "- 온도 최고: $(awk -F, 'NR>1{print $5}' "$CSV" | sort -n | tail -1)°C, throttled 로 나온 값: $(awk -F, 'NR>1{print $6}' "$CSV" | sort -u | tr '\n' ' ')"
    echo; echo "구성(손으로): 참여 기기 목록(Pi/노트북/휴대폰 각 몇 대) ____ / 거리 ____ / 장소 ____ / 비고 ____"
  } | tee "$OUT/summary.md"
  [ -n "${SUDO_USER:-}" ] && chown -R "$SUDO_USER" "$OUT" 2>/dev/null
  return 0
}

do_stop() {
  need_root
  nmcli con down "$CON" >/dev/null 2>&1; log "핫스팟 내림. 프로필($CON)은 남김(autoconnect no)"
  if [ -e "$MARK" ]; then
    systemctl stop mosquitto && log "mosquitto 내림 (start 가 켠 것)"; rm -f "$MARK"
  else
    log "mosquitto 는 start 가 켠 게 아니라 그대로 둠: $(systemctl is-active mosquitto)"
  fi
}

case "${1:-}" in
start)   do_start ;;
monitor) do_monitor "${2:-30}" ;;
stop)    do_stop ;;
run)
  # start→monitor→stop 을 SSH 세션과 떼어서 돌린다. PSK 는 여기서(터미널이 아직 있을 때) 받아 자식에 환경변수로만 넘긴다.
  need_root; need_iw
  MIN="${2:-30}"
  if [ "${3:-}" != "_bg" ]; then
    read_psk
    mkdir -p "$OUT"; LOG="$OUT/run.log"
    HOTSPOT_PSK="$HOTSPOT_PSK" HOTSPOT_OUT="$OUT" setsid nohup bash "$0" run "$MIN" _bg >"$LOG" 2>&1 </dev/null &
    log "백그라운드 실행 (pid $!). ${MIN}분 뒤 핫스팟을 내리고 SSAFY_202 로 돌아온다."
    log "진행 보기: 노트북을 $SSID 에 붙여  ssh ${SUDO_USER:-${USER:-$(id -un)}}@10.42.0.1  →  tail -f $LOG"
    log "중간에 끝내기: 같은 길로 들어가  sudo kill $!  (trap 이 stop 을 실행)"
    sleep 3   # 핫스팟을 켜기 전에 멈췄으면(1883 점유, nmcli 실패 등) 여기서 보여 준다. 정상이면 이 사이에 SSH 가 끊긴다
    kill -0 $! 2>/dev/null || { cat "$LOG"; die "백그라운드가 바로 끝났다. 위 로그를 보고 다시"; }
    exit 0
  fi
  trap 'log "중단 신호 → stop"; do_stop; exit 130' INT TERM
  do_start; do_monitor "$MIN"; do_stop
  ;;
client)
  NAME="${2:-$(hostname)}"; command -v mosquitto_pub >/dev/null || die "mosquitto-clients 필요"
  log "클라이언트 $NAME → $BROKER: 연결 1개로 2초마다 QoS 1 발행 + 구독 (Ctrl-C 종료)"
  SUB=""; PUB=""
  cleanup() { [ -n "$SUB" ] && kill "$SUB" 2>/dev/null; [ -n "$PUB" ] && kill -- -"$PUB" 2>/dev/null; }
  trap 'cleanup; exit 0' INT TERM; trap cleanup EXIT
  while :; do
    # 구독: 첫 연결에 실패하면 mosquitto_sub 가 exit 1 로 끝나므로 돌 때마다 살아 있는지 보고 다시 띄운다 (!53 리뷰)
    kill -0 "$SUB" 2>/dev/null || { mosquitto_sub -V 5 -h "$BROKER" -k 10 -i "sub-$NAME" -t 'e111/v1/test/#' >/dev/null 2>&1 & SUB=$!; }
    # 실제 단말처럼(node.py) 연결 하나를 유지하고 QoS 1 로 보낸다. 매번 connect/disconnect 하면 broker_clients 가 흔들린다.
    # setsid 로 묶어 두면 종료 때 발행 파이프라인(생성 루프+mosquitto_pub)을 한 번에 내릴 수 있다.
    # `while date` 라서 mosquitto_pub 가 끝나면(연결 거부 등) 다음 date 가 SIGPIPE 로 실패하며 루프도 끝난다 → wait 가 돌아온다
    setsid bash -c 'while date +%s; do sleep 2; done | mosquitto_pub -V 5 -h "$0" -k 10 -q 1 -i "pub-$1" -t "e111/v1/test/$1" -l 2>/dev/null' "$BROKER" "$NAME" &
    PUB=$!; wait "$PUB" 2>/dev/null; kill -- -"$PUB" 2>/dev/null; PUB=""
    # 여기 오는 경우: 브로커가 아직 안 떠서 연결 거부(핫스팟 켜기 전에 client 를 먼저 띄운 경우) 등.
    # 연결된 뒤 브로커가 죽으면 mosquitto_pub -l 은 안 끝나고, 브로커가 같은 포트로 다시 뜨면 스스로 다시 붙어 발행을 잇는다(2.0.18 확인, 상해. 2.0.21 미확인)
    log "발행 연결 안 됨/끊김 → 2초 뒤 재시도"; sleep 2
  done
  ;;
*) sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
