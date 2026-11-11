#!/usr/bin/env bash
# install_selfnet_sudo.sh — 자체망 전환(selfnet.sh on·off)을 sudo 비밀번호 없이 부르게 한다 (Jira S15P31E111-215)
#
#   bash install_selfnet_sudo.sh [plan]        무엇을 할지 보여 준다. 아무것도 바꾸지 않는다
#   sudo bash install_selfnet_sudo.sh install  selfnet.sh·hotspot_offline.sh·hotspot_test.sh 를 root 소유 /usr/local/lib/e111-selfnet 에
#                                              복사하고, /etc/sudoers.d/e111-selfnet(0440, visudo -cf 검사 통과)을 넣는다
#                                              배포(e111 deploy) 뒤 다시 친다. 설치본은 저장소 판을 따라오지 않는다(selfnet.sh plan·status 가 알린다)
#   sudo bash install_selfnet_sudo.sh remove   drop-in 과 복사본을 지운다
#   bash install_selfnet_sudo.sh status        drop-in·복사본·저장소 판 비교, 이 사용자가 비밀번호 없이 부를 수 있나 (sudo 없음)
#
# 설치 뒤 쓰는 법: sudo /usr/local/lib/e111-selfnet/selfnet.sh on [--at HH:MM] [--for 분] [--no-reboot]
#                  sudo /usr/local/lib/e111-selfnet/selfnet.sh off
#   앞에 bash 를 붙이면(sudo bash …) 규칙과 맞지 않아 비밀번호를 묻는다. PSK 는 지금처럼 사람이 두 번 친다(저장하지 않는다).
# 왜 복사하나: 사용자 홈의 ~/e111/infra/scripts/selfnet.sh 를 NOPASSWD 로 열면, 그 사용자 권한으로 도는 아무 프로그램(화면 앱 브라우저,
#   백엔드)이나 그 파일을 고쳐 root 로 돌릴 수 있다(비밀번호 없는 권한 상승). 그래서 사용자가 못 고치는 자리의 복사본만 연다:
#   파일과 그 위 폴더가 모두 root 소유이고 그룹·남이 못 쓰며 링크가 아니어야 한다. 아니면 넣지 않는다.
#   허용 명령은 「selfnet.sh on」, 「selfnet.sh on <인자>」, 「selfnet.sh off」 셋이다. payload·restore 는 root 로 돌 이유가 없다.
#   SETENV 가 없어 환경 변수를 못 넘기고, env_reset 을 이 명령에 다시 건다(시험용 E111_*·HOTSPOT_* 변수로 다른 파일을 부르지 못하게).
#   원본은 사용자 권한으로 읽는다: root 가 사용자 경로의 링크를 따라가 다른 파일(/etc/shadow 등)을 복사본에 담지 않게.
# install·remove 는 sudo 비밀번호가 든다(사람이 보는 창에서 친다). E111_ROOT·E111_SELFNET_HOME·E111_SELFNET_TEST 는 시험만 쓴다
set -u
PATH="$PATH:/usr/sbin:/sbin"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="${E111_ROOT:-}"                        # 시험: 가짜 / (그 아래에 usr/local/lib, etc/sudoers.d)
LIB="$R/usr/local/lib/e111-selfnet"
DROP="$R/etc/sudoers.d/e111-selfnet"
FILES=(selfnet.sh hotspot_offline.sh hotspot_test.sh)
U="${SUDO_USER:-$(id -un)}"
UH="${E111_SELFNET_HOME:-$(getent passwd "$U" | cut -d: -f6)}"; UH="${UH:-$HOME}"

log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { log "오류: $*" >&2; exit 1; }
need_root() { [ -n "${E111_SELFNET_TEST:-}" ] || [ "$(id -u)" -eq 0 ] || die "sudo 로 실행 (sudo bash $0 $1)"; }
as_user() { if [ "$(id -u)" -eq 0 ] && [ "$U" != root ]; then runuser -u "$U" -- "$@"; else "$@"; fi; }

rule() {   # drop-in 내용. 명령은 root 소유 복사본의 절대 경로만 쓴다(bash·사용자 홈 경로·경로 와일드카드 없음)
  local c="$LIB/selfnet.sh"
  echo "# install_selfnet_sudo.sh(S15P31E111-215)가 쓴다. 손으로 고치지 않는다. 빼기: sudo bash install_selfnet_sudo.sh remove"
  echo "# $U 가 자체망 전환(on·off)을 비밀번호 없이 부른다. root 소유 복사본만, 환경 변수는 못 넘긴다(SETENV 없음, env_reset)"
  echo "Defaults!$c env_reset"
  echo "$U ALL=(root) NOPASSWD: $c on, $c on *, $c off"
}

