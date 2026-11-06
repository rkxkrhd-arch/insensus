> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# MR 독립 리뷰 (변경분만)
네 작업은 MR 하나를 처음 보는 사람처럼 리뷰하는 것이다. 작성 세션의 RESULT, 티켓 기록, 결정 기록, 다른 세션 출력을 읽지 않는다. MR 본문의 주장도 믿지 말고 코드로 확인한다.

## 범위
- 프로젝트 s15-final/S15P31E111, lab.ssafy.com. `glab api --hostname lab.ssafy.com projects/s15-final%2FS15P31E111/merge_requests/<번호>` 와 `.../changes` 로 읽는다(읽기만).
- 지적은 **이 MR 이 바꾼 줄**에만 단다. 바뀌지 않은 코드의 문제는 지적하지 않는다. 다만 바뀐 줄이 옳은지 판단하려고 주변 코드를 읽는 것은 된다.
- 기준 브랜치 대비 diff 는 `git diff origin/develop...HEAD` 로 본다. 이 워크트리는 MR 브랜치 내용이다.

## 볼 것
동작이 맞는가, 엣지 케이스, 스레드·경합, 오류 처리, 보안(비밀, 공개 범위, 권한), 테스트가 이름대로 지키는가(한 줄 망가뜨려 fail 하는지 몇 곳 실제로 본다), 계약 경계(A·B 는 contract 로만), 파일 크기·책임 분리·주석 비율, 주변 코드 관습.

## 심각도
- CRITICAL: 데이터 손실, 비밀 노출, 단말이 안 뜸, 발언권이 영구히 막힘. merge 하면 안 됨
- HIGH: 정상 사용 경로에서 잘못 동작. merge 전에 고쳐야 함
- MEDIUM: 드문 조건에서 잘못 동작, 또는 곧 문제가 될 설계. 고치길 권함
- LOW: 이름, 주석, 작은 정리. 안 고쳐도 됨
CRITICAL·HIGH 는 재현 명령과 출력이 있어야 한다. 재현 못 하면 MEDIUM 이하로 낮추고 「재현 못 함」이라 적는다. 지적 수를 채우려 하지 않는다. 없으면 없다고 쓴다.

## 하지 말 것
**MR 댓글·승인·merge·push·Jira 쓰기·EC2 접속·Pi 접속·커밋을 하지 않는다.** 재현용 파일은 저장소 밖 임시 폴더에 두고 끝나면 지운다. 소스를 고치지 않는다. 비밀 값을 출력하지 않는다. 테스트는 `uv venv --python 3.13 && uv pip install -r backend/requirements-dev.txt` 뒤 돌린다.

## 결과
파일: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-review/mr<번호>.md
1. 결론 한 줄: merge 해도 되나 / 고친 뒤 / 막음
2. 지적 표: 심각도 | path:line(바뀐 줄) | 무엇이 잘못됐나 | 재현 또는 근거 | 제안
3. 확인하지 않은 것
4. 댓글 초안: 지적 하나에 댓글 하나. diff 토론용 `path`, `new_line` 을 적는다. 글투: 사용자의 기존 리뷰(!61, !62 댓글)를 먼저 읽고 맞춘다. 존댓말, 제목은 `## 결론 문장`, 팀원 MR 에는 등급 표시를 달지 않는다. 내 MR 리뷰 초안은 첫 줄에 `[HIGH]` 같은 등급을 둔다. 원어(테스트, pass/fail) 사용, 짧은 문장, 코드 미리보기와 재현 명령 포함. ①② 같은 번호 기호와 개인 도구 이름(Claude, 조율 세션 등)을 쓰지 않는다. 마지막에 요약 댓글 초안 하나.
마지막 줄은 DONE. 터미널에도 결론과 등급별 개수를 낸다.
