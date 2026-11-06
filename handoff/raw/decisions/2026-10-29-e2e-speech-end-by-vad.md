> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 기기 간 데모의 "말 끝" → STT 와 같은 Silero VAD 로 정한다. 에너지 기준은 대조용으로 남긴다

| 스토리·커밋·MR | S15P31E111-141 · `e45d319` · 브랜치 `be-test/S15P31E111-141-device-e2e-demo` · MR 아직 |
| 누가 정했나 | -141 작업 세션 추천안 (속도 모드). 상해 확인 전 |

## 상황
주 지표 "말 끝 → 첫 소리"의 시작점이다. WAV 를 마이크처럼 넣으므로 말이 끝나는 자리를 WAV 에서 미리 정해야 한다. 처음에는 조율 세션 audio_stats.py 기준(10ms 창이 최대보다 30dB 안쪽이면 말소리)을 썼다.

## 고른 것
STT 래퍼가 쓰는 Silero VAD(같은 모델 파일, 설정 asr.sensevoice.vad_threshold 0.35 등)로 WAV 를 한 번 돌려 마지막 말소리 끝을 말 끝으로 한다. speech_end 줄 extra 에 end_by·vad_end_s·energy_end_s 를 다 남긴다. VAD 를 못 쓰는 mock 에서만 에너지 기준.

## 버린 것
- 에너지 30dB 기준만 → FLEURS 는 바닥 잡음이 커서 말 끝이 파일 끝으로 밀린다. 그러면 지표가 짧게 나온다.
- 바닥 잡음 + N dB 기준 → 파일마다 N 이 달라 보였다(ko05 는 경계에 걸림). 고른 근거를 대기 어렵다.
- 사람이 손으로 표시 → 6문장이라 가능하지만 다시 돌릴 때 재현이 안 된다.

## 근거
fleurs-ko04: 7.02초 중 6.97초가 말소리로 잡힘, 끝 1초가 최대보다 24~26dB 낮을 뿐 (scratchpad wavs-141, audio_span.frame_db). ko01 은 끝 0.7초가 −30~−33dB.

## 다시 볼 조건
VAD 끝과 에너지 끝이 크게 다른 문장이 Pi 실측에서 나올 때. 진짜 마이크로 잴 때(그때는 B 의 speech_end 를 쓴다).