safe_path() {   # safe_path <경로>: 그 경로와 위 폴더(시험이면 E111_ROOT 까지)가 링크가 아니고, 이 설치를 도는 uid(root) 소유이고, 그룹·남이 못 쓴다
  local p="$1" own mode me top="${R:-/}"
  me="$(id -u)"
  while :; do
    [ ! -L "$p" ] || { echo "$p 가 링크다"; return 1; }
    read -r own mode < <(stat -c '%u %a' "$p" 2>/dev/null) || { echo "$p 가 없다"; return 1; }
    [ "$own" = "$me" ] || { echo "$p 의 소유자가 uid $own 이다 (필요: $me)"; return 1; }
    [ $(( 8#$mode & 8#022 )) -eq 0 ] || { echo "$p 를 그룹·남이 쓸 수 있다 (모드 $mode)"; return 1; }
    [ "$p" != "$top" ] && [ "$p" != / ] || return 0
    p="$(dirname "$p")"
  done
}

in_home() {   # 경로(링크를 푼 것)가 사용자 홈 안이면 0
  local p h; p="$(readlink -f "$1")"; h="$(readlink -f "$UH")"
  [ -n "$h" ] && case "$p/" in "$h"/*) return 0 ;; esac
  return 1
}

check_user() { [[ "$U" =~ ^[a-z_][a-z0-9_-]*$ ]] && [ "$U" != root ] || die "단말 사용자로 sudo bash $0 install (지금 사용자 '$U')"; }

do_plan() {
  check_user
  log "사용자 $U, 원본 $HERE"
  log "  복사: ${FILES[*]} → $LIB/ (root 소유, 0755)"
  log "  sudoers: $DROP (0440, visudo -cf 검사 뒤 넣는다):"
  rule | sed 's/^/      /'
  log "실행: sudo bash $0 install   (비밀번호. 사람이 보는 창에서)"
}

do_install() {
  local f tmp why out
  need_root install
  check_user
  command -v visudo >/dev/null || die "visudo 가 없다 (sudo 패키지)"
  for f in "${FILES[@]}"; do [ -f "$HERE/$f" ] || die "$HERE/$f 가 없다 (e111 deploy 로 infra/scripts 를 다 보냈나)"; done
  umask 022
  mkdir -p "$LIB" || die "$LIB 를 못 만들었다"
  ! in_home "$LIB" || die "$LIB 가 사용자 홈 안이다 → 사용자가 고칠 수 있는 파일을 NOPASSWD 로 열게 된다"
  why="$(safe_path "$LIB")" || die "$LIB 에 둘 수 없다: $why → 사용자가 고칠 수 있는 자리면 비밀번호 없는 권한 상승이 된다"
  for f in "${FILES[@]}"; do
    tmp="$LIB/.$f.new"
    as_user cat "$HERE/$f" >"$tmp" || { rm -f "$tmp"; die "$HERE/$f 를 못 읽었다"; }
    chmod 0755 "$tmp" && mv -f "$tmp" "$LIB/$f" || die "$LIB/$f 를 못 썼다"
    why="$(safe_path "$LIB/$f")" || die "$LIB/$f: $why"
    log "복사: $f → $LIB/$f (sha256 $(sha256sum <"$LIB/$f" | cut -c1-12))"
  done
  mkdir -p "$(dirname "$DROP")" || die "$(dirname "$DROP") 가 없다"
  tmp="$(dirname "$DROP")/.e111-selfnet.new"   # 점으로 시작하는 이름은 sudo 가 읽지 않는다
  rule >"$tmp" && chmod 0440 "$tmp" || die "$tmp 를 못 썼다"
  if ! out="$(visudo -c -f "$tmp" 2>&1)"; then rm -f "$tmp"; die "visudo 검사 실패 → 넣지 않았다: $out"; fi
  mv -f "$tmp" "$DROP" || die "$DROP 를 못 넣었다"
  log "sudoers: $DROP (0440, visudo -cf 통과)"
  sed 's/^/    /' "$DROP"
  log "이제: sudo $LIB/selfnet.sh on --for 30  ·  sudo $LIB/selfnet.sh off   (앞에 bash 를 붙이지 않는다)"
  log "빼기: sudo bash $0 remove"
}

do_remove() {
  need_root remove
  if [ -e "$DROP" ]; then rm -f "$DROP" && log "지움: $DROP"; else log "없음: $DROP"; fi
  if [ -e "$LIB" ]; then rm -rf "$LIB" && log "지움: $LIB"; else log "없음: $LIB"; fi
  log "이제 selfnet.sh on·off 는 sudo 비밀번호를 묻는다 (sudo bash ~/e111/infra/scripts/selfnet.sh …)"
}

do_status() {
  local f why
  if [ -e "$DROP" ]; then log "sudoers: $DROP 있음 ($(stat -c '%U:%G %a' "$DROP"))"; else log "sudoers: 없음 ($DROP)"; fi
  if [ ! -d "$LIB" ]; then log "설치본: 없음 ($LIB)"; return 0; fi
  for f in "${FILES[@]}"; do
    if [ ! -f "$LIB/$f" ]; then log "설치본 $f: 없음"; continue; fi
    why="$(safe_path "$LIB/$f")" || why="위험: $why"
    if cmp -s "$HERE/$f" "$LIB/$f"; then log "설치본 $f: 이 판과 같음 ${why:-(root 소유, 남 쓰기 없음)}"
    else log "설치본 $f: 이 판과 다르다 → sudo bash $0 install ${why:+· $why}"; fi
  done
  if [ -z "$R" ] && command -v sudo >/dev/null; then
    if sudo -n -l "$LIB/selfnet.sh" off >/dev/null 2>&1; then log "비밀번호 없이 부를 수 있다: sudo $LIB/selfnet.sh on|off"
    else log "이 사용자($(id -un))는 아직 비밀번호 없이 부를 수 없다"; fi
  fi
}

case "${1:-plan}" in
plan) do_plan ;;
install) do_install ;;
remove) do_remove ;;
status) do_status ;;
*) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
