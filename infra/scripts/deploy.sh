#!/usr/bin/env bash
# deploy.sh — 노트북 → 단말 자동 배포 (infra-spec §5.9 / D-94 / WP-130)
#
# 사용: bash deploy.sh --target ssafy-02@192.168.30.84 [옵션]      (보통은  e111 deploy 2 [옵션])
#   --src DIR         보낼 루트 (기본: 이 스크립트의 상위 = 레포 루트)
#   --paths "a b"     루트 기준 보낼 경로 (기본 "infra eval backend"). 화면 앱 빌드가 생기면 "fe/dist" 추가
#   --dest DIR        단말 쪽 루트 (기본 ~/e111)
#   --setup           배포 뒤 setup_base.sh 실행 (sudo 비밀번호 입력, -t)
#   --model           배포 뒤 install_model.sh 실행 (인터넷 필요)
#   --units           배포 뒤 install_units.sh 실행 (사용자 systemd 유닛 설치·enable, sudo 없음, -64)
#   --no-restart      사용자 서비스 재시작 생략
#   --no-verify       검증(version_check·핀 공장·healthz) 생략
#   --force           백엔드가 실행 중(=세션 중일 수 있음)이어도 진행
#   --dry-run         보낼 파일 목록만
#
# 규칙(§5.9): 손으로 고치지 않고 스크립트 하나로 / 인터넷 없이 됨(tar over ssh) / sudo 변경은 --setup 으로만 /
#            세션 중 배포 금지(백엔드 active 면 중단, --force 로 무시) / 배포 뒤 버전·해시 검증
# 제외: venv, node_modules, .git, 모델(GB) — 모델은 install_model.sh 또는 USB 복사 + SHA256
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$(cd "$HERE/../.." && pwd)"   # 레포 루트
PATHS="${DEPLOY_PATHS:-infra eval backend}"   # develop 에 backend/ 가 생김(10/22). 없는 경로는 아래에서 건너뜀
DEST='~/e111'
TARGET=""; DO_SETUP=0; DO_MODEL=0; DO_UNITS=0; RESTART=1; VERIFY=1; FORCE=0; DRY=0
SSH_OPTS=(-o ConnectTimeout=8 -o ServerAliveInterval=15 -o StrictHostKeyChecking=accept-new)
UNITS="${DEPLOY_UNITS:-e111-backend.service}"      # 사용자 서비스. 여러 개면 공백 구분
HEALTH="${DEPLOY_HEALTH:-http://127.0.0.1:8000/healthz}"

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift ;; --src) SRC="$2"; shift ;; --paths) PATHS="$2"; shift ;; --dest) DEST="$2"; shift ;;
    --setup) DO_SETUP=1 ;; --model) DO_MODEL=1 ;; --units) DO_UNITS=1 ;; --no-restart) RESTART=0 ;; --no-verify) VERIFY=0 ;;
    --force) FORCE=1 ;; --dry-run) DRY=1 ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown: $1"; exit 2 ;;
  esac; shift
done
[ -n "$TARGET" ] || { echo "--target user@host 필요"; exit 2; }
log() { printf '\033[1;34m[%s] %s\033[0m\n' "$(date +%H:%M:%S)" "$*"; }
rssh() { ssh "${SSH_OPTS[@]}" "$TARGET" "$@"; }
t0=$(date +%s)

# ---- 0. 보낼 파일 ----
cd "$SRC"
EXCL=(--exclude='.git' --exclude='venv' --exclude='.venv' --exclude='node_modules' --exclude='__pycache__' \
      --exclude='*.litertlm' --exclude='*.onnx' --exclude='*.gguf' --exclude='hosts.json' --exclude='.env' --exclude='secrets*')
SEND=""; for p in $PATHS; do if [ -e "$p" ]; then SEND="$SEND $p"; else echo "  (건너뜀: $SRC/$p 없음)"; fi; done; PATHS="${SEND# }"; [ -n "$PATHS" ] || { echo "보낼 경로 없음"; exit 2; }
log "src=$SRC paths=[$PATHS] → $TARGET:$DEST"
if [ $DRY -eq 1 ]; then tar "${EXCL[@]}" -cvf /dev/null $PATHS 2>&1 | sed 's/^/  /'; exit 0; fi

# ---- 1. 접속·세션 중 확인 ----
rssh 'echo "  host=$(hostname) user=$(id -un) uptime=$(uptime -p)"' || { echo "접속 실패: $TARGET (e111 keys 로 키 등록?)"; exit 1; }
if [ $FORCE -eq 0 ]; then
  for u in $UNITS; do
    if rssh "systemctl --user is-active $u 2>/dev/null | grep -qx active"; then
      # unit(-64) 을 설치한 단말은 백엔드가 늘 active 다. "실행 중" 이 아니라 "세션이 열려 있나" 로 가른다 (!61 리뷰):
      # 브로커(common.json mqtt.host, 없으면 127.0.0.1)의 retained e111/v1/floor/state 에 session_id 가 있으면 세션 중.
      # 브로커가 없거나 retained 가 없으면 빈 값 → 진행. 단말에 mosquitto-clients 가 없어도 빈 값.
      sess="$(rssh bash -s <<'REMOTE' 2>/dev/null || true
host=$(python3 -c 'import json;print(json.load(open("/etc/e111/common.json"))["mqtt"]["host"])' 2>/dev/null || echo 127.0.0.1)
command -v mosquitto_sub >/dev/null || exit 0
timeout 4 mosquitto_sub -V 5 -h "$host" -t e111/v1/floor/state -C 1 -W 3 2>/dev/null \
  | python3 -c 'import json,sys; d=json.loads(sys.stdin.readline() or "{}"); print(d.get("session_id") or "")' 2>/dev/null
