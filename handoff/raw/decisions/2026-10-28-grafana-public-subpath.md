> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-28 개발용 Grafana 공개 → HTTPS + /grafana 하위 경로

| 스토리·커밋·MR | S15P31E111-123 · `7de9ce5` (리베이스 전 `05a68c6`) · !51 |
| 누가 정했나 | 상해 |

## 상황
Grafana 가 EC2 127.0.0.1 에만 열려 있어 팀원이 키와 ssh 터널 없이는 못 본다.

## 고른 것
nginx(EC2 호스트, apt) + Let's Encrypt 로 `https://k15E111.p.ssafy.io/grafana/`. 도메인 뿌리는 다른 개발 도구용으로 비운다. Grafana 는 계속 127.0.0.1, 비밀번호 규칙 켬.

## 버린 것
- 3000 번을 그대로 열기: 비밀번호가 평문으로 오간다.
- 도메인 뿌리에 Grafana: 다른 도구를 붙일 자리가 없어진다.

## 근거
EC2 ufw 22 만 열림, 80·443·3000 닫힘(10/28 확인). 비밀번호는 열기 전에 상해가 화면에서 바꿈.

## 다시 볼 조건
SSAFY 보안 그룹이 80·443 을 막으면(인증서 발급 실패). 운용 시연 전 접근 범위.
