> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 apt nginx 기본 사이트 → 끈다 (sites-enabled/default 삭제)

| 스토리·커밋·MR | S15P31E111-123 · `3e4743a` · 브랜치 `infra-feature/S15P31E111-123-grafana-public` · MR !51 |
| 누가 정했나 | 상해 (조율 세션, -123 첫 보고 열린 질문 1에 답함, 지시 review-123 3번) |
| 바뀐 파일 | 2개 (+6/-1) `infra/monitoring/README.md`, `infra/monitoring/ec2/compose.yaml` |

## 상황
Ubuntu apt nginx 는 sites-enabled/default 를 켠 채로 깔린다. 그 사이트는 80 의 default_server 라서, 도메인이 아니라 IP 로 들어온 요청에 nginx 환영 화면을 준다. -123 은 도메인 뿌리(/)를 404 로 비워 두기로 했다.

## 고른 것
끈다 (sites-enabled/default 삭제)

## 버린 것
- 남겨 둠: IP 로 들어온 요청에 nginx 환영 화면이 나간다

## 근거
- 도메인 뿌리는 404 로 비워 둔다 (README "공개 주소")

## 다시 볼 조건
다른 개발 도구를 IP 나 다른 이름으로 붙일 때. EC2 nginx 에 이미 다른 사이트가 있다고 알게 될 때(10/29 리뷰 기준 nginx 는 아직 안 깔림).
