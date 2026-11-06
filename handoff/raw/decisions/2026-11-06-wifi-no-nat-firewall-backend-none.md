> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 NM 공유 모드의 NAT·포워딩을 끄는 법 → 공유 모드를 두고 firewall-backend=none

| 스토리·커밋·MR | S15P31E111-62 · 브랜치 infra-feature/S15P31E111-62-wifi-profiles · 커밋 a8e955c · MR 아직 없음 |
| 누가 정했나 | Claude 추천안으로 진행 (속도 모드, DIRECTIVE.md). 상해 확인 전 |

## 상황
AC 4 와 F-14-R7·T-NET-12 는 "NAT·IP 포워딩 없음"을 요구한다. D-16 은 NM 핫스팟이고, F-14-R6 은 DHCP 를 요구한다.
NM 은 `ipv4.method=shared` 일 때만 DHCP(dnsmasq)를 띄운다. 그런데 SRS 는 "공유 모드가 NAT 를 열 수 있다 ⚠️"로만 적고 확인하지 않았다(srs.md:2284, :4784).
Pi 접속이 금지된 지시라 Debian trixie 컨테이너의 진짜 NM 1.52.1 을 veth 로 띄워 쟀다. Pi 고정값은 1.52.1-1+rpt4 다.

## 고른 것
`ipv4.method=shared` 를 그대로 쓴다. `/etc/NetworkManager/conf.d/e111-no-nat.conf` 에 `firewall-backend=none` 을 둔다.
이 값은 NM 재시작이 있어야 반영된다. `apply` 는 이 파일이 바뀔 때만 NM 을 다시 시작한다. 이전 공유 모드가 남긴 `ip_forward=1` 도 `apply` 가 끈다.

## 버린 것
- 11/05 방식 그대로(기본 공유 모드) + "유선을 꽂지 않는다" 운용 규칙: 측정에서 참여자가 윗망으로 실제로 나갔다. 사람 규칙 하나에 N-01 을 걸게 된다.
- NM dispatcher 로 켜진 뒤 `ip_forward` 를 끄고 nft 표를 지우기: 처음 생각한 안이다. 잠깐 열리는 틈이 있고 파일이 하나 더 늘어난다. `none` 이면 NM 이 애초에 안 켠다는 것을 재서 뺐다.
- 공유 모드를 버리고 `ipv4.method=manual` + 별도 dnsmasq 서비스: NAT 가 구조적으로 없다. 대신 서비스 하나, 53번 포트 충돌(infra-notes.md D5), 이미지에 패키지 추가, 시작 순서가 늘어난다. D-16 의 "NM 핫스팟"에서도 벗어난다.
- 단말마다 고정 IP(DHCP 없음): F-14-R6 위반. 노트북·휴대폰도 못 붙는다.
- dnsmasq 에서 router 옵션 빼기: F-14-R7 이 게이트웨이 알림을 허용한다. STA 프로필의 `never-default` 로 단말의 AC 는 충족된다. 파일 하나를 안 늘렸다.

## 근거
컨테이너 측정. 윗망은 도커 브리지, 참여자는 netns, 기본 경로를 10.42.0.1 로 일부러 줬다. 원본 `../evidence/2026-11-06-s62/lab/`.

| 상황 | ip_forward | masquerade | 참여자 → 윗망 | 게이트웨이 ping | DHCP |
|---|---|---|---|---|---|
| 기본 공유 모드 (11/05 와 같은 ipv4.method) | 1 | 1 | 나감 | 됨 | 이 상황에서는 안 잼 |
| firewall-backend=none | 0 | 0 | 못 나감 | 됨 | 임대 10.42.0.221, router 10.42.0.1, lease 3600 |

- 소스: NM 1.52.1 `src/core/devices/nm-device.c:13499` `case NM_FIREWALL_BACKEND_NONE: /* do not modify network settings like ip forwarding */`.
- `nmcli general reload conf` 뒤에는 그대로 `masquerade=1`. NM 재시작 뒤 0.
- 기본 공유 모드를 내려도 `ip_forward=1` 이 남는다. `none` 은 남은 값을 안 끈다. 그래서 `apply` 가 끈다.
- `remove` 하면 다시 `ip_forward=1`·`masquerade=1` 이고 참여자가 나간다. 되돌리기가 진짜 되돌린다.

## 다시 볼 조건
- Pi(1.52.1-1+rpt4, 진짜 wlan0)에서 `check` 가 NAT·포워딩 실패를 내면.
- `firewall-backend=none` 때문에 첫 `apply` 의 NM 재시작이 SSAFY_202 SSH 를 끊어 불편하면 → 이미지 굽기 때만 적용하는 안을 본다.
- WP-129(-65)가 방화벽을 직접 넣으면 → 이 설정과 겹치는지 본다.
