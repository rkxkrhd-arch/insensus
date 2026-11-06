> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-03 -157 재측정의 「끝 소리」와 점심 무인 실행의 대안 → pw-cat 끝을 계산, USB 없으면 off, ssafy-01 없으면 한 대(B안)

| 스토리·커밋·MR | S15P31E111-157 · `0c1c294` (be-test/S15P31E111-157-e2e-remeasure-quickmt, push 전) · MR 없음 |
| 누가 정했나 | Claude 워크트리 세션이 추천안으로 정함 (속도 모드). 상해 확인 전 |

## 상황
- AC 가 「말 끝 → 첫 소리·끝 소리」를 -141 과 나란히 적으라고 한다. -141 도구에는 첫 소리(total_ntp)만 있었다.
- 11/03 오전 ssafy-03 에 USB 사운드카드가 없다 (`/proc/asound/cards` 에 vc4-hdmi 둘, 기본 출력 Dummy Output). ssafy-01·02 는 ping 이 안 간다.
- 점심 실측은 사람 없이 조율 세션이 보이는 창으로 돌린다. 막혔을 때 무엇을 할지 미리 정해야 한다.
- ssafy-03 의 quickmt 모델은 AI 팀 시험 폴더(~/kjs-tts-test)에만 있다.

## 고른 것
1. 끝 소리 = pw-cat 이 끝난 때. play_done 의 out_start_ms · out_lead_s · audio_s · out_extra_ms 로 거꾸로 푼다 (report.py total_end).
2. USB 사운드카드가 없으면 listener `--play off`. 첫 소리까지는 재고 끝 소리는 비운다.
3. ssafy-01 이 없으면 B안: ssafy-03 한 대에서 말하기·듣기, 사용자 권한 브로커 127.0.0.1:18830, 말하는 쪽 이름 ssafy-03-spk.
4. quickmt 는 ~/e111-e2e/models 로 복사(360MB)하고 diff -rq·sha256 로 대조. 나머지 모델은 ~/ai_dev 로 링크.
5. 말하는 쪽도 develop(+이 스토리 커밋) 그대로 배치한다. -141 코드로 묶어 두지 않는다.

## 버린 것
- play_done 줄 시각을 끝 소리로: 그 줄은 WAV 저장·소리 길이 계산 뒤라 -141 로그에서 12~30ms 늦었다.
- USB 없을 때 pw-cat → Dummy Output: 돌아가는지 시험하지 않았고, 장치 지연이 -141 과 다르다.
- ssafy-02 를 말하는 쪽으로 새로 깔기: 무인으로 pip·모델 받기를 해야 하고 남이 쓰는 단말일 수 있다.
- 노트북을 말하는 쪽으로: STT 속도가 Pi 와 달라 stt·total 이 섞인다. WSL2 로 브로커를 열기도 어렵다.
- kjs-tts-test 로 링크만: AI 팀이 폴더를 옮기면 실측 중에 깨진다.
- 말하는 쪽을 d2fc0d7 에 고정: STT 를 -141 과 같게 묶을 수 있지만, 이 스토리는 "지금 기본값"을 잰다.

## 근거
- -141 원본 로그 18개: play_done 줄 − 계산한 pw-cat 끝 = 중앙 15.75ms (12.0~29.8). 다시 계산한 -141 total_end 중앙 14217ms (12048~17683).
- ssafy-03 읽기 출력: scratchpad s157/pi03-read-*.txt, preflight-1103-0955.txt (조율 세션 1407f68b… scratchpad).
- 말하는 쪽은 done 을 받은 뒤 다음 WAV 를 넣는다 (speaker.py main) → B안에서 STT 와 MT·TTS 가 겹치는 것은 꼬리 무음뿐 (의견).
- -141 이후 STT 쪽 변경: vad_max_speech_s 8→15 (!71), spacing.py, glossary +38줄.

## 다시 볼 조건
- USB 사운드카드를 꽂고 A안으로 다시 재면 2·3 은 필요 없다.
- B안 결과의 listen(받음 → 첫 소리)이 A안과 크게 다르면 한 대 실측을 쓰지 않는다.
- quickmt 공식 배포처(models.yaml source: url)가 생기면 4 를 그것으로 바꾼다.
