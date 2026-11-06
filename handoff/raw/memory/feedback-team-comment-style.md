---
name: feedback-team-comment-style
description: "팀 MR 댓글·리뷰는 개발자 원어(테스트·fail·stdout·traceback), 번호 기호·코드블록 표·개인 도구 이름 없이; 길면 지적마다 댓글 나눔, ##/### 와 코드 미리보기 OK, '확인 못 한 것' 빼기"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-11-06T08:20:21.552Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

팀원이 읽는 MR 댓글·리뷰·Jira 글은 개발자가 실제로 말하는 대로 쓴다.

- 용어는 원어: 테스트(시험 X), pass/fail(빨갛다·초록 X), stdout/stderr(표준 출력 X), traceback(추적 X), 커밋·브랜치(판 X), config, exception, watchdog, backoff, retry, flaky, conflict, fixture.
- 번호 기호(①②③)·과한 굵은 소제목·⚠️·코드 블록으로 만든 표를 쓰지 않는다. 리뷰 포인트는 내용으로 부르고, 근거는 링크로 단다. 표는 작업 기록처럼 진짜 표일 때만.
- 개인 도구(verify-e111, pstack)와 실행 번호(RUN 20261029-…)는 쓰지 않는다. "로컬에서 단말 3대로 돌려 봤다"처럼 쓴다.
- 결론 먼저, 짧게. 길이는 기존 AI 초안의 절반 이하.
- (10/29 오후 추가) 리뷰는 길면 댓글 여러 개로 나눈다. 지적 하나 = 댓글 하나(가능하면 그 코드 줄에 단 diff 토론). `##`·`###` 제목은 써도 된다. 코드는 permalink 와 짧은 코드 블록 미리보기를 넉넉히 붙여 이해를 돕는다. "확인 못 한 것" 절은 리뷰 댓글에 넣지 않는다(사용자에게 하는 보고에만).

- (11/06 추가) 팀원 MR 리뷰는 **존댓말**이다. 요약은 「정범님, `커밋` 봤습니다. 새로 막을 것은 없어서 approve 합니다」로 시작한다. 지적 댓글 제목은 `## 결론 문장`이고 `[MEDIUM]` 같은 등급 표시를 달지 않는다(등급은 내 MR 독립 리뷰의 보고용). 제안은 「~해 주시면 좋겠습니다」, 안 고쳐도 되면 그렇게 쓴다. 참고 원문: !61, !62 댓글. 11/06 !92 에 「~다」 체와 등급 표시로 올렸다가 "내 말투가 아니다"라고 다시 쓰게 했다.

**Why:** 2026-10-29 사용자가 정범의 AI식 리뷰("시험 둘이 빨갰습니다")를 보고 "빨간색? 실패했다는 것?"이라 되물었고, 우리 답글도 "AI 티 많이 남, ①~④ 쓰지 말고 링크나 그냥 작성, 시험? 테스트 말함? 한글번역 티 안 나게 그냥 원어 쓰라"고 다섯 댓글을 다시 쓰게 했다.

**How to apply:** 올리기 전에 `시험|①|빨갰|표준 출력|추적|verify-e111|RUN ` 을 grep 해서 0 인지 본다. 사용자에게 하는 답(카파시식)과는 별개로, 팀원용 글에만 적용. [[feedback-mr-reply-split]] [[feedback-output-format]]