REMOTE
)"
      role="$(rssh 'python3 -c "import json,os;print(json.load(open(os.path.expanduser(\"~/.config/e111/device.json\"))).get(\"role\",\"?\"))" 2>/dev/null' || echo '?')"
      if [ -n "$sess" ]; then echo "  $u 실행 중 (role=$role), 세션 열림 session_id=$sess → 중단. 세션이 끝난 뒤 다시, 또는 --force"; exit 3
      else echo "  $u 실행 중 (role=$role), 열린 세션 없음 → 진행 (재시작은 4단계)"; fi
    fi
  done
fi

# ---- 2. 전송 (tar over ssh: rsync 없는 Windows 에서도 동작, 인터넷 불필요) ----
log "전송"
rssh "mkdir -p $DEST"
tar "${EXCL[@]}" -cf - $PATHS | rssh "tar -C $DEST -xf - && find $DEST -name '*.sh' -exec chmod +x {} + ; find $DEST -maxdepth 2 -name e111 -exec chmod +x {} +"
# 배포 표식 (무엇이 언제 들어갔는지 — 버전 대조·운용 가이드용)
# --src 가 git 저장소가 아니면(화면 앱을 빌드한 사본 등) git=none · dirty=? 로 적는다. 전에는 dirty 가 STAMP 대입의
# 마지막 $(...) 였다. 대입의 종료 코드는 마지막 명령 치환의 것이라 git status 의 128 이 pipefail 로 올라왔고,
# set -e 가 「전송」 직후 여기서 끝냈다 — 기록도 재시작도 검증도 없이 (-233)
dirty="$(git -C "$SRC" status --porcelain 2>/dev/null | wc -l | tr -d ' ')" || dirty="?"
STAMP="deployed_at=$(date '+%Y-%m-%dT%H:%M:%S%z')
from=$(whoami)@$(hostname)
src=$SRC
paths=$PATHS
git=$(git -C "$SRC" rev-parse --short HEAD 2>/dev/null || echo none) $(git -C "$SRC" rev-parse --abbrev-ref HEAD 2>/dev/null || true)
dirty=$dirty"
printf '%s\n' "$STAMP" | rssh "cat > $DEST/DEPLOYED"
echo "  $(printf '%s' "$STAMP" | head -1), git=$(printf '%s\n' "$STAMP" | sed -n 's/^git=//p')"

# ---- 3. 선택: setup / model ----
if [ $DO_SETUP -eq 1 ]; then log "setup_base.sh (sudo)"; ssh -t "${SSH_OPTS[@]}" "$TARGET" "bash $DEST/infra/scripts/setup_base.sh"; fi
if [ $DO_MODEL -eq 1 ]; then log "install_model.sh"; rssh "bash $DEST/infra/scripts/install_model.sh"; fi
if [ $DO_UNITS -eq 1 ]; then log "install_units.sh (사용자 유닛)"; rssh "bash $DEST/infra/scripts/install_units.sh"; fi

# ---- 4. 사용자 서비스 재시작 ----
if [ $RESTART -eq 1 ]; then
  for u in $UNITS; do
    if rssh "systemctl --user list-unit-files 2>/dev/null | grep -q '^$u'"; then
      rssh "systemctl --user restart $u" && echo "  재시작: $u ($(rssh "systemctl --user is-active $u" || true))"
    else echo "  유닛 없음: $u → e111 deploy N --units 또는 단말에서 bash ~/e111/infra/scripts/install_units.sh"; fi
  done
fi

# ---- 5. 검증 ----
rc=0
if [ $VERIFY -eq 1 ]; then
  log "검증"
  if rssh "[ -f $DEST/infra/version-pins.txt ]"; then
    rssh "bash $DEST/infra/scripts/version_check.sh $DEST/infra/version-pins.txt" | tail -n +4 | sed 's/^/  /' || { echo "  → 버전 고정표와 다름 (위 표)"; rc=4; }
  fi
  # 백엔드 venv 가 핀 공장(LGPIOFactory)을 잡는가 (-233). 버전 고정표는 apt 에 python3-lgpio 가 「있는가」만 본다 — venv 가 그걸
  # 「보는가」는 못 본다. 못 잡으면 백엔드는 예외 없이 버튼·다이얼·LED 없이 돈다. 스크립트가 없어서 못 봐도 실패로 친다 (rc=5)
  # 보는 자리는 --dest 와 상관없이 유닛이 쓰는 ~/e111/venv-backend · ~/e111/backend 다 (유닛 파일이 그 자리를 박아 둔다).
  # 버전 고정표도 다르면 rc 는 5 가 4 를 덮는다 — 둘 다 위에 찍힌다
  rssh "bash $DEST/infra/scripts/install_units.sh --check" | sed 's/^/  /' \
    || { echo "  → 백엔드 전제 부족 (위 줄의 명령으로 고친다. 위가 'unknown: --check' 면 단말의 infra/ 가 -233 전 판이다 → --paths 에 infra 를 넣는다)"; rc=5; }
  if rssh "command -v curl >/dev/null && curl -fsS -m 3 $HEALTH" >/dev/null 2>&1; then echo "  healthz OK ($HEALTH)"
  else echo "  healthz 응답 없음 ($HEALTH) — 백엔드 미기동이면 정상"; fi
  rssh "cat $DEST/DEPLOYED | head -1"
fi
log "완료 ($(( $(date +%s) - t0 ))초) rc=$rc"
exit $rc
