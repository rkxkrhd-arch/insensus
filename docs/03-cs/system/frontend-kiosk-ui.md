# 480×320 터치 kiosk UI — React + Vite를 Pi에서 오프라인으로

> 작성일: 2026-10-12 · 대상 트랙: 프론트엔드 (백엔드는 4절 함께 읽기)

## 1. 480×320이라는 제약

- 휴대폰 세로 화면(예: 390×844)보다 **훨씬 작고 가로로 넓은** 화면입니다. 한 화면에 **상태 1개 + 주요 액션 1~2개 + 최근 텍스트 1~2줄**이 한계.
- 물리 크기(대략 3.5인치급 ❓ 모델 확정 후 확인)를 기준으로 터치 타깃을 정해야 합니다. 일반 가이드(예: Material Design 48dp, Apple HIG 44pt)는 **픽셀 밀도가 높은 폰 기준**이라, 저해상도 패널에선 **물리 크기(약 9~10mm 이상)**로 환산해 정하는 것이 안전합니다. 예: 480px 폭이 약 74mm라면 1mm ≈ 6.5px → 10mm ≈ 65px (패널 실측 후 계산).
- 메인 버튼(발언 요청/취소)은 화면 높이의 1/3 이상, 버튼 간 간격 충분히 — 장갑·떨리는 손가락 고려.
- 폰트: 본문 최소 18~20px, 상태 표시 28px 이상 권장(실물에서 1m 거리로 보고 조정).
- 색만으로 상태 구분 금지 → LED 색과 같은 색 + **텍스트 라벨**("요청 중… 다시 누르면 취소").

## 2. 레이아웃 기본

```css
html, body, #root { width: 480px; height: 320px; margin: 0; overflow: hidden; }
* { user-select: none; -webkit-tap-highlight-color: transparent; touch-action: manipulation; }
```

- `touch-action: manipulation`: 더블탭 확대 지연 제거. hover 효과는 의미 없음(터치) → `:active` 피드백 사용.
- 스크롤이 필요한 디자인은 피하기. 긴 번역 텍스트는 마지막 2줄만 표시 + 말줄임.
- 개발 시 브라우저 DevTools 디바이스 툴바에서 480×320 커스텀 사이즈로 작업, **최종 확인은 반드시 실물**.

## 3. 빌드 & 서빙: Python 백엔드가 정적 파일 제공

```
frontend/ (React + Vite) ── npm run build ──▶ frontend/dist/  ──▶ Pi의 백엔드가 / 로 서빙
```

- Pi에서 `npm run dev`(Vite dev 서버)를 돌리지 않습니다. **개발 PC에서 build → dist만 배포**. Pi에 Node.js 불필요.
- 백엔드(예: FastAPI/aiohttp 등)에서 `dist/`를 정적 마운트, SPA라면 알 수 없는 경로는 `index.html`로 fallback.
- Vite `base: "./"` 또는 `/`로 상대 경로 문제 방지. 빌드 산출물 경로를 백엔드와 합의.
- 같은 origin(`http://localhost:8000`)에서 페이지와 WebSocket을 같이 제공 → CORS 고민 없음.

## 4. WebSocket 상태 동기화

- **상태의 주인은 백엔드**(물리 버튼·MQTT·LED가 모두 백엔드에 있음 — `gpio-gpiozero.md` 6절). UI는 **표시 + 입력 전달**만.
- 패턴: 연결 직후 서버가 **전체 스냅샷** 전송 → 이후 변경 이벤트 push. UI 버튼 클릭은 `{"type":"button"}` 같은 **의도(intent)** 만 보내고, 화면 상태는 서버 응답으로만 바꿈(낙관적 업데이트 금지 → 버튼/화면 불일치 방지).

```ts
type State = "IDLE" | "REQUESTING" | "SPEAKING" | "END";
type ServerMsg =
  | { type: "snapshot"; state: State; deviceId: string; lang: string; lastText?: string }
  | { type: "state"; state: State }
  | { type: "caption"; text: string; final: boolean }
  | { type: "health"; throttled: string; tempC: number };
```

- **자동 재연결 필수**: 백엔드 재시작(systemd)되면 소켓이 끊김 → 지수 백오프(최대 2~3초)로 재연결, 끊긴 동안은 "연결 중…" 오버레이.
- 백엔드의 `/healthz`를 kiosk.sh가 기다리게 해서 첫 로딩 실패 화면 방지(`linux-systemd-deploy.md` 4.2).

## 5. 오프라인 대응 (인터넷 없음)

- **CDN 사용 금지**: Google Fonts, unpkg, 아이콘 CDN 등은 현장에서 로드 실패 → 레이아웃 깨짐/지연.
- 폰트는 **로컬 번들**: 한글 폰트(예: Pretendard, Noto Sans KR 등 라이선스 확인)를 `woff2`로 `src/assets`에 넣고 `@font-face`. 한글 폰트는 용량이 크므로 필요한 굵기 1~2개만, 가능하면 서브셋.
- 아이콘은 SVG 인라인 또는 npm 패키지로 번들.
- 분석 도구, 외부 에러 리포팅 SDK 등 네트워크 호출하는 코드 제거.
- `npm run build` 후 `dist/`를 **인터넷 끊은 PC에서 열어** 네트워크 탭에 외부 요청이 0인지 확인.

## 6. Pi 성능 고려

- Chromium도 LLM과 같은 CPU·메모리 대역폭을 씁니다(`../audio-ai/on-device-llm-inference.md` 9절). **무한 애니메이션·블러·그림자 남발 금지**. 깜빡임 표현은 CSS `opacity` 애니메이션 정도로 가볍게.
- 자막(caption) 업데이트를 토큰마다 렌더링하지 말고 100~200ms 단위로 묶어서 반영.

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] Vite 템플릿으로 480×320 고정 레이아웃 + 큰 버튼 1개 페이지 build → `python3 -m http.server`로 `dist/` 서빙 → Pi Chromium kiosk로 열기
- [ ] 실물 화면에서 버튼 크기를 자로 재보고(mm) 손가락으로 10회 연속 눌러 오탭 횟수 확인
- [ ] 로컬 한글 폰트 적용 후 Wi-Fi를 끄고 재부팅해도 폰트가 정상인지 확인
- [ ] 간단한 WebSocket 서버(파이썬)로 상태 문자열을 2초마다 push → 화면 반영 확인, 서버를 죽였다 살려 자동 재연결 확인
- [ ] 터치로 핀치 확대·스와이프 뒤로가기가 막혔는지 확인
