# 오프라인 한↔영 실시간 통역 시스템 — 문서 인덱스

> 온디바이스 AI(Raspberry Pi 5) 기반, 진행자 1 : 참여자 N 무전기형 통역. 기업: 오니온AI. 기간: 2026-10-12 ~ 11-30, 6명.

## 처음 온 사람이 읽는 순서 (약 1시간)

0. [05-plan/dev-env.md](05-plan/dev-env.md) — 개발 환경 설치: 사람이 할 일과 매일 워크트리 작업. Claude에게 넣을 지시문은 [05-plan/dev-env-claude.md](05-plan/dev-env-claude.md)
1. [01-requirements/spec-summary.md](01-requirements/spec-summary.md) — 명세서 정리 (요구사항 ID)
1. [GLOSSARY.md](GLOSSARY.md) — 팀 공용 용어 (발언·발화·회수 등). 문서와 코드는 이 용어를 따른다
2. [meetings/2026-10-mentoring-01.md](meetings/2026-10-mentoring-01.md) — 멘토 답변과 설계 반영
3. [05-plan/roadmap.md](05-plan/roadmap.md) — 주차별 계획, 마일스톤, 역할
4. [05-plan/risk-register.md](05-plan/risk-register.md) — 지금 가장 위험한 것
5. 자기 트랙 문서 (아래 표)

## 조사로 확인한 핵심 사실 (2026-10-12)

| # | 사실 | 영향 | 근거 문서 |
|---|---|---|---|
| 1 | gemma-translator는 실재하며 명세 스택(Gemma 4 E2B + LiteRT-LM + Moonshine + moonshine-voice + React)과 일치한다. 다만 **2인·1화면 데모**라 MQTT, 1:N, 발언권, GPIO, 용어집, 스트리밍 TTS는 모두 새로 만들어야 함 | 포크는 "동작하는 참고 구현"으로 쓴다 | [tech/gemma-translator.md](02-research/tech/gemma-translator.md) |
| 2 | 원본 `setup.sh`는 그대로 실행하면 실패하고(해시 미포함), 고정 의존성이 **Python 3.12+** 를 요구한다 → Trixie 기반 OS | W1 이식 첫 작업 | [tech/porting-checklist.md](02-research/tech/porting-checklist.md) |
| 3 | Pi 5 CPU 공식 벤치: Gemma 4 E2B **decode 약 8 tok/s**, prefill 약 133 tok/s → 문장 전체 번역은 1~2초 안에 끝나지 않음 | **"번역 첫 음성 2초 이내"로 목표 재정의를 멘토와 협의**. 스트리밍, 짧은 프롬프트, 용어집은 해당 문장에 나오는 항목만 주입 | [tech/litert-lm-gemma4.md](02-research/tech/litert-lm-gemma4.md), [papers/README-mt.md](02-research/papers/README-mt.md) |
| 4 | Moonshine 한국어 모델은 있지만 **비스트리밍·비상업 라이선스**이고 Pi 5 속도 수치가 없다 | W1 실측 → ADR | [tech/asr-moonshine.md](02-research/tech/asr-moonshine.md) |
| 5 | **Kokoro에는 한국어 음성이 없다.** 영→한 방향은 다른 TTS가 필요 | W1 비교 → ADR | [tech/tts-options.md](02-research/tech/tts-options.md) |
| 6 | 잡음·무음 입력 시 ASR 할루시네이션은 논문으로 확인된 문제이고, VAD + 할루시네이션 문구 필터로 크게 줄일 수 있다 | 멘토의 최우선 리스크(소음) 대응 근거 | [papers/README-speech.md](02-research/papers/README-speech.md) |
| 7 | Pi 5 내장 Wi-Fi AP의 동시 접속 한도는 **공식 수치가 없다** (비공식 약 14대) | W1에 10대 실측 | [cs/network/wifi-softap.md](03-cs/network/wifi-softap.md) |
| 8 | MQTT Keep Alive K초 → 끊김 감지 0.5K~1.5K초. 멘토 기준(약 10초, 3회)에는 K=6 또는 앱 하트비트 3초 × 3회 | 프로토콜 설계 입력값 | [cs/network/mqtt-deep-dive.md](03-cs/network/mqtt-deep-dive.md) |
| 9 | Pi 5에는 3.5mm 잭과 아날로그 마이크 입력이 없다 → USB 오디오. USB-PD 5A 전원이 아니면 USB 전류가 600mA로 제한 | 구매 목록, 전원 설계 | [cs/system/raspberry-pi5-power-thermal.md](03-cs/system/raspberry-pi5-power-thermal.md) |

## 트랙별 읽을거리

| 트랙 | CS 학습 | 기술 조사 | 논문 |
|---|---|---|---|
| ① 네트워크·프로토콜 + 백엔드 뼈대 (상해) | [03-cs/network/](03-cs/network/README.md), [03-cs/backend/](03-cs/backend/README.md) | — | — |
| ② MT (권준선) | [on-device-llm-inference](03-cs/audio-ai/on-device-llm-inference.md) | [gemma-translator](02-research/tech/gemma-translator.md), [litert-lm-gemma4](02-research/tech/litert-lm-gemma4.md), [porting-checklist](02-research/tech/porting-checklist.md) | [README-mt](02-research/papers/README-mt.md) |
| ③ ASR·오디오 (차서영) | [digital-audio-basics](03-cs/audio-ai/digital-audio-basics.md), [speech-pipeline-latency](03-cs/audio-ai/speech-pipeline-latency.md) | [asr-moonshine](02-research/tech/asr-moonshine.md), [audio-frontend](02-research/tech/audio-frontend.md) | [README-speech](02-research/papers/README-speech.md) |
| ④ TTS·재생 (차서영) | [digital-audio-basics](03-cs/audio-ai/digital-audio-basics.md) | [tts-options](02-research/tech/tts-options.md) | [README-speech](02-research/papers/README-speech.md) |
| ⑤ 프론트엔드 (이승현) | [frontend-kiosk-ui](03-cs/system/frontend-kiosk-ui.md), [websocket-local](03-cs/network/websocket-local.md) | — | — |
| ⑥ 백엔드 가장자리 (이정범) / 인프라 (손정민) | [03-cs/backend/](03-cs/backend/README.md), [03-cs/system/](03-cs/system/README.md) | [porting-checklist](02-research/tech/porting-checklist.md) | — |
| 발표·기획 | — | [planning-background-stats](02-research/planning-background-stats.md) | — |

## 폴더 구조

| 폴더 | 내용 |
|---|---|
| `01-requirements/` | 명세서 원본, 구조화 정리, 요구사항 추적표 |
| `02-research/tech/` | 사용할 기술·모델·레포 조사 (출처 링크, ❓ = 확인불가) |
| `02-research/papers/` | 논문 1편 = 1파일 (`asr-` `noise-` `tts-` `mt-` `llm-` `eval-`) |
| `03-cs/` | 트랙별 CS 학습 노트 + 실습 체크리스트 |
| `04-architecture/` | 설계 문서, ADR (W1부터 작성) |
| `05-plan/` | 로드맵, 리스크, 테스트 계획 |
| `meetings/` | 매주 금요일 멘토링 기록 |

## 작성 규칙

- 수치·버전에는 출처 URL을 붙이고, 확인하지 못한 것은 `❓ 확인불가`로 표시한다.
- Pi에서 직접 잰 값은 `(실측 YYYY-MM-DD, 단말 ID)`를 붙여 조사값과 구분한다.
- 멘토 결정이 바뀌면 `meetings/` → `traceability.md` → `roadmap.md` 순으로 반영한다.
