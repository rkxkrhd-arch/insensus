#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# EC2 nginx 사본의 location / 만 미리보기로 바꾼다. TLS 줄은 그대로 둔다. nginx -t 가 실패하면 되돌린다.
set -euo pipefail
conf=/etc/nginx/sites-available/e111-grafana.conf
bak="$conf.bak.$(date +%Y%m%d-%H%M%S)"
sudo -n cp -a "$conf" "$bak"
echo "backup: $bak"
sudo -n python3 - "$conf" <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
old = """    location / {
        return 404;
    }
"""
new = """    # 화면 앱 미리보기 (S15P31E111-181, infra/preview)
    location / {
        proxy_pass http://127.0.0.1:8090;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # 화면 앱 WebSocket. 화면 앱은 언제나 뿌리의 /ws 로 붙는다
    location = /ws {
        proxy_pass http://127.0.0.1:8090;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
"""
if text.count(old) != 1:
    sys.exit(f"location / 블록이 {text.count(old)}개다. 고치지 않는다")
open(path, "w", encoding="utf-8").write(text.replace(old, new))
PY
if sudo -n nginx -t 2>&1; then
  sudo -n systemctl reload nginx
  echo reloaded
else
  sudo -n cp -a "$bak" "$conf"
  echo "nginx -t 실패: 되돌렸다"
  exit 1
fi
echo "--- diff"
sudo -n diff "$bak" "$conf" || true
