# infra/preview: 화면 앱 미리보기 (EC2)

develop 의 화면 앱을 단말 없이 주소 하나로 본다. (S15P31E111-181)

**데이터는 전부 가짜다.** 백엔드 대신 `server.py` 가 정해 둔 상태를 `/ws` 로 민다. 실제 단말·백엔드와 연결되어 있지 않다.
단말과 운용 이미지에서는 쓰지 않는다. `e111 deploy` 가 `infra/` 를 통째로 보내므로 이 폴더도 단말에 복사되지만, 실행하는 곳이 없다.

| 주소 | 내용 |
|---|---|
| https://k15e111.p.ssafy.io/__panel | 패널. 상태 버튼 13개와 V1·V2 화면 |
| https://k15e111.p.ssafy.io/ | V1 (단말 기본 화면) |
| https://k15e111.p.ssafy.io/v2.html | V2 |
| https://k15e111.p.ssafy.io/grafana/ | Grafana. 그대로다 (`infra/monitoring`) |

```
웹 브라우저 ─ https ─▶ EC2 nginx :443 ─ /grafana/ ───▶ Grafana 127.0.0.1:3000
                                      └ 그 밖, /ws ─▶ 미리보기 127.0.0.1:8090 ─▶ /srv/e111-preview/dist
```

도메인 뿌리에 올린 이유: 번들 경로가 뿌리 기준이고, 화면 앱이 언제나 뿌리의 `/ws` 로 붙는다 (`frontend/src/net/screenSocket.ts`). 하위 경로에 두려면 화면 앱을 고쳐야 한다.

| 파일 | 하는 일 |
|---|---|
| `server.py` | 번들을 내주고, 상태 13개를 `/ws` 로 민다. 화면이 보낸 명령은 로그에 적고 버린다 |
| `compose.yaml`, `Dockerfile` | 127.0.0.1 에만 여는 컨테이너. 코드와 번들은 읽기만 한다 |
| `tests/` | 가짜 서버 테스트. `.venv/bin/python -m pytest infra/preview -q` |

## 알아 둘 것

- **상태는 보는 사람 모두가 함께 쓴다.** 누가 패널 버튼을 누르면 모두의 화면이 바뀐다. 로그인이 없어 인터넷의 누구나 바꿀 수 있다. 가짜 데이터이고 저장하는 것이 없어서 열어 둔다.
- **화면 버튼을 눌러도 상태가 안 바뀐다.** 발언권 판정이 없다. 상태는 패널 버튼으로만 바뀐다.
- **메시지 모양은 손으로 맞춘다.** 정본은 `backend/device/screen_ws.py` 다. 저쪽이 바뀌면 여기를 고친다. 이 테스트는 CI 에서 돌지 않는다.
- **화면 크기는 기록에서 가져온 값이다.** 800×480 으로 그린 뒤 가로 0.6, 세로 0.6667 로 줄여 480×320 프레임에 넣는다. 800×480 은 `infra/os-install.md`("해상도")의 10/15 기록이고 Pi 에서 다시 재지 않았다. 기준은 S15P31E111-69 에서 정한다. 정해지면 `server.py` 의 PANEL 을 고친다.

## 손으로 배포

EC2 의 docker 는 sudo 가 필요하다. 처음 한 번만 폴더를 만든다.

```bash
# EC2
sudo mkdir -p /srv/e111-preview/dist && sudo chown -R "$USER" /srv/e111-preview
```

```bash
# 노트북 (저장소 뿌리). 접속 값은 infra/monitoring/README.md 의 ec2.env
set -a; . ~/.config/e111/ec2.env; set +a
(cd frontend && npm ci && npm run build)
git rev-parse --short HEAD > infra/preview/VERSION
rsync -a --delete-delay --delay-updates --chmod=D755,F644 -e "ssh -p ${EC2_SSH_PORT:-22} -i $EC2_KEY" \
  frontend/dist/ "$EC2_USER@$EC2_HOST:/srv/e111-preview/dist/"
rsync -a --chmod=D755,F644 -e "ssh -p ${EC2_SSH_PORT:-22} -i $EC2_KEY" \
  infra/preview/server.py infra/preview/Dockerfile infra/preview/compose.yaml infra/preview/VERSION \
  "$EC2_USER@$EC2_HOST:/srv/e111-preview/"
rm infra/preview/VERSION
```

```bash
# EC2
cd /srv/e111-preview && sudo docker compose up -d --build
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8090/__panel   # 200
```

번들만 바뀌었으면 재시작이 필요 없다. `server.py`·`compose.yaml`·`Dockerfile` 이 바뀌면 위 마지막 블록을 다시 돌린다.
빌드는 저장소 전체가 있는 곳에서 한다 (S15P31E111-185 뒤에는 `backend/control/device_link.py` 를 읽는다). 무음 한도가 바뀌면 번들도 다시 빌드해 올린다.

