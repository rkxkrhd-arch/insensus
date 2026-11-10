#!/usr/bin/env bash
# wifi_profiles.sh — 무선망 프로필 AP(진행자)·STA(참여자)를 만든다 (Jira S15P31E111-62, WP-107, F-14-R1~R7·R11)
#
# 모든 단말에 둘 다 둔다(같은 이미지). 프로필을 켜지는 않는다. 켜는 일은 역할 유닛이 한다(S15P31E111-63).
#   e111-ap   autoconnect no. NM 공유 모드라 DHCP 를 주고 게이트웨이 주소가 고정이다
#   e111-sta  autoconnect yes. 기본 경로·DNS 를 받지 않는다. 대역·채널은 잠그지 않는다(현장에서 진행자만 바꿔도 붙게)
#   e111-no-nat.conf  공유 모드의 NAT·IP 포워딩을 끈다(F-14-R7)
#
# 단말에서 (sudo 필요: secrets.env 를 읽는다)
#   sudo bash wifi_profiles.sh [plan]   미리보기. 아무것도 바꾸지 않는다
#   sudo bash wifi_profiles.sh apply    쓴다. 두 번 돌려도 같다. NAT 설정이 바뀔 때만 NM 을 다시 시작한다
#   sudo bash wifi_profiles.sh check    확인만. NM 이 읽은 값, NAT·포워딩, 켜져 있으면 기본 경로·브로커·바깥. 실패가 있으면 종료 코드 1
#   sudo bash wifi_profiles.sh remove   되돌리기 미리보기. 지울 프로필·파일만 보이고 멈춘다
#   sudo bash wifi_profiles.sh remove --yes   되돌리기. 프로필 둘과 NAT 설정을 지우고 NM 을 다시 시작한다
#
# 값은 여기서만 읽는다. 코드에 기본값이 없다.
#   /etc/e111/common.json   network.ssid·band·channel·gateway·prefix (infra/device-config.md §4)
#   /etc/e111/secrets.env   E111_WIFI_PSK=<값> 한 줄, 따옴표 없이, 0600 root (양식 infra/scripts/secrets.env.example)
#
# 시험 전용 환경변수 (infra/scripts/tests). 단말에서는 주지 않는다
#   E111_WIFI_ROOT       이 폴더를 / 로 본다. 이때 NM·systemd 를 바꾸는 명령(nmcli connection load·delete,
#                        systemctl restart)은 E111_WIFI_FAKE_BIN 의 가짜만 부른다. 가짜가 없으면 부르지 않고 로그만 남긴다
#   E111_WIFI_FAKE_BIN   가짜 nmcli·systemctl 이 있는 폴더
set -uo pipefail
PATH="$PATH:/usr/sbin:/sbin"   # Debian 은 일반 사용자 PATH 에 sbin 이 없다 (hotspot_test.sh:19 와 같은 이유)
ROOT="${E111_WIFI_ROOT:-}"     # 시험 전용: 이 폴더를 / 로 본다. sudo 가 환경변수를 지우므로 단말에서는 비어 있다
FAKE_BIN="${E111_WIFI_FAKE_BIN:-}"
COMMON="$ROOT/etc/e111/common.json"
SECRETS="$ROOT/etc/e111/secrets.env"
CONN_DIR="$ROOT/etc/NetworkManager/system-connections"
NAT_CONF="$ROOT/etc/NetworkManager/conf.d/e111-no-nat.conf"
FORWARD="$ROOT/proc/sys/net/ipv4/ip_forward"
IFACE=wlan0       # F-14-R1: 내장 Wi-Fi 만 쓴다
EXTERNAL=1.1.1.1  # check 가 참여자에서 나가 보는 바깥 주소 (T-NET-12)
AP=e111-ap
STA=e111-sta
AP_FILE="$CONN_DIR/$AP.nmconnection"
STA_FILE="$CONN_DIR/$STA.nmconnection"
AP_UUID=43871627-bf6a-5c7f-8176-c8d8bf7233db    # uuid5(DNS, "e111-ap.e111"). 단말마다·실행마다 같아야 파일이 같다
STA_UUID=f8db96e1-e0cb-534c-bbce-d57285bb280a   # uuid5(DNS, "e111-sta.e111")
# firewall-backend=none 이면 NM 이 masquerade 규칙도 ip_forward 도 건드리지 않는다. DHCP(dnsmasq)는 그대로 뜬다.
# NM 은 이 값을 시작할 때 한 번 읽어 간직한다. nmcli general reload 로는 안 바뀌어서 다시 시작해야 한다 (11/06 NM 1.52.1 실측)
NAT_WANT=$'[main]\nfirewall-backend=none\n'

