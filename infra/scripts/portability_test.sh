#!/usr/bin/env bash
# portability_test.sh — setup_base.sh 를 다른 OS 컨테이너에서 실제로 돌린다. infra/portability.md 표의 원본 (S15P31E111-67, N-08)
#
# 노트북에서:  bash infra/scripts/portability_test.sh [--out 폴더] [trixie bookworm noble]
#              기본 폴더는 ${TMPDIR:-/tmp}/e111-portability. 다시 돌리면 그 OS 의 기록을 덮어쓴다.
#              결과: <폴더>/summary.txt, <폴더>/<OS>/<단계>.log. 인터넷이 필요하다. OS 하나에 약 4분
#
# 한계: 컨테이너는 x86_64 다. 저장소 패키지·mosquitto·venv·백엔드만 본다. GPIO·오디오·Wi-Fi·화면은 못 본다.
# 격리: --privileged 를 안 쓴다. /proc/sys 가 읽기 전용이라 binfmt·sysctl 을 못 바꾼다. 노트북 패키지·/etc 는 그대로다.
# 되돌리기: 끝나면 컨테이너와 e111-portability:* 이미지를 지운다. 기반 이미지(debian:*, ubuntu:24.04)는 docker rmi 로 지운다.
set -uo pipefail   # 일부 단계는 실패가 정답이다. -e 없이 종료 코드를 기록하고 다음으로 간다

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${TMPDIR:-/tmp}/e111-portability"
OSES=()
while [ $# -gt 0 ]; do
  case "$1" in
    --out) OUT="$2"; shift 2 ;;
    trixie|bookworm|noble) OSES+=("$1"); shift ;;
    *) echo "모르는 인자: $1" >&2; exit 2 ;;
  esac
done
[ ${#OSES[@]} -gt 0 ] || OSES=(trixie bookworm noble)
command -v docker >/dev/null || { echo "docker 없음. 표의 컨테이너 칸은 미확인으로 둔다" >&2; exit 3; }
mkdir -p "$OUT"
SUMMARY="$OUT/summary.txt"
OS=""; C=""; DIR=""

base_image() { case "$1" in trixie) echo debian:trixie-slim ;; bookworm) echo debian:bookworm-slim ;; noble) echo ubuntu:24.04 ;; esac; }

U=ssafy-99           # 시험용 일반 사용자. 비밀번호 없음(컨테이너 안 NOPASSWD)
H="/home/$U"
LOCK_BACKEND="$H/e111/backend/requirements.lock.txt"
LOCK_GEMMA="$H/e111/infra/gemma-translator/requirements.lock.txt"
SETUP="E111_ALLOW_UNSUPPORTED=1 bash $H/setup_base.sh"
INSTALL="E111_LOCK=$LOCK_BACKEND E111_VENV=$H/e111/venv-backend $SETUP"

