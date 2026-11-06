#!/bin/bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-141: ssafy-03 에 듣는 쪽 코드만 놓는다 (~/e111-e2e/repo). 모델·venv 는 기존 ~/ai_dev 것을 쓴다 (링크).
# pi3-solo-wired 가 DONE 이 된 뒤에만 돌린다. 시스템 설정은 건드리지 않는다.
set -euo pipefail
WT=/home/ssafy/orca/workspaces/S15P31E111/S15P31E111-141-device-e2e-demo
H=ssafy-03@192.168.30.94
RSH="ssh -i $HOME/.ssh/id_ed25519_e111 -o IdentitiesOnly=yes"
$RSH "$H" "mkdir -p e111-e2e/repo/ai e111-e2e/runs"
echo "---- 코드: $(git -C "$WT" log --oneline -1) → $H:e111-e2e/repo"
cd "$WT"
rsync -aR --delete --exclude __pycache__ --exclude tests/ -e "$RSH" backend ai/src ai/config ai/glossary "$H:e111-e2e/repo/"
$RSH "$H" 'ln -sfn ~/ai_dev/ai/models ~/e111-e2e/repo/ai/models && ls -la ~/e111-e2e/repo/ai/'
echo "---- 끝"
