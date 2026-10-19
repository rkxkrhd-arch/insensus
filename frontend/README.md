# FE — 단말 화면 (React + Vite + TS)

**상태(2026-10-19): 디자인 시안 2종 목업, 목업 데이터 기반. 실제 WS 연동 전 단계.**
작성자(이승현) 부재 3일 예정이라, 그동안 다른 트랙이 참고할 수 있게 현재 상태를 여기 정리해둔다.

**브랜치 전략(10/19 추가)**: `develop` 밑에 트랙별 통합 브랜치 `dev-front`를 둔다. FE 기능 브랜치는 `dev-front`에서 분기하고 `dev-front`로 MR한다(`develop`에 바로 MR하지 않음). `dev-front`는 주기적으로 `develop`에 MR된다.

## 실행

```
npm install
npm run dev
```

- **V1("초안-1" 스타일)**: `/` (다크 상단 배너형)
- **V2("시그널" 스타일)**: `/v2.html` (상태색 전면 플러드형)

둘 다 같은 상태관리·목업 위에서 스킨만 다르다. 화면 우측 하단 **DEV 패널**로 모든 상태(수신/요청/발언/범위이탈/진행자대기열)를 눌러서 바로 확인 가능 — 아직 백엔드가 없어서 실제 WS 대신 이 패널이 상태를 흉내낸다.

## 코드 구조

```
src/
  types/protocol.ts   # 화면↔백엔드 WS 메시지 타입 (DRAFT, 아래 "BE 계약과의 차이" 참고)
  state/sessionStore.tsx  # 화면 상태머신 (Context+reducer), 1초 타이머로 침묵/대기시간 갱신
  mock/scenarios.ts   # DEV 패널이 쏘는 가짜 이벤트
  i18n/, v2/i18n.ts    # 선택 언어(한/영)에 따라 전체 UI 문구 전환
  components/, screens/     # V1
  v2/components/, v2/screens/  # V2 (상태관리·타입·목업은 공유)
```

## BE 실제 프로토콜 문서와 비교해서 맞춘 것 (10/19)

BE가 작성한 `docs/04-architecture/floor-control.md`, `mqtt-protocol.md`(브랜치 `be-docs/S15P31E111-12-mqtt-protocol`)를 읽고 화면을 맞췄다:

- **대기열 순번을 참여자 화면에 안 보여줌** (floor-control.md "참여자 화면에는 순번을 보이지 않는다(S-06)") — 요청 중 화면은 숫자 대신 pulse 애니메이션만 표시
- **발언 중인 사람이 있으면 진행자의 "승인" 버튼이 막힘** (floor-control.md Q4: 먼저 회수 → 승인 두 단계) — 대기열 항목 승인 버튼이 `currentSpeaker`가 있으면 비활성화되고 "먼저 회수" 문구로 바뀜
- "발언 중" 타이머는 발언 총량이 아니라 **무음 10초 카운터**(ADR-0003)로 구현됨

## 아직 실제 계약과 안 맞는 부분 (WS 연동 시 손봐야 함)

- BE 쪽 값은 `role: "moderator"/"participant"`, `lang: "ko"/"en"`(소문자)인데 우리는 `"host"`, `"KO"/"EN"`을 씀 — WS 경계에서 매핑 필요
- 실제 `floor_state`는 `speaker`/`turn`/`queue`/`change` 하나로 통합된 메시지인데, 우리 `protocol.ts`는 참여자용/진행자용을 따로 나눠놓음 — BE-12의 WS 이벤트 규격(백엔드1 담당, 아직 미작성)이 나오면 그 기준으로 재정렬 예정
- 발화 중복 제거 키(`session_id`+`turn`+`sender`+`index`)가 아직 우리 타입에 없음 (자막 화면 FE-5 요구사항)
- 설정 화면(역할/언어)이 새로고침하면 날아감 — 아직 백엔드/로컬 저장 연동 전이라 그렇다

## 알아두면 좋은 것

- 완전 오프라인 기기라 **외부 CDN·온라인 폰트 일절 사용 안 함** (시스템 폰트만)
- 480×320 고정, `KioskFrame`으로 감싸져 있어 브라우저에서도 실제 비율로 보임
