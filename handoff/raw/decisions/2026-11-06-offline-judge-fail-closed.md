> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 외부 접속 0건 판정 → 증거가 모자라면 통과가 아니라 "판정 불가", 경로가 없으면 dummy 기본 경로를 만든다

| 스토리·커밋·MR | S15P31E111-65 · 브랜치 infra-feature/S15P31E111-65-offline-lockdown · MR 전 |
| 누가 정했나 | Claude 추천안으로 진행. 상해 확인 전 |

## 상황
T-OPS-02 는 0건을 보이는 시험이다. 0건은 캡처가 죽어도, 시도가 패킷이 되기 전에 끝나도 0건이다.
운용 단말에는 기본 경로가 없다(진행자, -62 참여자 프로필). 외부 시도는 ENETUNREACH 로 소켓에서 끝난다. 그러면 tcpdump 로는 "진짜 안 나감"과 "못 나감"을 가를 수 없다.

## 고른 것
- 기본 경로가 없으면 dummy 인터페이스로 잠깐 기본 경로를 만든다(metric 4000, 192.0.2.2). 패킷은 거기서 버려지고 캡처에 남는다.
- 처음·끝에 TEST-NET-1 로 확인 신호. 둘 다 보여야 한다. tcpdump 끝 통계와 드롭 0, ss 표본, 해석 못 한 줄 0.
- 판정 셋: 통과 0 · 실패 1 · 판정 불가 2. 외부 흔적은 다른 조건보다 우선한다.
- 포트 53 은 목적지와 상관없이 남기고 이름으로 판정한다. 무선망 안 dnsmasq 에 외부 이름을 묻는 것도 외부 조회다.
- 부팅 캡처(arm): NetworkManager 보다 먼저 시작하는 일회용 유닛. Type=notify 로 캡처가 붙은 뒤에 NM 이 시작한다.

## 버린 것
- ss·journalctl 만(SRS 의 ⚠️ 원안): 짧은 연결과 DNS 를 놓친다.
- 외부 망을 끊고 tcpdump 만: 위 거짓 0건.
- nftables 로 막고 로그: 막는 도구가 측정을 바꾼다. 패키지·규칙을 이미지에 더한다.
- strace·eBPF 로 connect 추적: Pi 에 도구를 더 넣어야 한다. 프로세스를 다 못 덮는다.
- 부팅 캡처 없이 로그인 뒤 run: Chromium 첫 요청과 timesyncd 는 부팅 직후에 나간다.

## 근거
컨테이너(진짜 systemd·NM·tcpdump, --network none): dummy 없이 같은 조건 30초 → 0 packets captured. dummy 있으면 45초에 외부 DNS 40건(network-test.debian.org 22, *.debian.pool.ntp.org 18). 끈 뒤 부팅 캡처 0건, 확인 신호 2/2. 저널에서 캡처 Started → network-pre → NetworkManager Starting.
원본 evidence/2026-11-06-s65/lab/sysd/. 돌연변이 19개 19개 잡음(lab/mutation.txt). bcm2712_defconfig: CONFIG_DUMMY=m.

## 다시 볼 조건
Pi 에서 dummy 가 안 되면(route=none) → 판정 불가로 끝난다. 다른 길을 찾는다. 기본 경로가 있는 단말의 IPv6 외부 시도는 소켓에서 끝날 수 있다(AAAA 질의는 보인다). 필요해지면 v6 도 항상 만든다.
