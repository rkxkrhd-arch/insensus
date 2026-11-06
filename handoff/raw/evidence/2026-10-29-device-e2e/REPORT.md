> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-141 기기 간 STT → MQTT → MT → TTS 실측 (발언권 없이)

## 결론

말 끝부터 듣는 단말의 TTS 첫 소리까지 중앙값은 6.18초입니다(5.05~8.12초, 18회).
지연의 87%는 듣는 단말(ssafy-03)에서 생깁니다. TTS 첫 구가 3.07초, MT가 첫 구를 내기까지가 2.35초입니다. STT는 0.76초, 단말 사이 MQTT는 약 12ms입니다.

18개를 보내 18개를 받았고 18개를 재생했습니다. 잃음, 겹침, 버림, 실패는 0입니다.

## 조건

| 항목 | 값 |
|---|---|
| 시각 | 2026-10-30 09:59:05 ~ 10:05:56, 세션 `e2e-20261030-095905` |
| 말하는 단말 | ssafy-01: 브로커(mosquitto, `/etc/mosquitto/conf.d/e111.conf`)와 STT(SenseVoice int8, Silero VAD, Kiwi 띄어쓰기, 프로필 pi, 스레드 2) |
| 듣는 단말 | ssafy-03: MT(Gemma 4 E2B, LiteRT-LM 0.13.1)와 TTS(Supertonic 3 int8, 44.1kHz, 스레드 4). 재생은 `pw-cat` → PipeWire 기본 출력 `USB Audio Device Analog Stereo`(유선)이고, e2e_start 줄에 남겼습니다 |
| 길 | `e111/v1/utterance/ssafy-01`, QoS 1, 메시지는 `control/pub.py make_utterance`, 보내기는 `control/node.py send_utterance`. 발언권 판정과 수신 거르기는 거치지 않습니다 |
| 코드 | Pi에서 돈 코드는 `d2fc0d7`(브랜치 `be-test/S15P31E111-141-device-e2e-demo`, origin/develop `83158b0` 위)입니다. 표는 `1538dbd`의 report.py로 만들었습니다. 그 뒤 커밋은 report.py와 시험만 바꿨습니다 |
| 입력 | 한국어 6문장(FLEURS ko 5개 + 팀 시험셋 ko42) × 3회 = 발언 18개. 정답과 md5는 `inputs/`에 있습니다. WAV를 20ms 블록으로 실시간처럼 STT에 넣고, 끝에 무음 1초를 더 넣습니다 |
| 패키지 | 두 단말 같음: sherpa-onnx 2.0.0, numpy 2.5.4, soundfile 0.14.0, PyYAML 6.0.3, kiwipiepy 0.24.1, paho-mqtt 2.1.0 |
| 모델 | ssafy-01은 HF에서 받았고 sha256이 맞았습니다. md5 셋(`model.int8.onnx`, `tokens.txt`, `silero_vad.onnx`)이 ssafy-03과 같습니다 |
| 시계 | 두 단말 모두 NTPSynchronized=yes입니다. ping으로 잰 시계 차는 듣는 쪽이 9.4ms 늦습니다(−20.7~1.6ms, 52개) |
| 망 | SSAFY_202 Wi-Fi입니다. 실측 중 끊김은 ssafy-03의 10:00:16.2~10:00:19.1 한 번이고, 발언 3과 4 사이라 걸친 발화는 0개입니다 |

## 구간 표

단위는 ms입니다. 같은 단말 안은 `mono_ns`로, 단말 사이는 `wall_ms`(NTP)로 뺐습니다. 원본은 `report/table.md`, `report/rows.jsonl`에 있습니다.