TMP=""
OLD=()   # 이번 실행이 덮어쓴 파일의 예전 내용(하드 링크). 실패하면 undo 가 되돌린다. 끝나면 지운다
trap '[ -z "$TMP" ] || rm -f "$TMP"; rm -f ${OLD[@]+"${OLD[@]}"}' EXIT
log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { printf '오류: %s\n' "$*" >&2; exit 1; }
need_root() { [ -n "$ROOT" ] || [ "$(id -u)" -eq 0 ] || die "sudo 로 실행"; }
# 시험 폴더가 진짜 / 이면 시험 모드로 진짜 /etc 를 쓰게 된다
[ -z "$ROOT" ] || [ ! "$ROOT" -ef / ] || die "E111_WIFI_ROOT 는 시험 전용이다. / 를 주지 않는다"

change() {   # change <명령> <인자…>: NM·systemd 를 바꾸는 명령은 이것으로만 부른다
  if [ -z "$ROOT" ]; then "$@"; return; fi
  # 시험 모드: 진짜 시스템 명령을 부르지 않는다. 시험 변수만으로 단말의 NM 이 바뀌면 안 된다
  if [ -n "$FAKE_BIN" ] && [ -x "$FAKE_BIN/$1" ]; then "$FAKE_BIN/$1" "${@:2}"; return; fi
  log "시험 모드(E111_WIFI_ROOT): 진짜 명령을 부르지 않았다: $*" >&2
}

read_network() {   # SSID BAND CHANNEL GATEWAY PREFIX MQTT_HOST. 값이 없거나 틀리면 멈춘다. 기본값으로 채우지 않는다
  [ -r "$COMMON" ] || die "공통 설정을 못 읽는다: $COMMON (infra/device-config.md §4)"
  local out
  out="$(python3 - "$COMMON" <<'PY'
import ipaddress, json, re, sys

def stop(why):
    print(f"{sys.argv[1]}: {why}")
    sys.exit(1)

try:
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    net = data["network"]
    ssid, band, channel, gateway, prefix = (net[k] for k in ("ssid", "band", "channel", "gateway", "prefix"))
except (OSError, ValueError, KeyError, TypeError) as e:
    stop(f"network.ssid·band·channel·gateway·prefix 를 못 읽음 ({e!r})")

if not (isinstance(ssid, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,32}", ssid)):
    stop("network.ssid 는 영문·숫자·-·_ 1~32자")
# F-14-R11: 국가 KR 의 비DFS 채널만. 5GHz 52~144 는 레이더 감지 의무가 있어 AP 로 쓰지 않는다
CHANNELS = {"bg": set(range(1, 14)), "a": {36, 40, 44, 48, 149, 153, 157, 161}}
if not (isinstance(band, str) and band in CHANNELS):
    stop("network.band 는 bg 또는 a")
if type(channel) is not int or channel not in CHANNELS[band]:
    stop(f"network.channel {channel!r} 는 대역 {band} 의 비DFS 채널이 아님: {sorted(CHANNELS[band])}")
if type(prefix) is not int or not 8 <= prefix <= 30 or not isinstance(gateway, str):
    stop("network.gateway 는 IPv4 주소 문자열, network.prefix 는 8~30 정수")
try:
    ipaddress.IPv4Address(gateway)
except ValueError:
    stop(f"network.gateway {gateway!r} 는 IPv4 주소가 아님")
mqtt = data.get("mqtt")
host = mqtt.get("host") if isinstance(mqtt, dict) else None
print(ssid, band, channel, gateway, prefix, host if isinstance(host, str) and host else "-")
PY
)" || die "$out"
  read -r SSID BAND CHANNEL GATEWAY PREFIX MQTT_HOST <<<"$out"
}