### nginx

EC2 사본(`/etc/nginx/sites-available/e111-grafana.conf`)에는 certbot 이 넣은 TLS 줄이 있다. **저장소 파일을 다시 복사하지 말고** 사본의 `location /` 를 저장소 `infra/monitoring/ec2/nginx/e111-grafana.conf` 의 `location /`, `location = /ws` 두 블록으로 바꾼다. 고치기 전에 사본을 백업한다.

```bash
sudo cp -a /etc/nginx/sites-available/e111-grafana.conf /etc/nginx/sites-available/e111-grafana.conf.bak.$(date +%Y%m%d-%H%M)
sudo nano /etc/nginx/sites-available/e111-grafana.conf
sudo nginx -t && sudo systemctl reload nginx
curl -s -o /dev/null -w '%{http_code}\n' https://k15e111.p.ssafy.io/grafana/api/health   # 200
```

`sites-enabled/` 에는 링크 하나뿐이라 백업은 nginx 가 읽지 않는다.

## 자동 배포

develop 에서 `frontend/**`, `infra/preview/**`, `backend/control/device_link.py` 가 바뀌면 `frontend-deploy` 잡이 `frontend-build` 산출물을 rsync 한다. `PREVIEW_DEPLOY_KEY` 가 없으면 잡이 생기지 않는다.
`device_link.py` 를 넣은 이유: S15P31E111-185 부터 빌드가 그 파일의 무음 한도를 번들에 넣는다. 그래서 `frontend-build` 는 저장소 전체 체크아웃이어야 한다. -185 가 들어오기 전에도 그대로 돈다.
**지금은 키를 등록하지 않았다.** 아래를 사람이 끝내면 켜진다.

번들은 바로 반영된다. 키가 `/srv/e111-preview` 쓰기에만 묶여 있어 컨테이너를 재시작하지 못하므로, `server.py`·`compose.yaml`·`Dockerfile` 변경은 파일만 올라간다. 위 "손으로 배포"의 EC2 블록을 돌려야 반영된다.

1. 키를 만든다. 비밀번호 없는 배포 전용 키다. 저장소에 넣지 않는다.
   ```bash
   ssh-keygen -t ed25519 -N "" -f /tmp/e111_preview_deploy -C "e111-preview-deploy"
   ```
2. EC2 에 쓰기 전용으로 등록한다. 먼저 `authorized_keys` 를 백업한다. 이 키로는 셸 명령이 막히고 `/srv/e111-preview` 에 쓰기만 된다.
   ```bash
   cp ~/.ssh/authorized_keys ~/.ssh/authorized_keys.bak.$(date +%Y%m%d-%H%M)
   echo 'restrict,command="/usr/bin/rrsync -wo /srv/e111-preview" <공개키 한 줄>' >> ~/.ssh/authorized_keys
   ```
3. GitLab 프로젝트 Settings → CI/CD → Variables 에 셋을 넣는다. 셋 다 **Protected** 로 둔다. `develop` 은 보호 브랜치라 잡은 값을 받고, 일반 브랜치와 MR 파이프라인은 못 받는다.

   | 이름 | 형식 | 값 |
   |---|---|---|
   | `PREVIEW_DEPLOY_KEY` | File | 1번 개인 키 파일 내용 |
   | `PREVIEW_DEPLOY_USER` | Variable | EC2 사용자 이름 |
   | `PREVIEW_DEPLOY_KNOWN_HOSTS` | File | `ssh-keyscan -t ed25519 k15e111.p.ssafy.io` 출력. 다른 경로로 지문을 확인한다 |

4. 노트북의 키를 지운다: `rm /tmp/e111_preview_deploy /tmp/e111_preview_deploy.pub`
5. 확인한다. Build → Pipelines → New pipeline 에서 `develop` 을 돌린다. `frontend-deploy` 가 성공하고 패널 제목의 커밋이 바뀌면 된다.

키를 끊을 때: `authorized_keys` 에서 그 줄을 지우고 CI 변수 셋을 지운다. 변수가 없으면 잡이 다시 안 생긴다.

## 내리는 법 (EC2)

| 하고 싶은 것 | 명령 |
|---|---|
| 잠깐 멈춤 | `cd /srv/e111-preview && sudo docker compose stop`. 뿌리는 502 가 되고 `/grafana/` 는 그대로다 |
| 전부 내리기 | 사본의 `location /` 를 `return 404;` 로 되돌리고 `location = /ws` 를 지운 뒤 `sudo nginx -t && sudo systemctl reload nginx`. 이어서 `cd /srv/e111-preview && sudo docker compose down --rmi local && cd / && sudo rm -rf /srv/e111-preview` |
