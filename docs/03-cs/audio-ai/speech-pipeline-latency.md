# 음성 파이프라인 지연 — 예산 짜기, 측정하기, 동시성 모델 고르기

> 작성일: 2026-10-12 · 대상 트랙: ASR, MT, TTS, 백엔드 (전원 필독)

## 1. "지연"부터 정의하자

"1~2초"라는 목표는 정의 없이는 측정도 못 합니다. 팀 합의안(제안):

| 지표 | 시작 | 끝 | 용도 |
|---|---|---|---|
| **E2E first-audio** (주 지표) | 화자 발화 **종료**(마지막 음성 샘플 시각) | 청자 이어폰에서 **첫 번역 음성 샘플 재생** | 사용자가 느끼는 지연 |
| E2E full | 발화 종료 | 번역 음성 재생 **종료** | 긴 문장 체감 |
| 구간별 지연 | 각 단계 입력 시각 | 출력 시각 | 병목 찾기 |

"발화 시작부터"로 재면 말이 긴 사람일수록 지연이 커 보이므로 **발화 종료 기준**을 권장합니다.

## 2. 지연 예산 (budget) 분해

```
[화자 장치]                                      [청자 장치]
말 끝 ─ VAD endpoint ─ ASR ─ MQTT publish ─▶ 브로커 ─▶ 수신 ─ MT TTFT ─ 첫 청크 decode ─ TTS 첫 청크 ─ 재생 버퍼 ─ 소리
```

> 번역(MT)을 화자 쪽에서 할지 청자 쪽에서 할지는 아키텍처 결정사항입니다. 아래 표는 구간의 합만 다룹니다.

| 구간 | 무엇이 시간을 먹나 | 예상치 | 근거/상태 |
|---|---|---|---|
| ① VAD endpoint delay | "말이 끝났다"고 판정하기까지 **기다리는 무음 길이** | 설정값 그대로 (예: 300~700ms) | **설계 파라미터**. 짧으면 말 중간에 끊김 |
| ② ASR | 발화 전체(또는 마지막 청크) 처리 | ❓ 측정 필요 | Moonshine README는 "말하는 동안 미리 처리"하는 스트리밍 최적화를 언급 — https://github.com/moonshine-ai/moonshine |
| ③ 네트워크 (MQTT) | 로컬 Wi-Fi/LAN 왕복 | 수~수십 ms 예상 ❓ | 로컬망이라 보통 작지만 Wi-Fi 혼잡 시 튐 |
| ④ MT TTFT | 프롬프트 prefill | ≈ 0.6~0.8s (80토큰 가정) | `on-device-llm-inference.md` 7절 |
| ⑤ 첫 청크 decode | 첫 구/문장 경계까지 토큰 생성 | 6토큰 가정 시 ≈ 0.7s (8~9 tok/s) | 같은 문서 |
| ⑥ TTS 첫 청크 | 첫 청크 합성 | ❓ 측정 필요 | 모델·언어별 상이 |
| ⑦ 재생 버퍼 | 출력 장치 버퍼 | 수십 ms | `digital-audio-basics.md` 3절 |

**합산 감각**: ①0.5 + ②? + ③0.05 + ④0.7 + ⑤0.7 + ⑥? + ⑦0.05 ≈ **2초 + ASR + TTS**.
→ 1~2초 목표는 **스트리밍 없이는 불가능**, 스트리밍을 해도 빠듯합니다. 줄일 수 있는 레버:

| 레버 | 효과 | 대가 |
|---|---|---|
| VAD 무음 기준 단축 | ① 직접 감소 | 말 중간 쉼에서 잘림 |
| **버튼(push-to-talk)으로 발화 종료** | ①을 거의 0으로 | UX 변경 (우리는 버튼이 있으므로 검토 가치 큼) |
| ASR 스트리밍(말하는 동안 처리) | ② 감소 | 구현 복잡도 |
| 프롬프트 단축 | ④ 감소 | 번역 지시가 약해짐 |
| 번역문만 출력하게 강제 | ⑤ 감소 | 없음 — **반드시 할 것** |
| 쉼표/구 단위 TTS 청크 | ⑤⑥ 감소 | 억양 부자연 |
| LLM 스레드/affinity 튜닝 | ④⑤ 경합 감소 | 실험 필요 |

VAD 참고: Silero VAD는 8kHz/16kHz 지원, "30ms 이상 청크 1개를 CPU 1스레드에서 1ms 미만에 처리" — https://github.com/snakers4/silero-vad . 즉 VAD 연산 자체는 무시할 만하고, **지연은 '무음을 얼마나 기다리느냐'라는 설정**에서 나옵니다.

## 3. 타임스탬프 계측

