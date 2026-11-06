> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 발화 원문을 로그에 남기는 범위 → 기본은 글자 수와 키만. `--log-text` 일 때만 원문

| 스토리·커밋·MR | S15P31E111-183 · 4d1b381, 4d1e9ac, 4996aae (MR 전) |
| 누가 정했나 | 지시문(상해)이 기본을 정했다. 자리별 적용은 Claude. 리뷰에서 뒤집을 수 있다 |

## 상황

원문이 이미 사람용 줄로 나가고 있었다. `보냄 #N: 원문` (`control/node.py:298`), `재생 [...]: … 원문` (`device/device_b.py:688`). 운반기가 journald 를 EC2 까지 나른다 (`infra/monitoring/pi/e111-logship`). 계측 줄만 가리면 "기본은 글자 수만" 이 거짓이 된다.

## 고른 것

| 자리 | 기본 | `--log-text` |
|---|---|---|
| 계측 줄 `text` · `clause` | `chars` | `chars` + 원문 |
| 진짜 B 판 사람용 줄 | 글자 수 | 원문 |
| 화면 앱 `client.log` | 번호·단말만. 백엔드도 허용한 칸만 적는다 | 같다 |
| 가짜 B 판 사람용 줄 | 원문 | 원문 |
| `tools/e2e_demo` | 원문 | 원문 |

막는 자리를 `EventLog.event` 한 곳에 뒀다. 부르는 쪽이 저마다 가리면 한 곳만 빠져도 샌다. 화면 앱 쪽은 백엔드가 허용 목록으로 한 번 더 막는다.

## 버린 것

| 안 | 버린 이유 |
|---|---|
| 계측 줄만 가린다 | 사람용 줄로 같은 원문이 EC2 까지 간다 |
| 해시를 남긴다 | 문장 공간이 좁아 사전 공격에 뚫린다. 쓸 데도 없다. 같은 발화는 utt 로 잇는다 |
| 가짜 B 판도 가린다 | 키보드로 친 시험 문장이다. `verify-e111` 과 `test_node_broker` 가 그 줄을 본다 |
| 예외 추적도 없앤다 | 디버깅을 잃는다. 엔진 예외 메시지에 원문이 드는 자리를 찾았더니 없다 (`grep raise.*text ai/src/interp`). 대신 계측 줄에는 예외 종류만 쓴다 |

## 근거

- `test_the_text_is_only_a_length_by_default`, `test_the_human_play_line_has_no_text_by_default`, `test_client_log_keeps_only_known_fields_so_the_text_cannot_slip_in`.
- 실제 회차 원문 검색: RESULT.md "개인정보".

## 대가

이정범님이 진짜 B 판 로그에서 원문을 못 본다. 받아 적기·번역을 볼 때는 `--log-text` 를 켠다. 리뷰에서 확인을 받는다.

## 다시 볼 조건

품질 평가를 현장 회차로 할 때. 운용 가이드의 로그 내보내기(9장)가 정해질 때. `ai/` 의 `asr_segment` 줄은 원문이 있다. 단말에서 `setup_logging` 을 부르게 되면 다시 본다.
