> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 노트북 검증 스킬 verify-e111 → 개인 스킬로 (팀 Jira·저장소 밖)

| 스토리·커밋·MR | 없음 (개인 도구). 위치 `~/.claude/skills/verify-e111/` |
| 누가 정했나 | 상해 |

## 상황
pstack 안내서가 "검증 스킬이 가장 크게 돌려준다"며 프로젝트 저장소(`.claude/skills/verify-<app>/`)에 커밋하라고 권한다. 조율 세션은 처음에 팀 Jira 스토리 + 워크트리 + MR 로 만들자고 했다.

## 고른 것
개인 스킬로 만든다. 팀 Jira 에 넣지 않고 팀 저장소에 쓰지 않는다. 증거는 개인 evidence/ 에 남는다(개인 저장소 자동 저장).

## 버린 것
- 팀 스토리·MR: pstack 은 상해 개인 설치라 팀원이 쓰지 않는 도구가 팀 스프린트와 점수에 섞인다.
- 만들지 않기: MR 마다 하는 확인과 Pi 전 확인을 계속 손으로 해야 한다.

## 근거
- 상해: "그 스토리는 팀의 스토리만 들어가야 하지. 개인적으로 쓰는 스킬을 팀의 Jira 에 넣는게 맞는지 모르겠음"
- 증명: 노트북에서 기능 5개 모두 돌림(RUN 20261029-100539), 문서대로 끝까지 한 번 더(RUN 20261029-101143). 팀 저장소 바뀐 파일 0.

## 다시 볼 조건
팀원(정범·정민)이 같은 방법으로 돌리고 싶어 하면, 그때 팀 스토리로 `.claude/skills/` 에 올린다. Pi 판을 만들 때.
