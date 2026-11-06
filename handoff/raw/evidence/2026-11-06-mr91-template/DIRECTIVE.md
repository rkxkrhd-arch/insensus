> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# !91 MR 템플릿 조사 지시 (2026-11-06)

## 사용자 질문

> 91번 MR 보는데 우리 내용 템플릿 올려두지 않았나. 왜 그걸 안 쓰고 있는거지 승현님은?

!91 은 이승현(`ynmeea`)의 `fe-feature/S15P31E111-186-translated-only` 다. 사람을 탓할 근거를 찾는 일이 아니다. **왜 템플릿이 안 쓰였는지 원인을 사실로 가린다.** 추측은 추측이라고 쓴다.

## 확인할 것

1. **템플릿이 정말 있나.** origin/develop 의 `.gitlab/merge_request_templates/`. 파일 이름, 내용, 처음 들어온 커밋·날짜·작성자, MR. main 에도 있나. 팀 규칙 문서(`CLAUDE.md`, `.claude/skills/e111-workflow/`, `.claude/rules/`)에 템플릿을 쓰라고 어디에 적혀 있나.
2. **!91 은 실제로 어떤가.** 본문과 템플릿을 절마다 대조한다. 정말 안 쓴 것인지, 일부만 쓴 것인지, 절 이름만 다른지. 브랜치 기준 커밋에 템플릿이 있었나.
3. **이승현의 다른 MR 은 어떤가.** 최근 MR 전부 (!84, -180, -164, -165 등). 템플릿을 쓴 것과 안 쓴 것, 시점별로 표로. 이번만 그런지 계속 그런지.
4. **다른 팀원은 어떤가.** 이정범(`ljb8512`), 권준선, 차서영, 김상해(`dev.pelikan`)의 최근 MR 몇 건. FE 만의 문제인지.
5. **왜 적용이 안 됐나.**
   - GitLab 프로젝트 설정의 기본 MR 설명 (`merge_requests_template`). API 로 읽히면 본다.
   - `Default.md` 가 GitLab 웹 화면에서 자동 적용되는 조건을 공식 문서로 확인한다. API·`glab`·push 옵션으로 만들 때도 적용되는지 확인하고 URL 을 적는다.
   - 팀의 MR 만드는 도구가 어디에 있나. `open-mr.sh` 가 **저장소 안에 있는지 사용자 개인 폴더에만 있는지** 확인한다. 개인 폴더에만 있으면 팀원은 못 쓴다.
   - `.claude/hooks`, CI, `check.sh` 중 템플릿 사용을 검사하는 것이 있나.
   - !91 생성 방식의 단서: 시스템 노트, 본문 모양. 단서가 없으면 「모른다」 고 쓴다.
6. **고치는 방법.** 작은 순서로 2~3개. 예: 팀원이 쓸 수 있는 도구 위치, CI 검사 잡. 고치지는 않는다. 추천 하나를 고른다.

## 하지 말 것

코드 수정, 커밋, push, MR 댓글, 승인, merge, Jira 쓰기, Pi·EC2 접속. 이승현에게 메시지를 보내는 것. GitLab 은 읽기 호출만 한다.
`glab api --hostname lab.ssafy.com "projects/s15-final%2FS15P31E111/..."`

## 산출물

`~/1557591/job/projects/S15P31E111/evidence/2026-11-06-mr91-template/RESULT.md`. 맨 끝 줄은 `DONE`.

1. 결론 (3줄 이내): 왜 안 쓰였나.
2. 근거 표: MR, 작성자, 생성일, 템플릿 사용 여부, 근거.
3. !91 과 템플릿 대조.
4. 원인: 확인한 것과 모르는 것을 나눈다.
5. 고치는 방법과 추천.
6. 이승현에게 보낼 답글 초안: 「왜 생기는지 / 어떻게 해결하는지 / 요청 사항」 세 부분, 다섯 줄 이내. 탓하지 않는 글투. 원어(MR, 템플릿) 사용. 개인 도구 이름을 쓰지 않는다. 사용자가 확인한 뒤 내보내므로 게시하지 않는다.
7. 확인하지 않은 것.

주장마다 `path:line`, 커밋, MR 번호, URL 중 하나를 붙인다. 다른 사람에 대해 대명사를 쓰지 않는다.