read_psk() {   # PSK. 값은 어디에도 찍지 않는다
  [ -r "$SECRETS" ] || die "비밀번호 파일을 못 읽는다: $SECRETS (E111_WIFI_PSK=<값> 한 줄, 0600 root)"
  local owner=0
  [ -z "$ROOT" ] || owner="$(id -u)"
  [ "$(stat -c '%a %u' "$SECRETS")" = "600 $owner" ] \
    || die "$SECRETS 권한이 0600 root 가 아니다 → sudo chown root:root $SECRETS && sudo chmod 600 $SECRETS"
  # source 하지 않는다: root 로 값을 실행하면 안 된다. sed 는 파일을 읽을 뿐이라 값이 명령 인자에 안 보인다
  PSK="$(sed -n 's/^E111_WIFI_PSK=//p' "$SECRETS" | tail -n 1)"
  local LC_ALL=C   # 길이는 바이트, [:print:] 는 ASCII 로 센다
  [ -n "$PSK" ] || die "$SECRETS 에 E111_WIFI_PSK 값이 없다"
  [ "${#PSK}" -ge 8 ] && [ "${#PSK}" -le 63 ] || die "$SECRETS 의 PSK 는 8~63자여야 한다 (WPA2)"
  [[ "$PSK" != *[![:print:]]* ]] || die "$SECRETS 의 PSK 에 ASCII 가 아닌 글자나 제어 문자가 있다 (윈도 줄바꿈 CR 포함)"
  [[ "$PSK" != " "* && "$PSK" != *" " ]] || die "$SECRETS 의 PSK 앞뒤에 공백이 있다"
}

render() {   # AP_WANT STA_WANT: NM keyfile 내용. 같은 입력이면 어느 단말에서나 같은 바이트다
  local psk="${PSK//\\/\\\\}"   # keyfile 에서 역슬래시는 \\ 로 쓴다
  # proto·pairwise·group: F-14-R3 WPA2 이상. nmcli 자체 핫스팟과 같은 값이다 (NM 1.52.1 src/nmcli/devices.c:4159)
  AP_WANT="[connection]
id=$AP
uuid=$AP_UUID
type=wifi
autoconnect=false
interface-name=$IFACE

[wifi]
band=$BAND
channel=$CHANNEL
mode=ap
ssid=$SSID

[wifi-security]
group=ccmp;
key-mgmt=wpa-psk
pairwise=ccmp;
proto=rsn;
psk=$psk

[ipv4]
address1=$GATEWAY/$PREFIX
method=shared

[ipv6]
method=disabled
"
  # autoconnect-retries=0: 끝없이 다시 붙는다(F-14-R4). 기본값은 4번 시도한 뒤 한동안 막힌다 (nm-settings-nmcli)
  # autoconnect-priority=100: 다른 망보다 먼저 붙는다(D-73 추천안)
  STA_WANT="[connection]
id=$STA
uuid=$STA_UUID
type=wifi
autoconnect=true
autoconnect-priority=100
autoconnect-retries=0
interface-name=$IFACE

[wifi]
mode=infrastructure
ssid=$SSID

[wifi-security]
key-mgmt=wpa-psk
psk=$psk

[ipv4]
ignore-auto-dns=true
method=auto
never-default=true

[ipv6]
method=disabled
"
}

load_all() { need_root; read_network; read_psk; render; }

same() {   # same <경로> <모드> <내용>: 파일의 내용과 모드가 같으면 0. x 는 $() 가 끝 줄바꿈을 지우는 것을 막는다
  [ -f "$1" ] && [ "$(stat -c %a "$1")" = "$2" ] && [ "$(cat "$1"; printf x)" = "$3x" ]
}

old_of() { printf '%s/.%s.e111-old' "$(dirname "$1")" "$(basename "$1")"; }   # NM 은 . 으로 시작하는 파일을 안 읽는다

put_file() {   # put_file <경로> <모드> <내용>: 다를 때만 원자적으로 쓴다. 썼으면 0, 그대로면 1
  same "$@" && return 1
  local old
  old="$(old_of "$1")"
  mkdir -p "$(dirname "$1")" || die "폴더를 못 만든다: $(dirname "$1")"
  TMP="$(mktemp "$(dirname "$1")/.e111.XXXXXX")" || die "임시 파일을 못 만든다"   # mktemp 는 0600 으로 만든다
  # 예전 파일을 하드 링크로 남긴다. undo 가 내용·모드·수정 시각 그대로 되돌린다
  rm -f "$old"
  if [ -f "$1" ]; then
    ln "$1" "$old" || die "예전 파일을 못 남겼다: $1"
    OLD+=("$old")
  fi
  if ! { printf '%s' "$3" >"$TMP" && chmod "$2" "$TMP" && mv -f "$TMP" "$1"; }; then die "못 썼다: $1"; fi
  TMP=""
}

