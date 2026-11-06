---
name: project-assets-skill
description: "포트폴리오"는 프로젝트 자산화 6문서(정직상한·경험카드 SGPIAR·용어-장면·기술결정·학습카드·미해결)를 뜻하고, 스킬 project-assets로 만든다
metadata:
  type: project
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

사용자가 말하는 "그 포트폴리오"는 `~/1557591/job/프로젝트-자산화-프롬프트.md`(2026-10-01)의 6문서다. 2026-10-22에 이것을 스킬 `~/.claude/skills/project-assets/`로 옮겼다(SKILL.md, scripts/evidence.sh, references/formats.md, references/e111-evidence.md). 같은 날 사용자 요청으로 회사 제출용 PDF 절차(CI 색·로고, 쪽 구성, 검수)도 `references/portfolio-pdf.md`와 `scripts/qa_portfolio.py`로 넣었다. 이것은 다른 사람·다른 컴퓨터용이고, 사용자 환경에서는 `~/1557591/.claude/skills/jaso-portfolio/`(레퍼런스 HTML 보유)를 우선 쓴다. 공유용 합본 MD는 `C:\Users\SSAFY\Downloads\프로젝트-자산화-스킬_1022.md`(회사명·개인 경로 제거). 출력 폴더는 `~/1557591/job/projects/<저장소>/`, 정직 상한 정본은 `~/1557591/자기소개서/_정직상한/`(jaso-verify F5가 읽음, 합칠지는 사용자에게 묻는다). 회사 제출용 PDF는 별도 스킬 jaso-portfolio가 맡는다.

**Why:** 프로젝트가 끝나면 수치 조건·귀속·시점이 기억에서 틀어진다. E111은 진행 중이라 10/22 기준 증거 목록을 먼저 적어 두었다(리뷰로 한 일은 커밋에 안 남으므로 MR 코멘트·재현 스크립트도 근거로 적는다).

**How to apply:** E111 자산화 요청이 오면 `references/e111-evidence.md`부터 읽고 기준일을 갱신한다. 임시 폴더의 측정 원본(`scratchpad/mqtt-bench/result-pi2.txt`)은 저장소로 옮기라고 권한다. 수치는 쓰기 전에 원본에서 다시 확인한다. [[project-offline-interpreter]] [[feedback-output-format]]