# 컨테이너 안에서 쓰는 함수. stage 가 부를 때마다 읽는다
read -r -d '' BOX_LIB <<'LIB'
CONFS="/etc/mosquitto/conf.d/e111.conf /etc/systemd/journald.conf.d/e111.conf /etc/NetworkManager/conf.d/e111-wifi-powersave.conf"
state() {  # 멱등 판정: setup_base.sh 가 쓰는 파일 + 설치된 패키지 + venv 패키지
  # shellcheck disable=SC2086
  sudo sha256sum $CONFS
  dpkg-query -W
  ls ~/e111/venv-backend/lib/*/site-packages
}
healthz_wait() {  # 8000 이 답할 때까지 최대 $1 초
  local i
  for i in $(seq 1 "$1"); do
    sleep 1
    python3 -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read().decode())" 2>/dev/null && return 0
  done
  return 1
}
backend_up() {  # 이 venv 로 백엔드를 띄워 /healthz 를 본다. 끌 때는 pid 로 끈다(pkill -f 는 이 셸까지 죽인다)
  local p r
  cd ~/e111/backend || return 1
  "$HOME/e111/$1/bin/python" -m main --name ssafy-99 --role moderator --lang ko </dev/null >~/backend.out 2>&1 &
  p=$!
  healthz_wait 20; r=$?
  kill "$p" 2>/dev/null; wait "$p" 2>/dev/null
  tail -5 ~/backend.out
  return $r
}
user_units() {  # 단말이 부팅 때 쓰는 길. 화면이 없어 키오스크는 뺀다. 설정 값은 시험용이다
  local r
  sudo loginctl enable-linger "$USER"; sleep 3
  export XDG_RUNTIME_DIR="/run/user/$(id -u)"
  mkdir -p ~/.config/e111
  printf '{"schema":1,"device_id":"ssafy-99","role":"moderator","lang":"ko"}\n' >~/.config/e111/device.json
  bash ~/e111/infra/scripts/install_units.sh --no-kiosk
  healthz_wait 15; r=$?
  echo "e111-backend: $(systemctl --user is-active e111-backend)"
  journalctl --user -u e111-backend -n 8 --no-pager 2>&1 | cut -c1-160
  bash ~/e111/infra/scripts/install_units.sh --remove
  sudo loginctl disable-linger "$USER"
  return $r
}
aarch64_lock() {  # 이 OS 의 Python·glibc 로 aarch64 휠을 해시 검증하며 받아 본다. 설치는 안 한다
  # --no-deps 를 주면 안 된다. python_version 표식으로 더 필요한 패키지(typing_extensions)가 안 잡힌다
  local py gm m lock d rc tags=()
  py="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  gm="$(getconf GNU_LIBC_VERSION | awk '{print $2}' | cut -d. -f2)"
  for m in $(seq 17 "$gm"); do tags+=(--platform "manylinux_2_${m}_aarch64"); done
  for lock in "$@"; do
    d="$(mktemp -d)"
    PIP_CONFIG_FILE=/dev/null ~/e111/venv-dev/bin/pip download -q --require-hashes --only-binary=:all: "${tags[@]}" \
      --platform manylinux2014_aarch64 --platform any --python-version "$py" --implementation cp \
      --abi "cp${py/./}" --abi abi3 --abi none -d "$d" -r "$lock" >"$d.out" 2>&1
    rc=$?
    echo "$lock python=$py rc=$rc wheels=$(ls "$d" | wc -l)"
    grep -E '^ +[A-Za-z0-9_.-]+(==|>=)[^ ]+ from ' "$d.out" | sed 's/ from .*//' | sort -u
    rm -rf "$d" "$d.out"
  done
}
revert() {  # infra/portability.md 「되돌리기」와 같은 명령. 인자는 1회차 요약의 「apt 설치」 목록이다
  local f
  sudo systemctl disable --now mosquitto
  # shellcheck disable=SC2086
  sudo rm -f $CONFS
  sudo rm -rf /var/log/journal
  sudo systemctl restart systemd-journald
  rm -rf ~/e111/venv-backend
  sudo apt-get purge -y -qq "$@" >/dev/null
  sudo apt-get autoremove -y -qq --purge >/dev/null
  for f in $CONFS /var/log/journal; do
    [ ! -e "$f" ] || { echo "남음: $f"; return 1; }
  done
  ! dpkg-query -W -f='${Status}' mosquitto 2>/dev/null | grep -q 'install ok installed'
}
LIB

record() { printf '%-9s %-22s %s\n' "$OS" "$1" "$2" | tee -a "$SUMMARY"; }
stage() { # stage <이름> <컨테이너 안 명령>. 일반 사용자의 로그인 셸로 돌린다(단말과 같은 PATH)
  docker exec -u "$U" -w "$H" -e HOME="$H" -e USER="$U" "$C" bash -lc ". $H/lib.sh; $2" >"$DIR/$1.log" 2>&1
  record "$1" "rc=$?"
}
cleanup() { [ -z "$C" ] || { docker rm -f "$C" >/dev/null 2>&1; docker rmi "e111-portability:$OS" >/dev/null 2>&1; }; }
trap cleanup EXIT