undo() {   # undo <경로…>: put_file 이 이번에 쓴 파일을 예전으로 되돌린다. 예전 파일이 없었으면 지운다
  local f
  for f in "$@"; do
    if [ -f "$(old_of "$f")" ]; then mv -f "$(old_of "$f")" "$f"; else rm -f "$f"; fi
  done
}

mask() { sed 's/^psk=.*/psk=(숨김)/'; }

plan_file() {   # plan_file <경로> <모드> <내용>: 그대로면 1
  if same "$@"; then
    printf '그대로    %s\n' "$1"
    return 1
  elif [ ! -f "$1" ]; then
    printf '새로 만듦 %s (모드 %s)\n' "$1" "$2"
    printf '%s' "$3" | mask | sed 's/^/    /'
  else
    printf '바뀜      %s (모드 %s)\n' "$1" "$2"
    local out
    out="$(diff <(mask <"$1") <(printf '%s' "$3" | mask))"
    printf '%s\n' "${out:-비밀번호 또는 권한만 다름}" | sed 's/^/    /'
  fi
}

forward_on() { [ "$(cat "$FORWARD" 2>/dev/null)" = 1 ]; }

do_plan() {
  load_all
  printf 'SSID=%s 대역=%s 채널=%s 게이트웨이=%s/%s PSK=있음\n\n' "$SSID" "$BAND" "$CHANNEL" "$GATEWAY" "$PREFIX"
  local will=0
  plan_file "$NAT_CONF" 644 "$NAT_WANT" && { will=1; printf '    → apply 가 NetworkManager 를 다시 시작한다\n'; }
  plan_file "$AP_FILE" 600 "$AP_WANT" && will=1
  plan_file "$STA_FILE" 600 "$STA_WANT" && will=1
  if forward_on; then will=1; printf '바뀜      ip_forward 1 → 0 (이전 공유 모드가 남긴 값)\n'; fi
  echo
  if [ "$will" -eq 1 ]; then echo "미리보기만 했다. 쓰려면: sudo bash $0 apply"; else echo "바뀌는 것 없음"; fi
}

PASS=0; FAIL=0; QUIET=""
ok() { PASS=$((PASS + 1)); [ -n "$QUIET" ] || printf '[통과] %s\n' "$*"; }
bad() { FAIL=$((FAIL + 1)); printf '[실패] %s\n' "$*"; }
note() { [ -n "$QUIET" ] || printf '[참고] %s\n' "$*"; }

expect() {   # expect <프로필> <속성> <값>: 파일이 아니라 NM 이 읽어 간직한 값을 본다
  local got
  got="$(nmcli -g "$2" connection show "$1" 2>/dev/null)"
  if [ "$got" = "$3" ]; then ok "$1 $2 = $3"; else bad "$1 $2 = '$got' (기대 $3)"; fi
}

check_profiles() {
  expect "$AP" connection.autoconnect no
  expect "$AP" 802-11-wireless.mode ap
  expect "$AP" 802-11-wireless.ssid "$SSID"
  expect "$AP" 802-11-wireless.band "$BAND"
  expect "$AP" 802-11-wireless.channel "$CHANNEL"
  expect "$AP" 802-11-wireless-security.proto rsn
  expect "$AP" ipv4.method shared
  expect "$AP" ipv4.addresses "$GATEWAY/$PREFIX"
  expect "$STA" connection.autoconnect yes
  expect "$STA" 802-11-wireless.mode infrastructure
  expect "$STA" 802-11-wireless.ssid "$SSID"
  expect "$STA" ipv4.method auto
  expect "$STA" ipv4.never-default yes
  expect "$STA" ipv4.ignore-auto-dns yes
}

active_profile() { nmcli -g GENERAL.CONNECTION device show "$IFACE" 2>/dev/null; }