### 3.1 원칙
- **monotonic clock**으로 구간을 잰다: `time.monotonic_ns()` / `time.perf_counter_ns()`. 벽시계(`time.time()`)는 NTP 보정·수동 변경으로 뒤로 갈 수 있음.
- 단, monotonic 값은 **장치 간 비교 불가**(장치마다 기준점이 다름).
- 모든 메시지에 `utt_id`(발화 ID)를 붙여 단계별 로그를 나중에 join 할 수 있게 한다.

```python
# 각 단계에서 한 줄 JSON 로그 (journald로 수집 → 나중에 utt_id로 묶기)
log.info(json.dumps({"utt_id": uid, "stage": "asr_done", "mono_ns": time.monotonic_ns(),
                     "wall_ns": time.time_ns(), "device": DEVICE_ID}))
```

MQTT 페이로드에도 이전 단계 타임스탬프를 실어 보내면 수신 측에서 바로 계산 가능:

```json
{"utt_id":"A-000123","src":"ko","text":"...","t":{"speech_end":..., "asr_done":...}}
```

### 3.2 장치 간 시계 동기화 문제 (오프라인)

- 인터넷이 없으면 **공용 NTP 서버를 못 씀**. 부팅 직후 시계는 RTC 배터리가 없으면 마지막 저장 시각 근처일 수 있음. Pi 5에는 RTC가 있지만 **외부 배터리가 있어야 유지**됨 — "Real-time clock (RTC), powered from external battery" (https://www.raspberrypi.com/products/raspberry-pi-5/).
- 장치 A의 `wall_ns`와 장치 B의 `wall_ns`를 빼면 **시계 오차가 그대로 지연에 섞입니다.**

해결책 3가지 (쉬운 순):

| 방법 | 방식 | 정확도 | 비고 |
|---|---|---|---|
| **A. 한 장치에서 측정** | 화자/청자를 같은 Pi로 루프백(자기가 말하고 자기가 듣는 테스트 모드) | 정확 (같은 monotonic 시계) | **1순위 권장**. 네트워크 구간은 브로커 왕복으로 포함됨 |
| **B. 상대 시간만** | 각 장치 내부 구간(ASR 처리, MT 처리, TTS 처리)만 monotonic으로 재고, 네트워크는 RTT/2로 추정 | 구간별은 정확, 네트워크는 추정 | MQTT ping-pong으로 RTT 측정 |
| **C. 로컬 시계 동기화** | 모더레이터(또는 브로커) 장치를 chrony **로컬 NTP 서버**로, 나머지를 클라이언트로 | LAN에서 ms 이하~수 ms 수준 기대 ❓(환경 의존) | 인터넷 없이도 **장치끼리 시계를 맞출 수 있음**. 절대 시각은 틀려도 서로는 일치 |

C안 chrony 설정 스케치 (chrony.conf 지시어: `local`, `allow`, `server` — https://chrony-project.org/documentation.html):

```conf
# 모더레이터 /etc/chrony/chrony.conf (발췌)
local stratum 10          # 상위 NTP 없이도 자기 시계를 기준으로 서비스
allow 192.168.50.0/24     # 우리 LAN 대역

# 각 디바이스
server 192.168.50.1 iburst
makestep 1 -1             # 오차가 1초 넘으면 즉시 맞춤(기본은 처음 몇 번만) — 정책은 팀 판단
```

- Pi OS 기본 시간 동기화 데몬은 `systemd-timesyncd`인 경우가 많고, chrony를 설치하면 timesyncd는 비활성화된다는 포럼 답변이 있음 — https://forums.raspberrypi.com/viewtopic.php?f=63&t=256726 (공식 문서 확인 ❓). `timedatectl status`로 현재 상태 확인.
- `chronyc tracking`, `chronyc sources -v`로 오프셋 확인 후, **측정 리포트에 오프셋 수치를 함께 기록**하세요.

### 3.3 분석
- 단계별 지연의 **평균이 아니라 p50/p90/max**를 보세요. 사용자 불만은 꼬리(p90)에서 나옵니다.
- 같은 문장 세트(예: 한국어 20문장, 영어 20문장)를 **녹음 파일로 재생 입력**하면 사람 발화 편차 없이 비교 가능.

## 4. 동시성 모델: asyncio vs 스레드 vs 프로세스

### 4.1 GIL 한 줄 요약
CPython은 **GIL(Global Interpreter Lock)** 때문에 한 프로세스 안에서 **파이썬 바이트코드는 한 번에 한 스레드만** 실행합니다. 단 C 확장(NumPy, ONNX Runtime, LiteRT 등)은 무거운 연산 동안 GIL을 놓는 경우가 많아 스레드로도 병렬 실행이 됩니다. **라이브러리마다 GIL을 놓는지는 다르므로 실측이 필요**합니다(❓ LiteRT-LM Python의 GIL 해제 여부 미확인).

### 4.2 비교

| 모델 | 잘 맞는 일 | 우리 프로젝트에서 |
|---|---|---|
| **asyncio** | I/O 대기 많은 일 (HTTP, WebSocket, MQTT) | **백엔드 이벤트 루프**: UI WebSocket, MQTT, 상태 머신 |
| **threads** | 블로킹 I/O, GIL 놓는 C 라이브러리 호출, 오디오 콜백 | 오디오 입출력, 재생 큐 소비자 |
| **processes** | CPU 무거운 순수 파이썬, 장애 격리, 메모리 분리 | **모델별 워커 프로세스**(ASR / MT / TTS) |

### 4.3 권장 구조 (제안)

```
┌──────────── backend (asyncio 메인 프로세스) ────────────┐
│ HTTP/WS(UI) · MQTT client · 버튼/LED 상태머신 · 오디오 I/O 스레드 │
└──────┬──────────────┬──────────────┬──────────────────┘
       │ multiprocessing Queue / 로컬 소켓
  [ASR 워커 프로세스] [MT 워커 프로세스] [TTS 워커 프로세스]
   (모델 상주)         (모델 상주, 스트리밍)  (모델 상주)
```

모델을 별도 프로세스로 두는 이유:
1. **GIL 회피**: 모델의 파이썬 전처리/후처리가 이벤트 루프를 막지 않음.
2. **장애 격리**: LLM이 OOM/세그폴트로 죽어도 백엔드·LED·UI는 살아서 "오류" 상태를 표시하고 워커만 재시작.
3. **CPU 배분 제어**: 프로세스별 `os.sched_setaffinity()`/`taskset`, `nice`로 오디오·UI 우선순위 확보.
4. **모델 로드 1회**: 워커가 부팅 시 모델을 로드해 상주 → 요청마다 로드 비용 없음.

asyncio에서 블로킹 호출을 해야 할 때는 `await loop.run_in_executor(executor, fn, ...)` 또는 `asyncio.to_thread(fn, ...)`를 쓰고, **이벤트 루프 안에서 직접 모델을 호출하지 마세요**(그동안 WebSocket·MQTT·버튼 처리가 모두 멈춤).

### 4.4 프로세스 간 데이터
- 텍스트(ASR 결과, 번역 청크): `multiprocessing.Queue`로 충분.
- 오디오(TTS 출력 PCM): 문장당 수십~수백 KB(24kHz float32 1초 = 96KB). Queue로도 충분하지만 pickle 비용이 신경 쓰이면 int16으로 보내거나 `shared_memory` 사용.
- 취소(버튼 재클릭 = cancel) 신호: 워커가 생성 루프 중간에 확인할 수 있게 `multiprocessing.Event` 같은 플래그를 두고 **토큰/청크마다 체크**.

## 5. CPU 경합 — 숨은 지연 원인

- 4코어에서 LLM(4스레드) + ASR + TTS + Chromium + 오디오 콜백이 동시에 돌면 **모두 느려집니다**. 벤치마크 수치(단독 실행)는 상한일 뿐.
- 대표 시나리오: A가 말하는 중(ASR 실행) + 직전 문장 번역(LLM) + 그 이전 문장 TTS가 동시에 겹침.
- 대응: LLM 스레드 수 축소, 오디오 스레드 우선순위 상향, 동시에 하나의 LLM 요청만 처리(큐잉), TTS 재생 큐 drop 정책.
- 스로틀링까지 겹치면 더 느려지므로 `vcgencmd get_throttled`를 지연 로그와 함께 기록(`../system/raspberry-pi5-power-thermal.md`).

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] 3.1의 JSON 로그 함수를 만들어 "녹음 시작/종료 → 가짜 ASR(sleep 0.3) → 가짜 MT → 가짜 TTS" 파이프라인에서 구간별 ms 출력
- [ ] 로컬 Mosquitto(또는 팀 브로커)로 같은 장치에서 publish→subscribe 왕복 100회 RTT 측정, p50/p90 계산
- [ ] `timedatectl status`로 현재 시간 동기화 서비스 확인
- [ ] (장치 2대 가능 시) 한 대를 `local stratum 10` chrony 서버로, 다른 하나를 클라이언트로 설정 후 `chronyc tracking`의 offset 확인
- [ ] asyncio 루프에서 `time.sleep(2)`(블로킹)와 `await asyncio.to_thread(time.sleep, 2)`를 각각 호출하며, 동시에 0.1초마다 찍는 heartbeat 태스크가 멈추는지 관찰
- [ ] `stress-ng --cpu 4`를 켠 상태에서 `digital-audio-basics.md` 7절 녹음 코드의 overflow(status) 횟수가 늘어나는지 확인