| 구간 | 중앙값 | 범위 | 회수 | 비율 |
|---|---:|---:|---:|---:|
| 말 끝 → STT 결과 (VAD 0.5초 무음 대기 포함) | 761 | 720 ~ 847 | 18 | 12% |
| STT 결과 → publish | 0 | 0 ~ 1 | 18 | 0% |
| publish → 받음 (NTP 시계) | 3 | −3 ~ 23 | 18 | 0% |
| publish → 받음 (ping RTT/2, 시계 안 씀) | 12 | 5 ~ 23 | 52 | (교차 확인) |
| 받음 → MT 시작 (앞 발화 대기) | 0 | 0 ~ 0 | 18 | 0% |
| MT 시작 → 첫 조각 | 1265 | 1247 ~ 2055 | 18 | |
| MT 시작 → 첫 구를 TTS에 | 2347 | 1751 ~ 3962 | 18 | 38% |
| 첫 구 → TTS 첫 소리 | 3072 | 2266 ~ 4648 | 18 | 50% |
| 받음 → TTS 첫 소리 | 5402 | 4286 ~ 7288 | 18 | 87% |
| **말 끝 → TTS 첫 소리 (NTP)** | **6184** | **5047 ~ 8123** | **18** | 100% |
| 말 끝 → TTS 첫 소리 (단말 사이를 RTT/2로) | 6190 | 5056 ~ 8133 | 18 | |
| MT 시작 → 번역 끝 | 8393 | 5503 ~ 9996 | 18 | |
| TTS 첫 소리 → pw-cat 띄움 | 5 | 1 ~ 12 | 18 | |
| pw-cat 스트림 열기 + 장치 지연 + 재생 중 틈 (위 한계) | 1191 | 50 ~ 3813 | 18 | |
| TTS 소리 길이 / 그중 말소리 | 6.18 s / 4.00 s | 5.05~8.24 / 3.52~6.04 | 18 | |

- 귀에 닿는 첫 소리는 위 6.18초보다 약 0.25초 늦습니다. pw-cat을 띄우는 데 5ms, 앞에 넣는 무음이 0.2초, 스트림 열기와 장치 지연이 50ms 이하입니다.
- 시계 교차 확인: NTP로 잰 publish → 받음(3ms)은 시계 차(−9.4ms)만큼 작게 나옵니다. 3 + 9.4 ≈ 12ms로 ping RTT/2와 맞습니다. 전체 구간은 NTP 값과 RTT 값이 6ms 안에서 같습니다(6184 대 6190).
- 첫 라운드만 MT 첫 조각이 느립니다. 라운드별 중앙값은 1749 / 1261 / 1264ms이고, 전체로는 6441 / 5757 / 5858ms입니다.

문장별 "말 끝 → TTS 첫 소리" 중앙값(3회)과 첫 구:

| 문장 | 중앙값 | 첫 구 | STT 결과 |
|---|---:|---|---|
| fleurs-ko04 | 5095 | However, | 그래도 관계자의 조언을 듣고 … 기울여야합니다. |
| fleurs-ko02 | 5167 | However, | 하지만 여전히 새해에는 공룡처럼 … 많습니다. |
| fleurs-ko01 | 5374 | One day, | 어느 날 날개를 접을 수 없는 곤충은 잠자리 리 아 파리밖에 없. |
| fleurs-ko03 | 6419 | Immediately after the skirmish, | 교전이 발한 직후 영국은 독일에 대한 해상 봉쇄 시작한다. |
| fleurs-ko05 | 7567 | Parisians have a reputation for being self-centered, | 파리 사람들은 자기 중심 심적이고 … 평판이 있습니다. |
| ko42 | 7877 | After the home concrete pouring is finished, | 홈크리트 타설이 끝나면 … 회 지 판을 해 주세요. |

## 병목

1. **TTS 첫 구 (3.07초, 50%)**
   - 첫 구가 길수록 늦습니다. ko42의 첫 구는 45자이고 4.1~4.6초가 걸렸습니다. "However,"(8자)는 2.4~2.9초입니다(`report/rows.jsonl`, `raw/ssafy-03/ssafy-03.jsonl`의 `tts_first_in.extra.clause`).
2. **MT가 첫 구를 내기까지 (2.35초, 38%)**
   - 첫 조각까지는 늘 약 1.26초입니다(Gemma prefill). 그 뒤는 첫 쉼표가 얼마나 늦게 나오느냐에 달립니다. ko05는 첫 쉼표가 늦어 3.4~4.0초가 걸렸습니다.
3. **재생 중 틈 (의견, 추정)**
   - "pw-cat 스트림 열기 + 장치 지연 + 틈"은 ko01·ko02·ko04에서 2.2~3.8초입니다. 같은 값이 ko03·ko05·ko42에서는 50~190ms입니다.
   - 최소값 50ms를 스트림 열기와 장치 지연으로 보면, 나머지는 다음 구를 기다린 틈입니다.
   - 첫 구가 짧은 문장에서 큽니다. 첫 구 소리가 다 나간 뒤에도 다음 구가 아직 준비되지 않았다는 뜻입니다.
   - `listener.py`는 MT 조각을 읽다가 구가 생기면 같은 스레드에서 TTS를 끝까지 돌립니다. 그동안 MT 진행이 멈춥니다(AI 팀 참고 구현 `ai/tools/check_e2e.py`와 같은 순서). 구마다 시각은 남기지 않았으므로 추정입니다.