do_apply() {
  load_all
  local changed=0 written=() loaded=() f g
  if put_file "$NAT_CONF" 644 "$NAT_WANT"; then
    changed=1
    log "기록: $NAT_CONF → NetworkManager 다시 시작 (SSH 가 끊기면 다시 접속해 check 를 돌린다)"
    # 실패하면 설정을 예전으로 되돌린다. 새 설정을 남기면 다음 apply 가 "같다"고 보고 재시작을 건너뛰어 NAT 가 켜진 채로 남는다
    change systemctl restart NetworkManager || { undo "$NAT_CONF"; die "NetworkManager 다시 시작 실패"; }
  fi
  put_file "$AP_FILE" 600 "$AP_WANT" && written+=("$AP_FILE")
  put_file "$STA_FILE" 600 "$STA_WANT" && written+=("$STA_FILE")
  for f in ${written[@]+"${written[@]}"}; do
    changed=1
    if ! change nmcli connection load "$f" >/dev/null; then
      # 이번에 쓴 파일을 모두 예전으로 되돌린다. 새 파일을 남기면 다음 apply 가 "같다"고 보고 load 를 건너뛴다.
      # 앞에서 이미 읽힌 파일은 되돌린 내용을 NM 에 다시 읽힌다
      undo "${written[@]}"
      for g in ${loaded[@]+"${loaded[@]}"}; do
        change nmcli connection load "$g" >/dev/null 2>&1 || log "NM 에 되돌린 파일을 다시 읽히지 못했다: $g"
      done
      die "NM 이 프로필을 안 읽는다: $f (이번에 쓴 파일은 예전으로 되돌렸다)"
    fi
    loaded+=("$f")
    log "기록: $f"
  done
  if forward_on; then
    changed=1
    echo 0 >"$FORWARD" || die "ip_forward 를 못 껐다"
    log "ip_forward 1 → 0 (이전 공유 모드가 남긴 값)"
  fi
  QUIET=1
  check_profiles
  [ "$FAIL" -eq 0 ] || die "NM 이 읽은 값이 기대와 다르다 (위 줄)"
  if [ "$changed" -eq 0 ]; then
    log "바뀐 것 없음"
  else
    case "$(active_profile)" in
      "$AP" | "$STA") log "참고: 지금 켜진 프로필은 내렸다 올려야 새 값이 반영된다" ;;
    esac
    log "끝. 프로필을 켜지는 않았다. 확인: sudo bash $0 check"
  fi
}

check_rules() {   # check_rules <이름> <찾을 말> <명령…>: 읽지 못하면 통과라고 하지 않는다
  local name="$1" word="$2" out
  shift 2
  if ! command -v "$1" >/dev/null; then note "$name 없음: 이 도구의 규칙은 없다"; return; fi
  if ! out="$("$@" 2>/dev/null)"; then note "$name 규칙 못 읽음. 손으로 본다: $*"; return; fi
  if grep -qi -- "$word" <<<"$out"; then bad "$name 에 NAT 규칙이 있다 ($word)"; else ok "$name 에 NAT 규칙 없음"; fi
}

check_no_route() {   # F-14-R7, T-NET-12: 켜졌든 꺼졌든 본다
  if [ "$(cat "$FORWARD" 2>/dev/null)" = 0 ]; then ok "ip_forward = 0"; else bad "ip_forward 가 0 이 아니다 → sudo bash $0 apply"; fi
  check_rules nft masquerade nft list ruleset
  check_rules iptables MASQUERADE iptables -t nat -S
}

check_no_default() {
  local route
  route="$(ip -4 route show default)"
  if [ -z "$route" ]; then ok "기본 경로 없음"; else bad "기본 경로가 있다: $route (유선·다른 망을 뺀다. F-14-R7)"; fi
}

check_broker() {   # QoS 1 이라 브로커가 받았다고 답해야 0 이다. -V 5: 브로커 max_keepalive 10 때문에 필요하다 (setup_base.sh:91)
  if timeout 5 mosquitto_pub -V 5 -k 10 -q 1 -h "$GATEWAY" -t e111/v1/test/wifi-check -n >/dev/null 2>&1; then
    ok "브로커 $GATEWAY:1883 이 받는다"
  else
    bad "브로커 $GATEWAY:1883 이 안 받는다"
  fi
}

