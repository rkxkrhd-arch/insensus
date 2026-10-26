#!/usr/bin/env bash
# install_model.sh — Gemma 4 E2B (.litertlm, CPU 범용 빌드) 다운로드 + litert-lm import
# 실행: bash install_model.sh   (setup_base.sh 이후, 인터넷 연결 상태에서. 오프라인 복제는 ~/.litert-lm/models 복사 + SHA256 검증)
# idempotent: 이미 import 되어 있으면 아무것도 안 함.
# 저장 위치: ~/.litert-lm/models/<MODEL_NAME>  (+ HF 캐시 ~/.cache/huggingface, 각 ~2.5GB)
set -euo pipefail
E111_VENV="${E111_VENV:-$HOME/e111/gemma-translator/venv}"
VENV="$E111_VENV"
HF_REPO="litert-community/gemma-4-E2B-it-litert-lm"
MODEL_FILE="gemma-4-E2B-it.litertlm"
MODEL_NAME="${MODEL_NAME:-gemma4-e2b}"   # gemma-translator 와 동일한 ID 유지
REQUIRED_GB=6

[ -x "$VENV/bin/litert-lm" ] || { echo "litert-lm 없음. 먼저 setup_base.sh"; exit 1; }
LL="$VENV/bin/litert-lm"

if "$LL" list 2>/dev/null | awk -v m="$MODEL_NAME" '$1==m{f=1} END{exit !f}'; then
  echo "✔ '$MODEL_NAME' 이미 import 됨:"; "$LL" list; exit 0
fi

avail="$(df -Pk "$HOME" | awk 'NR==2{print int($4/1024/1024)}')"
[ "$avail" -ge "$REQUIRED_GB" ] || { echo "디스크 부족: ${avail}GB < ${REQUIRED_GB}GB"; exit 1; }

echo "다운로드+import: $HF_REPO / $MODEL_FILE → '$MODEL_NAME' (약 2.5GB, 수 분 소요)"
# HF 토큰이 필요하면(gated) 환경변수 HUGGING_FACE_HUB_TOKEN 설정 후 재실행. 2026-10-19 기준 3호기는 토큰 없이 성공(추정).
# 교육장 네트워크에서 hf-xet 전송이 0B로 멈춤(-42 실측) → XET 끔
HF_HUB_DISABLE_XET=1 "$LL" import --from-huggingface-repo "$HF_REPO" "$MODEL_FILE" "$MODEL_NAME"
"$LL" list
echo "✔ 완료. HF 캐시(~/.cache/huggingface, ~2.5GB)는 공간 아끼려면 지워도 됨 — 삭제는 수동으로."
