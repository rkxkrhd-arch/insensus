> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 ssafy-01 SenseVoice 모델 → ssafy-03 에서 rsync 하지 않고 HF 에서 직접 받아 sha256 으로 확인. ssafy-03 md5 대조는 pi3-solo-wired DONE 뒤

| 스토리·커밋·MR | S15P31E111-141 · 설치 스크립트 scratchpad/install-ssafy-01.sh (저장소 밖) |
| 누가 정했나 | -141 작업 세션 (조율 세션 지시 "rsync -L 후 md5" 와 다르게 함). 상해 확인 전 |

## 상황
조율 세션 지시는 ssafy-03 → 노트북 → ssafy-01 rsync -L 와 md5 확인. 그 시각 ssafy-03 에서는 pi3-solo-wired 가 지연을 재고 있었다. 노트북에는 모델 사본이 없었다.

## 고른 것
ssafy-01 이 HF(csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17)와 GitHub(silero_vad.onnx)에서 직접 받는다. model.int8.onnx 는 HF lfs sha256 c71f0ce0… 로 확인. ssafy-03 파일과의 md5 대조는 그쪽 측정이 끝난 뒤.

## 버린 것
- 지시대로 rsync -L → 229MB 가 ssafy-03 의 Wi-Fi·sshd 암호화 CPU 를 지나간다. 남의 지연 측정 숫자를 흔든다.

## 근거
HF API tree: model.int8.onnx 239233841 B, sha256 c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51. ssafy-03 ls: 같은 크기. ssafy-01 sha256sum -c OK (17:57). ssafy-01 md5 0e8e550411d3589be9f0af06f1c8fec3.

## 다시 볼 조건
ssafy-03 md5 가 다르게 나올 때.

## 뒤 확인 (10/30 09:5x)
ssafy-03 md5 셋(model.int8.onnx 0e8e5504…, tokens.txt 17cdd9d5…, silero_vad.onnx d486e9c5…)이 ssafy-01 과 같다.
