# 프로젝트 정보 시트 — E111

> ⚠️ = 팀 확인 후 기입·수정 필요

## 기본 정보
- **팀코드**: E111
- **팀장**: ⚠️
- **팀명**: ⚠️
- **서비스명**: 온디바이스 AI 기반 오프라인 한·영 실시간 통역 시스템 ⚠️

## 서비스 설명 / 주요기능
- 인터넷 음영지역(공사현장·산악·선박)용 오프라인 한↔영 통역 무전기
- Raspberry Pi 5 단말 간 자체 Wi-Fi망 구성, 외부 공유기·인터넷 불필요
- 진행자 1명 + 참여자 10명 내외 1:N 그룹 통역
- 음성인식(ASR) → 원문 텍스트 전 단말 배포 → 언어가 다를 때만 번역(MT) → 이어폰 음성 출력(TTS)
- 물리 버튼·LED 발언 요청, 진행자 대기열 승인·회수

## 프로젝트의 특장점 (기능 관점)
- 인터넷·외부 API 없이 완전 오프라인 동작
- 1명 발화 → N명이 각자 언어로 동시 청취
- 발언권 제어: 동시 발화 1명, 진행자 승인·회수·우선권
- 버튼·LED 상태 표시: 대기(소등) → 요청(주황 점멸) → 발언 중(초록)
- 고유명사·현장 용어집으로 번역 일관성 확보
- 통신 범위 이탈 경고, 마이크 무입력 10초 자동 종료

## 프로젝트의 차별점 / 독창성 (기술 관점)
- 음성 대신 원문 텍스트만 전송 → 무선 대역 절감, 번역 부하 단말 분산
- 별도 서버 없이 진행자 단말이 AP·MQTT 브로커·발언권 결정 담당
- 전 단말 동일 이미지 → 고장 시 예비 단말 즉시 교체
- CPU 온디바이스 LLM 번역을 스트리밍으로 TTS에 연결해 지연 단축
- 잡음 환경 할루시네이션 대응(VAD 게이팅, 오인식 문구 필터)
- 통신 계층 추상화 → LoRa 등 광역 링크로 확장 가능

## AI 기술
- **ASR**: Moonshine (한·영, 온디바이스)
- **MT**: Google Gemma 4 E2B (LiteRT-LM, XNNPACK CPU 가속), 용어집 프롬프트 주입
- **TTS**: moonshine-voice / Kokoro 스트리밍 합성 ⚠️ 한국어 모델 W1 측정 후 확정
- **VAD**: Silero VAD

## 역할별 담당자
- **백엔드**: 김상해(네트워크·MQTT·발언권·단말 오케스트레이터), 이정범(WebSocket API·재생 큐·GPIO·로그)
- **AI**: 권준선(번역·Gemma 이식), 차서영(음성인식·음성합성)
- **인프라**: 손정민(OS 이미지·배포·무선망·전원)
- **프론트엔드**: 이승현(키오스크 UI·진행자 대기열 화면)

## 기술 스택
- **프론트/모바일 프레임워크**: React + Vite (TypeScript), Chromium 키오스크 (480x320 터치)
- **백엔드 프레임워크**: Python asyncio, FastAPI ⚠️ 예정, paho-mqtt, gpiozero
- **DB**: SQLite ⚠️ 예정 (대화 로그·설정)
- **주요 기술 스택**: Raspberry Pi 5 · Raspberry Pi OS 64-bit · MQTT(mosquitto) · Wi-Fi SoftAP(NetworkManager) · LiteRT-LM · Gemma 4 E2B · Moonshine · Kokoro · systemd · Shell Script · GitLab · Jira

## 산출 문서
- **요구사항 명세서**: `docs/01-requirements/spec-summary.md`, 추적표 `traceability.md` ⚠️ develop 병합 후 링크 교체
- **기획(와이어프레임)**: 작성 예정 (참여자·진행자 대기열·설정 화면)
- **설계(ERD)**: 작성 예정 (대화 로그·세션·단말 설정)
- **설계(API)**: MQTT 토픽·메시지 명세(`mqtt-protocol.md`, 작성 중), 발언권 상태 머신(`floor-control.md`), WebSocket 이벤트(`ws-events.md`, 예정)
- **외부 API**: 없음 (완전 오프라인, 초기 셋업 시 모델 파일만 다운로드)
- **배포 자동화**: Shell Script 기반 동일 이미지 구성 + systemd 자동 시작 ⚠️ GitLab CI 미정
- **테스트 계획/결과**: `docs/05-plan/test-plan.md` (시나리오 30여 개), 결과는 진행하며 기록

## 서비스 URL / 테스트 계정
- **서비스 URL**: 해당 없음 (오프라인 단말 시스템) ⚠️ 필요 시 시연 영상 링크
- **사용자 ID/PW**: 해당 없음 (로그인 없음, 부팅 시 역할·언어 선택)
- **관리자 ID/PW**: 해당 없음 (진행자 역할 단말이 관리 권한 보유)

---

## 스프레드시트 붙여넣기용 (탭 구분 한 줄)

> 블록 전체 복사 → 시트의 팀코드 칸에 붙여넣기 → 25칸 자동 분리

```
E111	(기입)	(기입)	온디바이스 AI 기반 오프라인 한·영 실시간 통역 시스템	인터넷 음영지역용 오프라인 한↔영 통역 무전기 / Pi 5 단말 간 자체 Wi-Fi망 / 진행자 1 + 참여자 10명 내외 1:N 통역 / ASR → 원문 배포 → 필요 시 번역 → TTS / 버튼·LED 발언 요청, 진행자 승인·회수	완전 오프라인 동작 / 1:N 동시 청취 / 발언권 제어(동시 1명, 진행자 승인·회수·우선권) / 버튼·LED 상태 표시 / 현장 용어집 / 범위 이탈 경고·무입력 10초 자동 종료	원문 텍스트만 전송, 번역 단말 분산 / 진행자 단말이 AP·브로커·발언권 결정 / 전 단말 동일 이미지 / 온디바이스 LLM 번역 스트리밍 / 잡음 할루시네이션 대응 / LoRa 확장 가능 구조	ASR Moonshine / MT Gemma 4 E2B(LiteRT-LM, CPU), 용어집 프롬프트 주입 / TTS moonshine-voice·Kokoro / VAD Silero	BE 김상해, 이정범 / AI 권준선, 차서영 / 인프라 손정민 / FE 이승현	React + Vite (TypeScript), Chromium 키오스크	Python asyncio, FastAPI(예정), paho-mqtt, gpiozero	SQLite (예정)	Raspberry Pi 5, Raspberry Pi OS, MQTT(mosquitto), Wi-Fi SoftAP, LiteRT-LM, Gemma 4 E2B, Moonshine, Kokoro, systemd, Shell Script	docs/01-requirements/spec-summary.md	작성 예정	작성 예정	MQTT 토픽·메시지 명세, 발언권 상태 머신	없음 (완전 오프라인)	Shell Script + systemd, 동일 이미지	docs/05-plan/test-plan.md	해당 없음	해당 없음	해당 없음	해당 없음	해당 없음
```