one_os() {
  OS="$1"; C="e111-portability-$OS"; DIR="$OUT/$OS"
  rm -rf "$DIR"; mkdir -p "$DIR"
  sed -i "/^$OS /d" "$SUMMARY" 2>/dev/null
  docker rm -f "$C" >/dev/null 2>&1

  docker build -q -t "e111-portability:$OS" --build-arg "BASE=$(base_image "$OS")" - >"$DIR/build.log" 2>&1 <<EOF || { record build "실패 → $DIR/build.log"; return; }
ARG BASE
FROM \${BASE}
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends systemd systemd-sysv libpam-systemd dbus sudo ca-certificates procps python3 >/dev/null \
 && useradd -m -s /bin/bash $U && echo '$U ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/e111 && chmod 0440 /etc/sudoers.d/e111
STOPSIGNAL SIGRTMIN+3
CMD ["/bin/sh","-c","mount -o remount,rw /sys/fs/cgroup && exec /sbin/init"]
EOF
  docker run -d --name "$C" --hostname "$C" --cgroupns=private --cap-add SYS_ADMIN \
    --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
    --tmpfs /run --tmpfs /run/lock --tmpfs /tmp "e111-portability:$OS" >/dev/null || { record run 실패; return; }
  local st="" d
  for _ in $(seq 1 30); do
    st="$(docker exec "$C" systemctl is-system-running 2>/dev/null)"
    case "$st" in running|degraded) break ;; esac
    sleep 2
  done
  record systemd "$st"

  docker exec "$C" mkdir -p "$H/e111/infra"
  docker cp -q "$ROOT/infra/scripts/setup_base.sh" "$C:$H/setup_base.sh"
  docker cp -q "$ROOT/backend" "$C:$H/e111/backend"
  for d in gemma-translator scripts systemd kiosk; do docker cp -q "$ROOT/infra/$d" "$C:$H/e111/infra/$d"; done
  printf '%s\n' "$BOX_LIB" | docker exec -i "$C" tee "$H/lib.sh" >/dev/null
  docker exec "$C" chown -R "$U:" "$H"

  # 1 x86 에서는 깃발 없이 멈춘다 (둘 다 rc=1 이 정답). 깃발이 있으면 미리보기는 rc=2
  stage check-no-flag "bash setup_base.sh --check"
  stage install-no-flag "bash setup_base.sh"
  docker exec "$C" apt-get update -qq >"$DIR/apt-update.log" 2>&1
  stage check-with-flag "$SETUP --check"

  # 2 실제 설치: 진행자, 그다음 같은 명령을 한 번 더(멱등)
  stage install-moderator "E111_ROLE=moderator $INSTALL"
  stage state-before state
  stage install-again "E111_ROLE=moderator $INSTALL"
  stage state-after state
  if cmp -s "$DIR/state-before.log" "$DIR/state-after.log"; then record idempotent-state same; else record idempotent-state DIFF; fi
  record idempotent-no-change "$(grep -c '바뀐 것 없음' "$DIR/install-again.log")"

  # 3 깔린 것이 실제로 도는가
  record selftest-in-script "$(grep -c '자가진단 통과' "$DIR/install-moderator.log")"
  stage broker-active "systemctl is-active mosquitto"
  stage journald "grep -s Storage=persistent /etc/systemd/journald.conf.d/e111.conf && journalctl --disk-usage"
  stage imports-lock "e111/venv-backend/bin/python -c \"import sys, importlib.metadata as m; import paho.mqtt.client, aiohttp, sounddevice, gpiozero; print(sys.version.split()[0], [p + '=' + m.version(p) for p in ('paho-mqtt','aiohttp','sounddevice','gpiozero')])\""
  stage lgpio-visible "e111/venv-backend/bin/python -c 'import lgpio; print(lgpio.__file__)'"
  stage backend-healthz-lock "backend_up venv-backend"
  stage venv-dev "python3 -m venv e111/venv-dev && PIP_CONFIG_FILE=/dev/null e111/venv-dev/bin/pip install -q -r e111/backend/requirements-dev.txt"
  stage backend-healthz-nohash "backend_up venv-dev"
  # Debian 일반 사용자 PATH 에는 /usr/sbin 이 없다. 없으면 mosquitto 를 직접 띄우는 시험 3개가 건너뛰어진다
  stage backend-pytest "cd e111 && PATH=\$PATH:/usr/sbin venv-dev/bin/python -m pytest backend -q -rs -p no:cacheprovider"
  record pytest-result "$(tail -1 "$DIR/backend-pytest.log" | tr -d '=')"
  stage user-units user_units

  # 4 gemma lock: x86 에서는 aarch64 해시라 실패가 정답이다. 이 OS Python 의 aarch64 휠 대조는 다음 단계다
  stage gemma-lock-x86 "E111_ROLE=moderator E111_LOCK=$LOCK_GEMMA E111_VENV=$H/e111/gemma-venv $SETUP"
  stage locks-aarch64 "aarch64_lock $LOCK_BACKEND $LOCK_GEMMA"

  # 5 참여자: 켜져 있던 브로커가 꺼져야 한다
  stage install-participant "E111_ROLE=participant $INSTALL"
  stage broker-disabled "! systemctl is-enabled mosquitto"

  # 6 되돌리기. 지울 패키지는 1회차 요약의 「apt 설치」 줄이다
  local pk; pk="$(sed 's/\x1b\[[0-9;]*m//g' "$DIR/install-moderator.log" | grep -oP -m1 'apt 설치: \K[^←]*' || true)"
  stage revert "rm -rf ~/e111/gemma-venv; revert $pk"

  # 표에 적을 버전과 후보
  docker exec "$C" bash -c '. /etc/os-release; echo "os=$PRETTY_NAME glibc=$(getconf GNU_LIBC_VERSION | cut -d" " -f2) python=$(python3 --version | cut -d" " -f2)"; for p in mosquitto libportaudio2 network-manager chromium chromium-browser labwc raspi-config python3-gpiozero python3-lgpio python3-rpi-lgpio; do printf "%-20s %s\n" "$p" "$(apt-cache policy "$p" | awk "/Candidate/{print \$2}")"; done' >"$DIR/versions.txt" 2>&1
  docker exec "$C" systemctl --failed --no-legend >"$DIR/systemd-failed.txt" 2>&1
  cleanup
}

for o in "${OSES[@]}"; do one_os "$o"; done
C=""
echo; echo "기록: $SUMMARY"
