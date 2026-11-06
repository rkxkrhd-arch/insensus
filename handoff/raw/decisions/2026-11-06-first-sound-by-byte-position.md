> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 첫 소리·재생 끝을 어떻게 재나 → 통의 바이트 위치. 장치 스레드는 시각만 찍는다

| 스토리·커밋·MR | S15P31E111-183 · 454a70c (MR 전) |
| 누가 정했나 | Claude. device/ 코드라 이정범님 리뷰로 확인을 받는다 |

## 상황

`EarOutput` 이 `Playback.first_audio_at` 을 이미 잰다. 그대로 쓰면 될 것처럼 보였다. 그런데 `_play` 는 통에 다 넣으면 돌아오고 다음 발화의 `begin()` 이 `Playback` 을 새로 만든다 (`device/audio_out.py:533`). 앞 발화의 소리가 통에 남아 있으면 그 소리가 새 기록의 `first_audio_at` 을 찍는다. 이어 말할 때 첫 소리가 실제보다 이르게 나온다. 주 지표가 좋게 틀린다.

## 고른 것

넣은 양·꺼낸 양을 세고, 그 발화의 첫 바이트·마지막 바이트 위치에 표시를 단다. `_pull` 은 위치가 지나가면 시각만 찍어 큐에 넣는다. 스레드 하나(`device-b-heard`)가 줄로 쓴다. `--log` 를 안 주면 표시도 스레드도 없다.

## 버린 것

| 안 | 버린 이유 |
|---|---|
| `first_audio_at` 그대로 | 위 상황. 이어 말하면 틀린다. 시험 `test_mark_first_waits_for_the_previous_utterance_to_leave` 가 그 값이 먼저 찍히는 것을 보인다 |
| 조각마다 Playback 을 달아 기록을 고친다 | `_chunks` 모양이 바뀐다. 동작을 안 바꾸기로 한 코드다. 다른 스토리로 고칠 일이다 |
| `_play` 에서 `ear.drain()` 으로 기다린다 | 재생 스레드가 멈춰 다음 발화 합성이 늦는다. 동작이 바뀐다 |
| 큐에 남은 양으로 시각을 계산한다 | 측정이 아니라 예측이다 |
| `_pull` 에서 바로 줄을 쓴다 | 그 스레드는 I/O 금지다 (`audio_out.py` `_pull` 주석). 늦으면 소리가 끊긴다 |

## 근거

비용: RESULT.md "로그 비용"의 `_pull` 표.

## 대가

장치로 넘긴 순간까지만 안다. 귀에 닿는 순간은 출력 버퍼만큼 뒤다. 안 쟀다.

## 다시 볼 조건

재생 큐·StopPlay 스토리가 `Playback` 을 발화별로 고칠 때. 그때 이 표시로 합칠 수 있다.