4. **Supertonic 뒤 무음**
   - 소리 6.18초 가운데 말소리는 4.00초입니다. 구마다 0.5~0.65초의 뒤 무음이 남습니다. 첫 소리 시각에는 영향이 없지만, 말이 끝나는 시각은 그만큼 늦어집니다.
5. **STT와 단말 사이 망은 병목이 아닙니다.**
   - STT 0.76초 가운데 0.5초는 VAD가 문장 끝을 정하려고 기다리는 시간입니다(`vad_min_silence_s`). 망은 약 12ms입니다.

다음에 손볼 곳(의견, 이 스토리 범위 밖): MT와 TTS를 다른 스레드로 나누기(B), 첫 구 길이 기준 조정(AI의 `split_clauses min_chars`), pw-cat 앞 무음 0.2초 줄이기(B), Supertonic 구 뒤 무음 자르기(AI).

## 문제와 고친 것

| 문제 | 고친 것 | 커밋 |
|---|---|---|
| mock 점검에서 모든 발화가 실패로 남음. `play_done` 줄에서 `lead_s` 이름이 둘(pw-cat 앞 무음, 소리의 앞 무음) | pw-cat 쪽을 `out_lead_s`로 | `c10625b` |
| 노트북 mosquitto에서 ping 왕복이 43ms. 브로커가 PUBACK을 보낸 직후 다음 작은 패킷을 Nagle로 붙잡음. 브로커 `set_tcp_nodelay true`면 0.7ms, 클라이언트 NODELAY는 효과 없음 | 도구만 쓰는 ping·pong·recv ack를 QoS 0으로. 발화는 계약대로 QoS 1. 팀 설정 `infra/scripts/mosquitto/e111.conf`에 `set_tcp_nodelay`가 없음(인프라에 넘길 발견) | `c10625b` |
| `out_start`를 첫 조각을 파이프에 다 쓴 시각으로 재면, 조각이 64KB보다 클 때 재생 중간 시각이 됨 | pw-cat을 띄운 시각과 끝난 시각을 따로 남김 | `c10625b` |
| 에너지 기준(최대보다 30dB 안쪽) 말 끝이 바닥 잡음 때문에 파일 끝으로 밀림. ko03은 9.22 대 7.12초, ko05는 7.32 대 6.03초, ko01은 4.62 대 4.04초 | STT와 같은 Silero VAD로 정함. 두 값을 다 `speech_end` 줄에 남김 | `bd12974` |
| ssafy-01에 진행자 node가 Client ID `ssafy-01`로 붙어 있음. 같은 ID로 붙으면 브로커가 먼저 붙은 쪽을 끊음(`control/pub.py` ⚠️) | 도구는 Client ID만 `<단말>-e2e`. sender와 토픽은 단말 번호 그대로 | `2c337d3` |
| develop `-139`가 `KEEPALIVE`를 `control/node.py`에서 `control/settings.py`로 옮김(rebase 뒤 import 오류) | `control.settings`에서 가져옴 | `d2fc0d7` |
| ping RTT가 최대 4072ms이고, 그때 시계 차가 +2018ms로 튐 | 시계 차는 RTT가 중앙값×2 이하인 ping으로만 냄 | `07a76d3` |
| Wi-Fi가 AP 쪽에서 자주 끊김(조율 세션 10/30) | report `--wifi`가 journalctl의 DISCONNECTED부터 새 IP lease까지 걸친 발화와 ping을 표시. 위 RTT 4072ms·1880ms(#18·#19)가 ssafy-03 10:00:16.2~10:00:19.1 끊김과 겹침 | `1538dbd` |
| Pi 세 대가 08:44에 다시 켜져 브로커가 꺼져 있었음. Pi 일반 사용자 PATH에 `/usr/sbin`이 없어 `mosquitto: command not found` | 이 세션이 09:57:43에 보이는 창에서 `/usr/sbin/mosquitto -c /etc/mosquitto/conf.d/e111.conf -d`로 띄움(어제와 같은 명령). 진행자 node는 띄우지 않음. 조율 세션 데모 세 창은 08:35에 ssh가 이미 끊겨 있어 Ctrl+C를 보내지 않음 | (Pi 작업) |
| 지시는 "ssafy-03 → ssafy-01 rsync -L"이었으나, ssafy-03에서 다른 실측이 돌던 중이었음 | ssafy-01이 HF에서 직접 받아 sha256 확인, 뒤에 md5 셋을 ssafy-03과 대조해 같음 | (Pi 작업) |

STT 품질(이 스토리 범위 밖, 본 대로):
- ko01은 끝에 무음 1초를 넣어도 "없습니다"가 "없."으로 잘립니다. VAD 끝(4.04초)이 에너지 끝(4.62초)보다 0.58초 이릅니다. 작게 끝나는 "습니다"를 VAD(문턱 0.35)가 놓친 것으로 보입니다(`raw/ssafy-01/stt_smoke.txt`).
- ko42는 STT가 크게 틀립니다("홈크리트", "회 지 판"). 그래서 MT도 "home concrete", "the mold"로 틀립니다. CER은 세지 않았습니다.

## AC 대조

| AC | 결과 |
|---|---|
| ssafy-01(브로커 + STT)과 ssafy-03(MT + TTS)을 명령 하나씩으로, 발언권 없이 `e111/v1/utterance/<단말>`로 주고받음 (QoS 1, 계약 형식) | 됨. 명령은 `scripts/run-plan.md` 3·4번. 형식은 `make_utterance`, 받는 쪽은 `check_utterance`를 통과해 버림 0 |
| 발화마다 구간별 시각을 JSON 줄로: 말 끝 → STT, publish → 받음(NTP, RTT 교차), MT, TTS 첫 소리, 전체 | 됨. 단말별 원본은 `raw/*/ssafy-0N.jsonl`(contract/eventlog 형식), 발화별 구간은 `report/rows.jsonl` |
| 6문장 × 3회 이상, 구간별 중앙값·범위 표와 원본 로그 | 됨. 18회, 위 표와 `report/` |
| 소리는 ssafy-03 USB 사운드카드(유선) | 됨. 기본 출력 `USB Audio Device Analog Stereo`(wpctl, e2e_start 줄). 귀로 들었는지는 아래 「확인하지 않은 것」 |
| 로그를 세는 부분은 단위 테스트 | 됨. `backend/tools/e2e_demo/tests/test_e2e_report.py` 22개. backend 전체 683개 통과(numpy 없는 환경, CI와 같음) |

## 확인하지 않은 것

- 사람이 이어폰으로 소리를 들었는지, 재생 중 틈이 실제로 들리는지 확인하지 않았습니다. 틈은 숫자로만 추정했습니다. WAV 18개는 `raw/ssafy-03/wav/`에 있습니다.
- PipeWire → USB 사운드카드의 장치 지연은 따로 재지 않았습니다. "스트림 열기 + 장치 지연"의 위 한계는 최소값 49.8ms입니다.
- ping RTT 이상치 가운데 #33~#36과 #51~#52(107~302ms)는 journal에 끊김이 없습니다. 원인은 확인하지 않았습니다.
- 발화 recv ack RTT/2(중앙값 17ms)와 ping RTT/2(12ms)의 차이 5ms가 브로커 Nagle 때문인지 확인하지 않았습니다.
- 첫 라운드가 느린 이유(Gemma warmup 뒤에도 남는 예열)를 확인하지 않았습니다.
- ssafy-03의 CPU 온도와 클럭(스로틀)을 보지 않았습니다.
- 진짜 마이크(ALSA 버퍼, B의 audio_in)를 거치지 않았습니다. WAV를 20ms 블록 실시간으로 넣었습니다.
- en → ko 방향은 재지 않았습니다.
- ko42.wav의 녹음 크기 정규화 여부(최대 −22dBFS)를 확인하지 않았습니다.

## 파일

- `raw/ssafy-01/ssafy-01.jsonl`, `raw/ssafy-03/ssafy-03.jsonl`: 계측 로그 원본
- `raw/ssafy-03/wav/`: 듣는 쪽이 낸 소리 18개
- `raw/*/wifi.log`: journalctl의 Wi-Fi 줄(08:40부터)
- `raw/ssafy-01/stt_smoke.txt`: 설치 뒤 STT 확인(6문장, VAD 끝 대 에너지 끝)
- `report/`: `table.md`, `rows.jsonl`, `counts.json`. 다시 만들려면 `cd backend && python -m tools.e2e_demo.report raw/ssafy-01/ssafy-01.jsonl raw/ssafy-03/ssafy-03.jsonl --wifi raw/ssafy-01/wifi.log raw/ssafy-03/wifi.log --out report`
- `scripts/`: 설치(`install-ssafy-01.sh`), 배치(`deploy-ssafy-03.sh`), STT 확인(`stt_smoke.py`), 실측 순서(`run-plan.md`)
- `inputs/`: 정답 `sentences.tsv`, WAV md5

DONE
