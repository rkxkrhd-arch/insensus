> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 로그인 쿠키 Secure → 켠다 (GF_SECURITY_COOKIE_SECURE=true)

| 스토리·커밋·MR | S15P31E111-123 · `3e4743a` · 브랜치 `infra-feature/S15P31E111-123-grafana-public` · MR !51 |
| 누가 정했나 | 리뷰(손정민, !51 10:42 2번) → 조율 세션(상해)이 받아들임 |
| 바뀐 파일 | 2개 (+6/-1) `infra/monitoring/README.md`, `infra/monitoring/ec2/compose.yaml` |

## 상황
-123 에서 Grafana 를 nginx 뒤 HTTPS 로 연다. 80 은 443 으로 넘기기만 하지만, 웹 브라우저가 http:// 로 친 첫 요청에는 그때까지 받은 쿠키가 실린다. 리뷰어는 "nginx 가 X-Forwarded-Proto https 를 넘기므로"를 근거로 들었는데, 노트북에서 보니 Grafana 는 그 헤더와 상관없이 Secure 를 붙였다. 터널(http://127.0.0.1:3000) 로그인이 그대로 되는지는 몰랐다.

## 고른 것
켠다 (GF_SECURITY_COOKIE_SECURE=true)

## 버린 것
- 기본값(끔): http:// 로 친 첫 요청에 로그인 쿠키가 평문으로 실린다(80 → 443 으로 넘기기 전)

## 근거
- 노트북 grafana 13.2.5 로그인 응답 Set-Cookie 에 Secure. X-Forwarded-Proto 가 있든 없든 같다 (10/29)
- !51 손정민 리뷰 2번

## 다시 볼 조건
EC2 설치 뒤 터널(http://127.0.0.1:3000/grafana/)로 로그인이 안 되면 다시 본다(그때는 터널 쪽만 따로 풀 방법을 찾는다). 노트북 "확인하기"(http://127.0.0.1:3300) 화면 로그인도 같은 조건.