do_check() {
  load_all
  local active route
  if same "$NAT_CONF" 644 "$NAT_WANT"; then ok "$NAT_CONF 가 기대와 같다"; else bad "$NAT_CONF 가 다르다 → apply"; fi
  if same "$AP_FILE" 600 "$AP_WANT"; then ok "$AP_FILE 가 설정과 같다"; else bad "$AP_FILE 가 설정과 다르다 → apply"; fi
  if same "$STA_FILE" 600 "$STA_WANT"; then ok "$STA_FILE 가 설정과 같다"; else bad "$STA_FILE 가 설정과 다르다 → apply"; fi
  check_profiles
  check_no_route
  [ "$MQTT_HOST" = "-" ] || [ "$MQTT_HOST" = "$GATEWAY" ] \
    || note "common.json mqtt.host($MQTT_HOST)가 게이트웨이($GATEWAY)와 다르다. 참여자 백엔드가 이 망의 브로커로 안 간다"
  active="$(active_profile)"
  case "$active" in
    "$AP")
      if ip -4 -o addr show dev "$IFACE" | grep -qF "inet $GATEWAY/$PREFIX "; then
        ok "$IFACE 주소 = $GATEWAY/$PREFIX"
      else
        bad "$IFACE 주소가 $GATEWAY/$PREFIX 가 아니다"
      fi
      check_no_default
      check_broker
      ;;
    "$STA")
      route="$(ip -4 route get "$GATEWAY")"
      if grep -q " via " <<<"$route" || ! grep -q "dev $IFACE" <<<"$route"; then
        bad "게이트웨이로 가는 길이 이 망이 아니다: $route"
      else
        ok "게이트웨이 $GATEWAY 가 $IFACE 바로 옆이다"
      fi
      check_no_default
      check_broker
      if ping -c 1 -W 2 "$EXTERNAL" >/dev/null 2>&1; then bad "$EXTERNAL 로 밖으로 나간다"; else ok "$EXTERNAL 로 못 나간다"; fi
      ;;
    *)
      note "$IFACE 에 켜진 프로필: '${active:-없음}'. 기본 경로·브로커·바깥은 $AP 나 $STA 를 켠 뒤에 본다"
      ;;
  esac
  printf '\n통과 %s · 실패 %s\n' "$PASS" "$FAIL"
  [ "$FAIL" -eq 0 ]
}

do_remove() {   # do_remove [--yes]: --yes 가 없으면 지울 것만 보이고 멈춘다
  need_root
  local yes="${1:-}" c f active profiles=() files=()
  [ -z "$yes" ] || [ "$yes" = --yes ] || die "remove 뒤에는 --yes 만 온다: $yes"
  for c in "$AP" "$STA"; do
    if nmcli -t -f NAME connection show 2>/dev/null | grep -qxF "$c"; then profiles+=("$c"); fi
  done
  for f in "$AP_FILE" "$STA_FILE" "$NAT_CONF"; do
    if [ -e "$f" ]; then files+=("$f"); fi
  done
  if [ "${#profiles[@]}" -eq 0 ] && [ "${#files[@]}" -eq 0 ]; then log "지울 것 없음"; return 0; fi
  active="$(active_profile)"
  case "$active" in "$AP" | "$STA") ;; *) active="" ;; esac

  if [ -z "$yes" ]; then
    echo "지울 것 (common.json·secrets.env·다른 프로필은 그대로 둔다)"
    for c in ${profiles[@]+"${profiles[@]}"}; do printf '  프로필 %s\n' "$c"; done
    for f in ${files[@]+"${files[@]}"}; do printf '  파일   %s\n' "$f"; done
    [ ! -e "$NAT_CONF" ] || echo "  → NetworkManager 를 다시 시작한다 (공유 모드의 NAT 가 기본값으로 돌아간다)"
    [ -z "$active" ] || echo "  → 지금 켜진 $active 도 지운다. 이 망으로 들어온 SSH 는 끊긴다"
    printf '\n미리보기만 했다. 지우려면: sudo bash %s remove --yes\n' "$0"
    return 0
  fi

  [ -z "$active" ] || log "참고: 지금 켜진 $active 를 지운다. 이 망으로 들어온 SSH 는 끊긴다"
  for c in ${profiles[@]+"${profiles[@]}"}; do
    change nmcli connection delete id "$c" >/dev/null || die "프로필을 못 지웠다: $c"
    log "지움: $c"
  done
  rm -f "$AP_FILE" "$STA_FILE"
  if [ -e "$NAT_CONF" ]; then
    rm -f "$NAT_CONF"
    change systemctl restart NetworkManager || die "NetworkManager 다시 시작 실패"
    log "지움: $NAT_CONF → NetworkManager 다시 시작 (공유 모드의 NAT 가 기본값으로 돌아간다)"
  fi
  log "되돌림 끝. common.json·secrets.env·다른 프로필은 건드리지 않았다"
}

case "${1:-plan}" in
  plan) do_plan ;;
  apply) do_apply ;;
  check) do_check ;;
  remove) do_remove "${2:-}" ;;
  *) sed -n '2,/^[^#]/s/^# \{0,1\}//p' "$0"; exit 2 ;;   # 머리 주석 전체
esac
