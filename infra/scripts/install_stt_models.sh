#!/usr/bin/env bash
# install_stt_models.sh — STT 모델(SenseVoice int8 + tokens, Silero VAD) 다운로드 + SHA256 검증 (S15P31E111-136)
# 목록·해시 출처: 권준선 2026-10-29 "01_모델파일목록_SHA256.md" (infra/version-pins.txt 의 #sha256:…stt 줄과 같은 값)
# 실행: bash install_stt_models.sh            다운로드(없는 것만) + 검증
#       bash install_stt_models.sh --check    검증만 (오프라인 복제본 확인용)
# idempotent: 해시가 맞는 파일은 건너뛴다. 해시가 틀리면 .bad 로 옮기고 다시 받는다.
# 저장 위치: $E111_STT_MODELS (기본 ~/e111/models/stt). asr_twopass 가 ai/ 로 옮겨지면(-94) 그 쪽이 읽는 경로와 맞춘다.
# Kiwi 사전은 여기서 받지 않는다 (pip kiwipiepy_model 0.24.0 에 포함). Zipformer 는 구성에서 제외(10/22).
set -euo pipefail
DEST="${E111_STT_MODELS:-$HOME/e111/models/stt}"
SV="sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
HF="https://huggingface.co/csukuangfj/$SV/resolve/main"
VAD_URL="https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx"
CHECK_ONLY=0; [ "${1:-}" = "--check" ] && CHECK_ONLY=1
[ "$CHECK_ONLY" = 1 ] || command -v curl >/dev/null || { echo "curl 없음 (Pi OS 에는 기본 포함. 없으면 sudo apt install curl)"; exit 1; }

# 상대경로|URL|SHA256|크기(바이트)
FILES=(
  "$SV/model.int8.onnx|$HF/model.int8.onnx|c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51|239233841"
  "$SV/tokens.txt|$HF/tokens.txt|f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc|315894"
  "silero_vad.onnx|$VAD_URL|9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6|643854"
)
# 라이선스 표시용(해시 검증 없음, 없어도 실패 아님)
EXTRAS=("$SV/README.md|$HF/README.md" "$SV/LICENSE|$HF/LICENSE")

sha_of() { sha256sum "$1" | cut -d' ' -f1; }
ok=0; bad=0
for spec in "${FILES[@]}"; do
  IFS='|' read -r rel url sha size <<<"$spec"
  f="$DEST/$rel"
  if [ -f "$f" ] && [ "$(sha_of "$f")" = "$sha" ]; then echo "✔ $rel"; ok=$((ok+1)); continue; fi
  if [ "$CHECK_ONLY" = 1 ]; then echo "✘ $rel: 없거나 해시 불일치"; bad=$((bad+1)); continue; fi
  if [ -f "$f" ]; then echo "해시 불일치 → $f.bad 로 옮기고 다시 받음"; mv -f "$f" "$f.bad"; fi
  mkdir -p "$(dirname "$f")"
  echo "다운로드: $rel ($((size/1024/1024))MB)"
  curl -fL --retry 3 --progress-bar -o "$f.part" "$url"
  if [ "$(sha_of "$f.part")" = "$sha" ]; then mv -f "$f.part" "$f"; echo "✔ $rel (검증됨)"; ok=$((ok+1))
  else echo "✘ $rel: 받은 파일 해시가 다르다 (출처가 바뀌었거나 전송 오류). $f.part 남김"; bad=$((bad+1)); fi
done
if [ "$CHECK_ONLY" = 0 ]; then
  for spec in "${EXTRAS[@]}"; do
    IFS='|' read -r rel url <<<"$spec"; f="$DEST/$rel"
    [ -f "$f" ] || curl -fsL --retry 2 -o "$f" "$url" || echo "(선택) $rel 못 받음 — 건너뜀"
  done
fi
echo "결과: 검증 통과 $ok / 실패 $bad → $DEST"
[ "$bad" = 0 ]
