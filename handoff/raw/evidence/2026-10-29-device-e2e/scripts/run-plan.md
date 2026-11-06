> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-141 Pi 실측 순서 (사용자 허락 뒤)

0. 사용자에게: ssafy-03 의 다른 데모(node.py · demo_run.py, Gemma 를 올린 것)를 꺼도 되는지 묻고 꺼 달라고 한다.
   ssafy-01 의 브로커·진행자 node 는 그대로 둔다 (도구 Client ID 가 ssafy-01-e2e 라 안 부딪친다).
1. ssafy-03 md5 대조 (읽기): md5sum ~/ai_dev/ai/models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/{model.int8.onnx,tokens.txt} ~/ai_dev/ai/models/silero_vad.onnx
   ssafy-01 값: 0e8e550411d3589be9f0af06f1c8fec3 / 17cdd9d527315e28553153706d23c719 / d486e9c504c9034316d53a9f4e0eee2e
2. 보이는 창 A (노트북): bash scratchpad/deploy-ssafy-03.sh   ← 코드만 놓고 모델은 ~/ai_dev 링크
3. 보이는 창 A: 듣는 쪽 (ssafy-03)
   ssh -t -i ~/.ssh/id_ed25519_e111 -o IdentitiesOnly=yes ssafy-03@192.168.30.94 'cd ~/e111-e2e/repo/backend && PYTHONPATH=$HOME/e111-demo/pylib INTERP_PROFILE=pi ~/ai_dev/.venv/bin/python -u -m tools.e2e_demo.listener --name ssafy-03 --host 192.168.30.58 --out ~/e111-e2e/runs/20261030'
   "MT·TTS 준비 …s · 재생 pw-cat <USB 사운드카드 이름>" 이 찍히면 4.
4. 보이는 창 B (노트북): 말하는 쪽 (ssafy-01)
   ssh -t -i ~/.ssh/id_ed25519_e111 -o IdentitiesOnly=yes ssafy-01@192.168.30.58 'cd ~/e111-e2e/repo/backend && INTERP_PROFILE=pi ~/e111-e2e/.venv/bin/python -u -m tools.e2e_demo.speaker --name ssafy-01 --host localhost --wav ~/e111-e2e/wavs --rounds 3 --out ~/e111-e2e/runs/20261030'
   6문장 × 3회 = 발언 18개. 발언마다 소리가 끝나면 다음으로 간다 (약 4~5분).
5. 끝나면 창 A Ctrl+C. 로그 가져오기 (읽기):
   rsync ssafy-01:e111-e2e/runs/20261030/ssafy-01.jsonl, ssafy-03:e111-e2e/runs/20261030/{ssafy-03.jsonl,wav/} → evidence/2026-10-29-device-e2e/raw/
6. 노트북: cd backend && python -m tools.e2e_demo.report raw/ssafy-01.jsonl raw/ssafy-03.jsonl --out <evidence>/report
