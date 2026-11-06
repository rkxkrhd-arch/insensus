> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-186
- 관련: S15P31E111-178(백엔드, 번역문을 `utterance.translated`로 따로 보냄, `d6f93ad`)
- Base 브랜치: `develop`

## 배경

- 수신 화면이 원문과 번역문을 함께 보여 줘서 글씨가 작았음. 팀장 의견에 따라 원문을 빼고 번역문만 크게 보여 주기로 함.
- 진행자가 남의 발언을 듣는(수신) 중에는 대기열 화면이 가려져, 발언 요청이 몇 건 쌓였는지 알 수 없었음.
- 백엔드가 S15P31E111-178부터 원문(`utterance`)과 번역문(`utterance.translated`)을 **따로** 보내기 시작해, 화면이 이 형식을 받아야 함.

## 작업 내용 — 백엔드 코드는 건드리지 않음 (커밋 4개)

1. (`fdf2d09`) 수신 화면에서 원문을 빼고 한 줄만 크게(44px) 보여 줌
2. (`541f992`) 진행자 수신 화면에 발언 요청 수 버튼 → 대기열 화면 왕복
   - 수신 화면 아래 가운데에 둥근 버튼. 숫자는 대기열 길이이고, 0건이면 회색 「0」, 1건 이상이면 노란 바탕
   - 누르면 대기열 화면(승인·회수)으로 감. 발언 중인 참여자 이름(「● ssafy-02 :arrow_forward:」)을 누르면 그 수신 화면으로 돌아감
   - 발언자가 바뀌거나(`turn` 변경, `backend/control/floor.py:231`) 발언이 끝나면 자동으로 복귀
   - 대기열 화면의 발언자 표시를 「발언자 버튼 + 발언권 회수」 한 줄로 줄임. 남의 침묵 시간은 백엔드가 보내지 않아(본인 발언일 때만 옴) 값이 없으면 표시하지 않음
3. (`94d5842`) 번역문을 `utterance.translated` 메시지로 받아 채움 (팀장 검토안 그대로)
   - `protocol.ts`: `utterance.willTranslate`, `utterance.translated {seq, translated, done, stopped}`
   - `sessionStore.tsx`: 지금 보이는 줄(`seq`)의 번역만 받아 덮어씀(지금까지 옮긴 전부가 옴). 다른 줄의 늦은 번역은 버림
   - 수신 화면에 보이는 글

     | 받은 상태 | 화면 |
     |-------|----|
     | `willTranslate=false` (같은 언어·자기 발화) | 원문 |
     | 번역 오는 중 | 「번역 준비 중」 → 번역문 |
     | 번역문 있음 + `stopped=true` | 번역문 끝에 작은 「(번역 중단됨)」 |
     | 번역문 없음 + `stopped=true` | 「번역 중단됨」 |
     | 번역문 없음 + `stopped=false` | 「번역 못 함」 |

4. (`cb1d5df`) V2 화면 제거 — V1만 쓰기로 함 (`src/v2/`, `main-v2.tsx`, `v2.html`, `vite.config.ts`의 V2 빌드 설정, README의 V2 안내)

## 완료 조건 (AC)

- [x] 수신 화면에 원문 줄이 따로 없고, 한 줄이 큰 글씨로 보인다
- [x] `willTranslate`와 번역 메시지 상태대로 위 표의 글이 보인다
- [x] 진행자 수신 화면의 요청 수 버튼 → 대기열 → 재참여, 발언자가 바뀌면 자동 복귀
- [x] 최신 develop(`66fe017`)과 충돌 없음. 병합 결과로 CI와 같은 명령을 돌려 `frontend-build`(npm ci → lint → build)와 `test-backend`(1294건 통과, 17건 건너뜀) 모두 통과
- [x] 실제 상태 처리 코드에 백엔드 메시지 순서(정상·중간 잘림·첫 구 전 잘림·번역기 없음·같은 언어)를 넣어 위 표대로 나오는 것을 확인
- [ ] 실기 확인 — 아래 참고

## :warning: 실기 확인 부탁 (팀장님)

목 모델이 1초 간격으로 내는 세 문장 중 마지막 문장의 번역 `[en] 혹시 다친 사람 있습니까?`가 영어 참여자 화면(:8001)에 뜨는지 봐 주세요.

## 알려진 한계 (이번 MR에서 안 고침)

- **여러 문장:** 수신 화면은 「지금 줄 하나」만 들고 있습니다. 앞 문장 번역(0.2\~0.5초)이 끝나기 전에 다음 문장 원문이 오면 앞 문장 번역이 화면에 남지 않습니다. seq별로 여러 줄을 들고 있는 방식은 Jira 186 범위 4로 남겼습니다.
- **V1 수신 화면 높이:** 글이 들어갈 높이가 약 57px인데 글씨가 44px라 두 번째 줄부터 잘립니다.
- **V1 대기열 화면:** 머리줄이 두 줄로 접혀 대기열 목록 공간이 좁습니다. 이번 변경 전부터 있던 문제입니다.

## 리뷰 포인트

- 파이프라인에서 `test-backend`가 실패하면 이 MR 때문이 아니라, 타이밍에 따라 가끔 실패하는 백엔드 시험(`backend/device/tests/test_device_b.py:1078`) 때문입니다. 재시도하면 됩니다. 원인과 고치는 방법은 백엔드 팀에 따로 전달했습니다.
- `strings.ts`의 `hostSpeakingLine`은 이제 쓰이지 않지만 S15P31E111-185와 충돌을 줄이려고 남겨 뒀습니다. 185는 이 MR이 병합된 뒤 develop 위로 다시 맞춥니다(V2 수정분 제거 포함).