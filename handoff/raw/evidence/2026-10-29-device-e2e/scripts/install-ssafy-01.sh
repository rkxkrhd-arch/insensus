#!/bin/bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-141: ssafy-01 에 STT 환경을 깐다 — 코드 · venv · SenseVoice 모델 · 입력 WAV 6개
# 브로커(mosquitto)와 진행자 node 는 건드리지 않는다. apt·sudo 를 쓰지 않는다. 다 ~/e111-e2e 아래다.
set -euo pipefail
WT=/home/ssafy/orca/workspaces/S15P31E111/S15P31E111-141-device-e2e-demo
WAVS=/tmp/claude-1000/-home-ssafy-orca-workspaces-S15P31E111-S15P31E111-141-device-e2e-demo/ab655a49-3ab2-4f22-8df3-69e23bac2b97/scratchpad/wavs-141
H=ssafy-01@192.168.30.58
RSH="ssh -i $HOME/.ssh/id_ed25519_e111 -o IdentitiesOnly=yes"

$RSH "$H" "mkdir -p e111-e2e/repo e111-e2e/wavs"

echo "---- 1. 코드: 워크트리 $(git -C "$WT" log --oneline -1) → $H:e111-e2e/repo"
cd "$WT"
rsync -aR --delete --exclude __pycache__ --exclude tests/ -e "$RSH" backend ai/src ai/config ai/glossary "$H:e111-e2e/repo/"

echo "---- 2. 입력 WAV 6개 + sentences.tsv → $H:e111-e2e/wavs"
rsync -a -e "$RSH" "$WAVS/" "$H:e111-e2e/wavs/"

echo "---- 3. venv + 패키지 (ssafy-03 ~/ai_dev/.venv 와 같은 판)"
$RSH "$H" 'set -e; cd ~/e111-e2e; [ -x .venv/bin/python ] || python3 -m venv .venv
  .venv/bin/pip install -q --disable-pip-version-check sherpa-onnx==2.0.0 numpy==2.5.4 soundfile==0.14.0 pyyaml==6.0.3 kiwipiepy==0.24.1 paho-mqtt==2.1.0
  .venv/bin/pip list 2>/dev/null | grep -iE "^(sherpa|numpy|soundfile|pyyaml|kiwi|paho)"'

echo "---- 4. 모델: HF·GitHub 에서 받고 HF sha256 로 확인"
$RSH "$H" 'set -e; M=~/e111-e2e/repo/ai/models; D=$M/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17; mkdir -p $D
  for f in model.int8.onnx tokens.txt LICENSE README.md; do
    [ -s $D/$f ] || curl -fsSL -o $D/$f https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/$f
  done
  [ -s $M/silero_vad.onnx ] || curl -fsSL -o $M/silero_vad.onnx https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx
  cd $D && echo "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51  model.int8.onnx" | sha256sum -c
  ls -la $D $M/silero_vad.onnx; md5sum $D/model.int8.onnx $D/tokens.txt $M/silero_vad.onnx'
echo "---- 끝"
