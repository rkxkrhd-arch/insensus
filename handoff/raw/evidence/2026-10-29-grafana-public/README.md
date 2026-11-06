> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 10/29 EC2 Grafana 공개 설치 기록 (-123, !51 `3e4743a`)

보이는 Orca 창(EC2 ubuntu)에서 README "여는 순서" 그대로. 시각은 KST. EC2 파일 기준(apt history, 컨테이너 Created, ufw user.rules·nginx 사본 수정 시각, letsencrypt.log).

| 시각 | 한 것 | 결과 |
|---|---|---|
| 11:28 | `apt-get install nginx certbot python3-certbot-nginx` | nginx 1.24.0, certbot 2.9.0 |
| 11:31:21 | compose.yaml·nginx/ 복사, `.env` 에 `GRAFANA_ROOT_URL=https://k15e111.p.ssafy.io/grafana/`, `docker compose up -d` | grafana 컨테이너만 다시 만듦. 127.0.0.1:3000/grafana/api/health 200, `/` → 301 /grafana/ |
| 11:31 | sites-available 에 복사·링크, `sites-enabled/default` 지움, `nginx -t`, reload | EC2 안 Host 헤더 확인: grafana 200 · 뿌리 404 · IP 404 (reload 직후 한 번은 옛 설정이 답함) |
| 11:31:44 | `ufw allow 80,443/tcp` (ufw active, 전에는 22 만) | 노트북에서 http 80 닿음 → 보안 그룹 80 열림 |
| 11:32:24 | `certbot --nginx -d k15e111.p.ssafy.io --redirect --agree-tos --register-unsafely-without-email -n` | 발급·설치 성공. 이메일 없이 등록(만료 알림 메일 없음) |
| 11:32:36 | `systemctl list-timers certbot.timer`, `certbot renew --dry-run` | 타이머 있음(하루 두 번), dry-run 성공 |

노트북 확인: http /grafana/ 301 → https · https 뿌리 404 · /grafana/api/health 200 · /grafana/login 200 · 인증서 Let's Encrypt YE1, 만료 2027-01-27 · IP 로 https 404 · 3000·3100 밖에서 안 닿음(시간 초과). 헤드리스 Chromium 으로 로그인 화면(`login.png`).

확인 안 한 것: 터널(http://127.0.0.1:3000) 로그인이 쿠키 Secure 와 함께 되는지, 대시보드 웹소켓 101 (로그인 필요), 관리자 비밀번호가 새 규칙에 맞는지(규칙은 바꿀 때만 검사).
EC2 첫 화면에 `*** System restart required ***` 가 떠 있다. 재부팅은 하지 않았다.
