> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-62
- 관련 요구사항: F-14-R1~R7·R11, N-01-R4, D-16, D-70, D-83, T-NET-12, T-OPS-05 (일부)

## 작업 내용

- `infra/scripts/wifi_profiles.sh` 추가. `plan`(기본)·`apply`·`check`·`remove`. 모든 단말에 NM 프로필 `e111-ap`(autoconnect no)·`e111-sta`(autoconnect yes)를 둔다. 프로필을 켜지는 않는다. 켜는 일은 -63 이다.
- SSID·대역·채널·게이트웨이는 `/etc/e111/common.json` 의 `network.*`, PSK 는 `/etc/e111/secrets.env` 에서만 읽는다. 값이 없으면 멈춘다. 채널은 비DFS 만 받는다.
- `/etc/NetworkManager/conf.d/e111-no-nat.conf` 의 `firewall-backend=none` 으로 공유 모드의 NAT·IP 포워딩을 끈다. `e111-sta` 는 기본 경로·DNS 를 받지 않는다.
- `infra/scripts/secrets.env.example`(빈 값), `infra/scripts/tests/test_wifi_profiles.py`(가짜 nmcli), `infra/scripts/README.md`·`infra/device-config.md` 갱신.

## 완료 조건 (AC)

- [x] AP 프로필(autoconnect no)·STA 프로필 생성 스크립트, 2회 실행 동일
- [x] SSID·PSK·대역·채널이 공통 설정/secrets 에서만 옴
- [ ] 진행자 1 + 참여자 1 로 접속·브로커 연결 확인(T-OPS-05 일부) → 실기기 필요, 아직 안 함. 명령은 `infra/scripts/README.md` "단말에서 확인"
- [ ] 인터넷 경로 없음 확인: NAT·기본 경로 없음(F-14-R7, T-NET-12) → 실기기 필요, 아직 안 함. 컨테이너 측정만 있음

## 검증

- `.venv/bin/python -m pytest infra/scripts/tests -q` → 111 passed. `python:3.13-slim` root 로는 pass, root 검사 1개만 skip. `bash -n`·shellcheck 지적 없음.
- Debian trixie 컨테이너의 진짜 NM 1.52.1-1 로 스크립트를 그대로 돌렸다. systemctl 만 가짜다. Wi-Fi 장치는 없어서 프로필을 켜지는 못했다. 두 번째 `apply` 는 수정 시각·sha256 이 같다. NM 이 읽은 값이 기대와 같다. NM 로그에 PSK 0줄.
- 같은 NM 으로 공유 모드를 veth 에 올려 쟀다. 참여자의 기본 경로를 게이트웨이로 일부러 줬다.
  - 기본값: `ip_forward=1`, masquerade 1줄, 참여자가 윗망으로 나간다.
  - `firewall-backend=none`: `ip_forward=0`, masquerade 0줄, 못 나간다. 게이트웨이 ping 은 되고 DHCP 임대도 된다.
  - `nmcli general reload conf` 로는 안 바뀐다. NM 재시작이 필요하다. 기본 공유 모드를 내려도 `ip_forward=1` 이 남아서 `apply` 가 끈다.
- 위 측정은 veth 다. wlan0 과 Pi 의 NM(1.52.1-1+rpt4)에서는 아직 안 돌렸다.

## 리뷰 포인트

- PSK 를 NM 프로필 파일(0600 root)에 넣는다. `psk-flags 2` 로는 STA 자동 접속이 안 된다. 인자·로그에는 안 나온다.
- `hotspot_test.sh start`(11/05 실기기 동작)와 다른 점은 README 표에 있다. AP 쪽 `proto=rsn`, `pairwise`·`group=ccmp` 는 11/05 에 없던 값이다.
- `.gitlab-ci.yml` 은 !89 가 고치는 중이라 이 MR 에서 안 건드렸다. !89 병합 뒤 `test-backend` 경로에 `infra/scripts/tests` 를 더한다. 그전에는 CI 가 이 시험을 안 돌린다. `bash -n` lint 는 돈다.
- 첫 `apply` 는 NM 을 다시 시작한다. SSAFY_202 SSH 가 유지되는지는 실기기에서 봐야 한다.

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [x] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [x] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)

/assign me
/label ~infra ~feature
/milestone %"M4 버튼·LED·무선망"
/estimate 3h
