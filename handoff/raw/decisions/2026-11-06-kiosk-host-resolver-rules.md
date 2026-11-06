> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 키오스크 Chromium 의 외부 요청 끄기 → 플래그·정책 대신 이름 풀이를 막는다 (--host-resolver-rules)

| 스토리·커밋·MR | S15P31E111-65 · 브랜치 infra-feature/S15P31E111-65-offline-lockdown · MR 전 |
| 누가 정했나 | Claude 추천안으로 진행 (속도 모드). 상해 확인 전 |

## 상황
N-01-AC1 은 외부 DNS 조회·접속 시도 0건이다. SRS §7.1 은 "키오스크 실행 플래그·정책으로 끈다. 목록은 실측으로 정한다"고 적었다.
kiosk.sh 는 부팅마다 새 프로필이라 첫 실행 요청이 매번 나간다.
Chromium 실행 래퍼는 --enable-remote-extensions 가 없을 때만 --disable-background-networking 을 붙이는데, /etc/chromium.d/extensions 와 rpi-chromium-mods 가 그 플래그를 넣는다.

## 고른 것
kiosk.sh 에 --host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost" (E111_KIOSK_URL 의 주소는 자동으로 뺀다). --disable-background-networking·--disable-component-update·--disable-extensions 를 같이 둔다.

## 버린 것
- 플래그만: 9개를 줘도 조회 322건. accounts.google.com·update.googleapis.com 등이 남는다.
- 정책 파일(13개 값): 266건. 플래그와 합쳐도 238건. API 키를 지워도 238건. 0건에 기여하지 않아서 넣지 않았다. /etc 파일 하나가 줄어 되돌리기도 단순하다.
- 남는 이름을 스위치로 하나씩 끄기: Chromium 판이 바뀌면 다시 나온다. 고정표는 155, 저장소에는 156 만 있다.
- /etc/chromium.d 에 넣어 잠금 스크립트가 관리: 래퍼가 CHROMIUM_FLAGS 를 따옴표 없이 펼쳐서 공백이 든 규칙이 깨진다.
- 프록시 정책으로 막기: 재지 않았다. 측정한 답이 이미 있다.

## 근거
컨테이너 실측(Debian trixie x86_64, Chromium 156.0.8078.79, headless, --network none, rpi-chromium-mods 설정): develop 378건 → --disable-background-networking 350 → 플래그 9개 322 → 정책 266 → 플래그+정책 238 → 규칙 0(3분) → 지금 kiosk.sh 0(15분, 확인 신호 2/2).
원본 evidence/2026-11-06-s65/lab/chromium/. Pi chromium 156 패키지에서 경로·스위치 이름 확인.

## 대가
규칙을 켜면 화면 앱의 외부 참조(N-01-R3)도 캡처에 안 보인다. 대조군에서 cdn.example.com·http://8.8.8.8 을 넣은 페이지가 0건으로 나왔다. E111_KIOSK_FLAGS=--host-resolver-rules= 로 비우면 다시 보인다(대조군 확인). 측정할 때 한 번 더 돌려야 한다.

## 다시 볼 조건
Pi 에서 규칙을 켜고 0건이 아니면 → 무엇이 남는지 보고 다시 정한다. 화면 앱이 단말 밖 이름을 정말 써야 하면 → EXCLUDE 를 더한다.
