> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# Pi 제원·상태 보고 인프라 계획 (2026-11-06)

기준: origin/develop `66fe017`. 계획만 쓴다. 코드 수정·커밋·push·MR·Jira 쓰기·Pi 접속을 하지 않았다. EC2 에도 접속하지 않았다.
읽은 것: 저장소, 워크트리 넷(-183 `c315247`, -65 `a9bb845`, -62 `a8e955c`, -67 `fb07a1f`), Jira 읽기, GitLab API 읽기.
경로: `evidence/`·`decisions/`·`tickets/` 는 `~/1557591/job/projects/S15P31E111/` 아래다. `Downloads/` 는 `/mnt/c/Users/SSAFY/Downloads/` 다. 「11/05 기록」 = `Downloads/2026-11-05-오프라인-실기기-시험.md`. 「자산」 = `~/orca/workspaces/1557591/e111-portfolio-assets/job/projects/S15P31E111/`. 「옛 SRS」 = `git show c3be2bb^:docs/01-requirements/srs.md`.
표기: 「의견」 = 근거 없는 판단. 「계산」 = 근거 값에서 계산한 값. 「노트북」 = WSL2 값이고 Pi 값이 아니다. `[R..]` = 11절 끝 출처 번호.

## 1. 결론과 추천안

1. 세 뜻 모두 같은 부품이 필요하다. 단말에 값을 남기는 수집기 하나와 모아서 보고서를 내는 도구 하나다. 다른 것은 시작 신호뿐이다 (의견).
2. **추천: 「실행 1회 = 시험 회차」(안 3)를 단위로 삼고, 발화별 표(안 2, -183)를 보고서에 합친다.** CI(안 1)는 나중에 시작 신호로만 더한다.
3. 이유: 지금 CI 는 EC2 Docker 러너에서만 돈다. Pi 값을 못 잰다. `pi5` 러너는 없고 `eval-mt-pi` 는 한 번도 안 돌았다 (3.3절).
4. 구조: 수집기는 표준 라이브러리만 쓰고 네트워크를 쓰지 않는다. `~/e111-runs/` 에 남긴다. 노트북이 ssh 로 모은다. apt·pip 추가가 없다.
5. **오프라인 잠금과 EC2 전송은 충돌한다.** -65 가 운반기를 끄고, 운반기 줄을 실패 흔적으로 센다. 끄면 모으기까지 멈춘다 (6.3절). 그래서 단말은 EC2 로 보내지 않는다. 필요하면 노트북이 올린다.
6. **배터리 잔량은 지금 잴 수 없다.** 잔량계가 있는 UPS HAT 은 11/02 에 안 받기로 한 것으로 코드 주석에 적혀 있다 (`backend/device/gpio_in.py:37-38`). 보고서는 「측정 장치 없음」으로 적는다. 입력 전압을 잔량처럼 쓰지 않는다.
7. 요구사항 N-07-R5(백엔드가 10초마다 온도·스로틀 기록)는 코드에 없다. 수집기와 별개로 정할 일이다 (2절 6번).
8. 비용: 표본 한 줄 922 B, 5초 주기면 30분에 324 KB 다 (계산, 자리 채운 값). CPU 는 한 코어의 약 1.4% 이하로 본다 (계산, 벽시계 상한). Pi 값은 없다. 재는 법은 9절이다.
9. 크기: 스토리 셋, 3 + 3 + 2 포인트. 발화 표 합치기는 -183 병합 뒤에 한다.
10. **다음 할 일: 2절 1~4번에 답하고, 9.3절 읽기 전용 명령을 Pi 한 대에서 한 번 돌린다.** 그 결과로 5절의 「확인 못 함」을 지운다.

```
단말 ssafy-NN (네트워크 안 씀)                  노트북 (SSAFY_202 또는 핫스팟)
  spec.json     제원 1회 ───────┐
  samples.jsonl 5초 표본 ───────┼─ ~/e111-runs/<회차>/ ──ssh──▶ runs/<회차>/<단말>/
  journald      -183 계측 줄 ───┘                                 │ report
                                                                  ▼
                                     report.md · report.json (합격선·보완할 것·빠진 값)
                                        │ 요약만 git (eval/reports)
                                        └ 선택: 노트북이 EC2 Loki 로 올린다 (단말은 안 올린다)
```

## 2. 사용자가 정할 것

| # | 정할 것 | 선택지 | 추천 | 왜 |
|---|---|---|---|---|
| 1 | 「파이프라인」의 뜻 | 아래 2.1 표 | **합친 안** (안 3 + 안 2) | Pi 값을 지금 잴 수 있는 유일한 길 |
| 2 | 보고 받는 사람 | 나 / 팀 MR / 멘토·발표 | 팀 MR 과 git, 발표에는 추이 표 | 멘토 요청이 "git 에 보고서로" 다 (`eval/README.md:3`) |
| 3 | 형식과 위치 | MD / JSON / Grafana | MD + JSON. 요약은 `eval/reports/device-<일시>-<커밋>.*`. 원본은 git 밖 | `eval/README.md:54-58` 관습과 같다. 원본은 회차당 수백 KB (계산) |
| 4 | **배터리가 정말 있는가** | 2.2 표 | 없음으로 확정. 시연도 어댑터 | 어느 쪽이든 문서 셋이 어긋나 있다 (2.2) |
| 5 | 수집기를 언제 켜나 | 회차 때만 / 개발 중 상시 | 회차 때만 | 상태 줄은 운반기(1분)가 이미 있다. 잠금과 안 부딪힌다 |
| 6 | N-07-R5 를 만드나 | 만든다(백엔드 + 화면 앱) / SRS 에서 뺀다 / 수집기로 갈음 | 수집기로 갈음하고 N-07-R5 를 고쳐 적는다. 화면 경고는 뺀다 | 제품 코드를 건드리고 화면 앱이 바뀐다. 남은 기간이 3주다 (의견) |
| 7 | 옛 SRS ID 를 지금도 쓰나 | 쓴다 / 다른 정본 | 사용자 확인 | 이 계획의 N-·F-·D- 는 저장소에서 지운 옛 SRS 값이다 (`git show c3be2bb^:docs/01-requirements/srs.md`). 지금도 유효한지 모른다 |
| 8 | 표본 주기 | 1초 / 5초 / 10초 | 5초. 전원 시험 때만 1초 | 비트 16 은 표본 사이도 메운다 [R1]. 근거: 6.2 |
| 9 | 운용 이미지에 수집기를 두나 | 뺀다 / 파일만 둔다 | 뺀다 (-68 정리 목록에 더한다) | "운용 이미지에는 깔지 않는다" 와 같은 규칙 (`infra/monitoring/README.md:4`) |
| 10 | 스토리 키·담당 | 8.4 초안 | 사용자가 만든다 | 이 세션은 Jira 를 안 쓴다 |

### 2.1 「파이프라인」 세 뜻

| 안 | 뜻 | 할 수 있는 것 | 못 하는 것 | 필요한 일 |
|---|---|---|---|---|
| 1 | GitLab CI 파이프라인 | MR 마다 자동. 판별·표본 시험 | **지금 Pi 값을 못 잰다.** 러너가 EC2 Docker 다 (파이프라인 275054 `lint` 잡 trace). 핫스팟에서 못 돈다 | Pi 에 `gitlab-runner`, 태그 `pi5`. 공식 문서는 shell executor 를 "Generally it's unsafe" 라 적는다 [R27]. 운용 이미지에서 빼야 한다. -65 와 부딪힌다 |
| 2 | 통역 1건 (마이크 → 재생) | 발화별 구간 지연 (-183 `utt_trace`) | 5초 표본이라 발화보다 굵다. 런타임에 값을 더 넣으면 재생 경로가 위험하다 (의견) | -183 병합. 표본을 `mono_ns` 로 뒤에서 잇는다. 재생 경로 변경 0 |
| 3 | 평가·시험 실행 1회 | 30분 전체 흐름. 온도 추세, 메모리 증가, 재부팅, 재시작. 핫스팟에서 돈다 | 시작을 사람이 한다 | 수집기 + 보고서. 이 계획의 본체 |
| **합친 안** | **3 + 2, 1 은 나중** | 위 둘 전부 | 자동 시작 (안 1 을 켜기 전까지) | 8절 |

사용자가 안 1 을 고르면: 부품은 같다. 8절 T9(수동 잡)를 앞당긴다. 운용 이미지 정리와 -65 되돌리기가 전제가 된다.

### 2.2 배터리: 무엇을 알 수 없고 무엇을 고를 수 있나

**사실**

- Pi 5 공식 문서에는 잔량·전체 소비 전력 값이 없다 [R2]. `pmic_read_adc` 예시 출력에 `BATT_V` 칸이 있지만 문서는 설명하지 않는다 [R1]. 제원표의 외부 배터리는 RTC 용이다 [R5]. **`BATT_V` 를 본 배터리로 보고하지 않는다.**
- 구매 목록에 UPS HAT Geekworm X1200 v1.2 가 있었다 (`Downloads/설계_브레드보드_조립_v2_핀을_다시_배정했다.md:74`). 수령 확인서에는 18650 충전기 2대만 있고 전지와 UPS 는 없다 (`Downloads/15기_교보재 수령확인서_부울경_E111_권준선.docx`). 그 뒤에 온 물품은 이 표에 없다. USB 사운드카드도 없다. 10/23 에는 "배터리는 아직 미도착" 이었다 (`Downloads/E111_멘토링03_보고_1023.md:76`).
- 11/02 에 "하드웨어를 더 안 받기로" 했다 (`backend/device/gpio_in.py:37-38`, `backend/device/gpio_led.py:45-46`, 커밋 `343dbf3`, 이정범). 다른 기록은 못 찾았다.
- 어긋난 곳: -66 은 "배터리 + 5V 5A 부스트 모듈이 오면" 으로 To Do 다 (Jira). `infra/ops-guide.md:35` 는 "확보 전" 이다. 요청 원문은 "전압 배터리" 를 보고하라고 한다. 멘토는 "배터리·거리는 크게 신경 쓰지 않아도 된다" 고 했다 (옛 SRS `:2203`).

**배터리 없이 알 수 있는 것:** 입력 전압 `EXT5V_V`, 저전압 비트, PMIC 리셋 원인, 전원 협상 결과 (5절 전원).

**선택지**

| 안 | 알게 되는 것 | 못 아는 것 | 조건 | 추천 |
|---|---|---|---|---|
| A. 어댑터 유지, 배터리 칸 「없음」 | 전원 구성·입력 전압 | 야외 지속 시간 | 없음 | **추천. -66 AC 를 어댑터 구성으로 고치거나 닫는다** |
| B. X1200 + 18650 2개 | 전압·잔량(I2C `0x36`), 전원 끊김(GPIO6) [R31] | 표시 잔량의 오차 (MAX17048 문서는 못 읽음) | 부품 수령. I2C 켜기. 예제 `bat.py` 는 3.20 V 아래에서 셧다운한다 [R32]. `PSU_MAX_CURRENT=5000` 은 실제 용량을 늘리지 않는다 [R31] | 부품이 오면 |
| C. USB-C PD 인라인 측정기 | 단말 전체 V·A·W. USB 포함 | 잔량. 동시 대수는 측정기 수만큼 | 측정기 구입. 제품 문서는 못 읽음 (`power-z.com` 403) | 전력을 꼭 알아야 하면 |
| D. 사람 기록 | 시작·끝 표시, 지속 시간 | 회차 중 추세 | 팩에 표시가 있을 때 | 배터리가 생기면 A·C 와 함께 |
| E. INA219 같은 전류 센서 | 부스트 뒤 V·A [R34] | 잔량 | 배선·부품. "하드웨어 안 받음" 과 부딪힌다 | 안 함 |
| F. PiSugar 3 | I2C 로 잔량 ("5B Compatible" 표) [R35] | 위키가 낡았다. 나머지는 못 읽음 | 부품 | 안 함 |
| G. 전압으로 추정 | 없음 | 잔량 전부 | | **금지** |

**G 를 금지하는 이유:** 부스트 뒤 `EXT5V_V` 는 조정된 5 V 라 셀 전압을 따르지 않는다 (의견). 셀 전압을 직접 봐도 사용 중에는 쓸 수 없다. "impractical for a battery in active duty" [R33].

## 3. 지금 있는 것

### 3.1 무엇을 어디서 얼마나 자주 모으나

| 무엇 | 값 | 주기 | 어디에 | 언제 돌아가나 | 근거 |
|---|---|---|---|---|---|
| 운반기 상태 줄 | 온도, CPU %, load1, MemAvailable, 디스크 여유, 클럭, 가동 시간, throttled 8비트 | 1분 | `~/e111-logship/out` 7일 → EC2 Loki 14일 | `logship.env` 있을 때 | `infra/monitoring/pi/e111-logship:224-249,51`, `infra/monitoring/ec2/loki.yaml:32` |
| 운반기 로그 줄 | journald `e111-*`, mosquitto | 1분 | 같음 | 같음 | `infra/monitoring/pi/e111-logship:153-155` |
| Grafana 7패널 | 온도, CPU, throttled, 메모리, 접속·끊김, MQTT 사건, 로그 | 1분 갱신 | `https://k15e111.p.ssafy.io/grafana/` | 개발 때 | `infra/monitoring/ec2/grafana/dashboards/e111-pi.json`, `infra/monitoring/README.md:261`. -183 이 패널 8~14 를 더한다 (push 전) |
| 전원 시험 로거 | 위 + `VDD_CORE_A`, `EXT5V_V`, 코어 전압, 단계 | 1초 | `~/e111-power/`, 저장소 `infra/power-tests/` | `power_test.sh` 때만. 마지막 10/22 | `infra/scripts/power_monitor.sh:5,19-34` |
| 핫스팟 모니터 | 접속 수, 최저 신호, 브로커 접속 수, 온도, throttled | 10초 | `~/e111-hotspot/` | `hotspot_test.sh monitor` 때만 | `infra/scripts/hotspot_test.sh:67,79` |
| 단말 점검 | 모델, OS, 커널, 메모리, 스왑, 디스크, 온도, throttled, 코어 전압, 전원 협상, 패키지, Wi-Fi, 오디오 카드 | 손으로. 마지막 10/19 | `infra/device-status.md` | `e111 check` | `infra/scripts/pi_check.sh:18-75`, `infra/device-status.md:1` |
| 버전 대조 | OS, 커널, 부트로더, apt, pip, 모델 해시 | 배포 때 | 표준 출력 | `deploy.sh`, 손으로 | `infra/scripts/version_check.sh:13-24`, `infra/scripts/deploy.sh:105-106` |
| 계측 줄 | 발화·발언권·링크 사건. 하드웨어 값 없음 | 사건마다 | 표준 출력 → journald | `--log` 일 때 | `backend/contract/eventlog.py:16-44,66-75`, `backend/control/mqtt_log.py:1-13` |
| 재생·마이크 이상 | `output_underflows`, `input_overflows` | 닫을 때 경고 한 줄 | journald | 장치를 쓸 때 | `backend/device/audio_out.py:418-426`, `backend/device/audio_in.py:649-657` |
| 로그 누름 수 | `total`, `suppressed`, `runs` | 메모리 안 | 밖으로 안 나온다 | 항상 | `backend/device/log_gate.py:123-125` |
| 단말 정보 | 역할, 언어, `app_version`, `run_id` | 접속 때 retained | MQTT | 항상 | `backend/control/device_info.py:45-55`. 하드웨어 값 없음. `APP_VERSION` 미정 `:19` |
| 지연 데모 | 구간 지연, Wi-Fi 끊김 대조 | 회차 | jsonl, `table.md` | 손으로 | `backend/tools/e2e_demo/report.py:15-18,29-45` |
| 발언권 시나리오 | 판정표, 호스트·코드 해시·공통 설정 | 회차 | `<폴더>/verdict.md`, `.meta.json` | 손으로. 하드웨어 값 없음 | `backend/tools/floor_scenario/feeder.py:13,267-269` |
| MT 평가 | 온도·throttled 를 끝에 한 번 | 회차 | `eval/reports/mt-*` (git) | 손으로 | `eval/run_mt_eval.py:112-115,193` |
| ASR 평가 | 최대 RSS. `psutil` 이 있을 때 파일마다 표본 | 회차 | `eval/asr/reports/` | 손으로 | `eval/asr/evaluate.py:127-130,339-340` |
| 재부팅 원인 | journald 영구 저장, 상한 200 MB | 항상 | `/var/log/journal` | 항상 | `infra/scripts/setup_base.sh:121-125` |
| 저장소 밖 점검 | `selfcheck.sh`·`selfcheck.py`, 결과 `reports/` | 손으로 | 각 단말 `~/e111-selfcheck/` | 내용 못 읽음 (Pi 접속 금지). 노트북에 없음 | 11/05 기록 `:97,102` |

### 3.2 이미 잰 값이 있는 곳 (전부 찾은 것)

| 날짜 | 단말·조건 | 값 | 근거 |
|---|---|---|---|
| 10/15 | 1호기 대기, 쿨러 없음 | 51°C, `0x0` | `infra/version-pin.md:85` |
| 10/19 | 세 대 대기 | 48.8 / 48.8 / 58.7°C, `0x0`, `psu_max_mA` 5000, 스왑 2.0 G | `infra/device-status.md:14-19` |
| 10/19 | 추론 중 | `EXT5V` 5.03~5.09 V, `VDD_CORE_A` 2.37 A | `infra/infra-notes.md:12,51` |
| 10/19 | Gemma 단독 | 최대 RSS 1693 MB, 2호기 1548 MB, 56.5°C | `infra/gemma-translator-pi.md:23,169,173-174` |
| 10/19 | Gemma 1024 토큰, 쿨러 없음 | 81°C `0xe0008`, 83°C `0x80008` | `infra/gemma-translator-pi.md:195,199` |
| 10/21 | 3호기 예행, 쿨러 없음 | 84.5°C, `0xe0008`, `EXT5V` 최저 5.07 V, MemAvailable 최저 5863 MB | `infra/power-test-results.md:17-25`, `infra/power-tests/20261021-105425/power.csv` |
| 10/21 | MT 평가 끝 | 57.1°C, `0x0` | `eval/reports/mt-20261021-1029-fd18a38.md:12` |
| 10/21~22 | 세 대 30분, 쿨러 | 66.4 / 60.4 / 62.0°C, `0x0`, `EXT5V` 최저 4.97 / 5.02 / 5.03 V, `VDD_CORE` 최대 6.65 / 6.58 / 6.82 A, MemAvailable 최저 7175 / 7177 / 7138 MB | `infra/power-test-results.md:65-75`, `infra/power-tests/*/power.csv` (최저는 계산) |
| 10/27 | 끊김 시험 | 46.1~60.4°C, `0x0` | `evidence/2026-10-28-tnet03/run.log:140,280`, `evidence/2026-10-28-tnet03/run-wd.log:49` |
| 10/27 | Gemma 시절 전체, 3호기 | 3.3 GB/8 GB (ASR 1.0 + 번역 1.2 + TTS 0.2), 4코어 100% | `ai/README.md:79-80`, `ai/config/pi.yaml:2` |
| 10/27 | 같음, 온도 | 70°C 와 70~76°C 로 두 곳이 다르다 | `ai/README.md:80`, `ai/config/pi.yaml:2` |
| 11/01 | 3호기 번역 60초 | 최고 58.7°C, `0x0` | `backend/device/gpio_led.py:44` |
| 11/02 | 2·3호기 TTS 끊김 | 44→65°C, 45→63°C, 스로틀 없음, CPU 97% → 65% | `eval/reports/tts-gap-20261102-1138-d682172.md`, "측정 조건" 절 |
| 11/05 | 오프라인 실기기 | **값 0개** (온도·스로틀·메모리·전압·CPU·dBm 검색 0건) | `Downloads/2026-11-05-오프라인-실기기-시험.md` |

### 3.3 CI 의 실제 상태 (GitLab API 읽기, 11/06 15:40)

- 러너 둘 다 프로젝트 러너다. `e111-ec2` online, Docker executor, 19.5.0. `e111-laptop-jeongmin` stale. 그러니 **프로젝트 러너 등록은 된다.** `.gitlab-ci.yml:2` 의 "미확인" 은 이 부분이 낡았다 (`GET projects/.../runners`, 파이프라인 275054 `lint` 잡 trace).
- 태그 `pi5` 러너는 없다. Pi 에서 `lab.ssafy.com` 으로 나가는지는 확인 안 했다.
- `eval-mt-pi`: 최근 잡 100개 중 manual 12, success 0, failed 0. 스케줄 없음 (`pipeline_schedules` = `[]`).
- `eval-mt-pi` 는 온도·throttled 를 잡 로그에만 찍는다. 산출물이 아니다 (`.gitlab-ci.yml:119-122`).
- `portability` 잡은 컨테이너에서 `pi_check.sh` 를 돌린다. 값이 비어도 녹색이다 (`.gitlab-ci.yml:140,148`, -67 RESULT "스토리 전제 중").

## 4. 빠진 것과 부족했던 것

### 4.1 값이 없어 곤란했던 사례

| # | 시험 | 곤란한 점 | 없던 값 | 근거 |
|---|---|---|---|---|
| 1 | 11/05 오프라인 11회 | 첫 오프라인 실기기 회차인데 N-06·N-07 근거가 0 이다 | 전부 | 3.2 끝 줄 |
| 2 | 11/05 4호기 무선 | 접속 41~49초, 발언 중 재접속, SSH timeout. "그 뒤 측정은 안 했다" | 신호, 재시도, 끊김 시각 | 11/05 기록 `:83` |
| 3 | 11/05 6회차 | 긴 문장인데 재생 1.9초. "원인은 확인하지 않았다" | 발화별 줄 (-183 이 메운다) | 11/05 기록 `:75` |
| 4 | 11/05 1회차 | 7초 걸린 이유를 모른다 | 메모리, 스왑, 첫 로드 시각 | 11/05 기록 `:74` |
| 5 | 10/30 말 끝 → 첫 소리 6.18초 | 온도·스로틀 영향을 가릴 수 없다 | 온도, 클럭 | `evidence/2026-10-29-device-e2e/REPORT.md:116`, 자산 `미해결.md` 29 |
| 6 | 10/19 2호기 재부팅 | "멀티탭 흔들림" 이 후보로만 남았다 | 입력 전압 기록, PMIC 리셋 원인 | `infra/ops-guide.md:35,74` |
| 7 | 10/22 1호기 | 4~6°C 높고 5 V 가 0.05 V 낮은데 "원인 미확인" | 구성 기록. 칸이 비어 있다 (`전원 ____ / 케이블 ____`) | `infra/power-test-results.md:78`, `infra/power-tests/pi1-20261022-095444/summary.md` |
| 8 | 전원 시험 전체 | 부하가 옛 `litert-lm run` 이고 주변기기는 화면뿐이다. 지금 구성의 값이 없다 | 지금 구성의 전력·발열 | `infra/power-test-results.md:12,48,82-85`, `ai/config/pi.yaml:8-11` |
| 9 | 메모리 예산 | 3.3 GB 는 Gemma 시절 값이다. quickmt 값과 화면 앱 몫이 없다. 측정 코드는 저장소 밖이다 | 모델별 몫 | `ai/README.md:57,79`, `ai/tools/README.md:7` |
| 10 | !36 리뷰 재측정 요청 | 번역 중 `input_overflows` 답을 못 찾았다 | 입력 유실 시각 | 자산 `미해결.md` 37 |
| 11 | 부하 중 지연 | 재지 않았다 | 루프 지연 | 자산 `미해결.md` 25 |
| 12 | 화면 비율 조사 | "800x480 으로 그린다" 가 기록과 코드에서 끌어낸 판단이다 | DRM 모드, 뷰포트 | `evidence/2026-11-06-screen-ratio/RESULT.md:16` |
| 13 | -183 | Pi 비용·`net`·시계 차 전부 미측정 | Pi 전체 | `evidence/2026-11-06-s183/RESULT.md` "확인하지 않은 것" |
| 14 | -65 | 시계가 벌어지는 속도, 전원 끈 뒤 시각을 모른다 | 시계 차 추이, RTC | -65 `infra/offline-lockdown.md:209,211` |

### 4.2 시작 전 점검으로 잡을 수 있었던 11/05 실패

| 실패 | 잡는 값 | 근거 |
|---|---|---|
| `venv-backend` 에 aiohttp 없어 `e111-backend` 재시작 반복 | `NRestarts`, venv 패키지 대 lock | 11/05 기록 `:88` |
| 4호기 `libportaudio2` 없음 | apt 대조 | `:89` |
| 한글 글꼴 없음 | `fc-list :lang=ko` | `:87` |
| HDMI 포트와 터치 설정 불일치 | DRM 연결 포트 대 `rc.xml` | `:85` |
| 4호기가 대장에 없다 | 보드 일련번호 | `infra/devices.md:13-15` |

### 4.3 지금 도구의 구멍

- **N-07-R5 코드 없음.** 백엔드·화면 앱에서 `vcgencmd`·`get_throttled`·`tempC` 검색은 주석 한 줄뿐이다 (`backend/device/gpio_led.py:44`). 요구사항: 옛 SRS `:2681`. T-HW-04, N-06-AC1, N-02-R6·R10 의 기록도 자동화되어 있지 않다 (옛 SRS `:2732-2733,2651,2388,2392`).
- **운반기는 모으기와 올리기가 한 스위치다.** `logship.env` 가 없으면 둘 다 안 한다 (`infra/monitoring/pi/e111-logship:411-413`).
- **1분 주기는 짧은 사건을 못 본다.** 이력 비트만 남는다 (`infra/monitoring/pi/e111-logship:224-249`).
- **클럭을 `scaling_cur_freq` 로 읽는다.** 문서는 "may or may not reflect" 라 적는다 [R12]. 전원 시험 로거는 `vcgencmd measure_clock` 을 쓴다 (`infra/scripts/power_monitor.sh:24`). 둘의 차이를 잰 기록이 없다.
- **온도 출처가 둘이다.** 공식 문서는 `vcgencmd` 를 권하고 "Linux-based temperature measurements can be inaccurate" 라 적는다 [R2]. 운반기는 `thermal_zone0` 을 읽는다 (`:227`).
- **`version_check.sh` 가 지금 구성을 안 본다.** 기본 venv 가 Gemma 쪽이다 (`:10`). STT 해시는 주석이다 (`infra/version-pins.txt:36-38`). quickmt·Supertonic 줄이 없다. `sounddevice` 가 0.5.5 인데 lock 은 0.5.6 이다 (`infra/version-pins.txt:26`, `backend/requirements.txt:10`). `ai/models/models.yaml` 에 해시가 없다 (`grep -c sha256` 0).
- **모델이 한 프로세스에 있다.** ASR·MT·TTS 가 `main` 안에서 뜬다 (`backend/main.py:182-189`, `backend/device/asr_in.py:72-74`). 프로세스별 RSS 로는 모델 몫을 못 나눈다.
- **`pmic_read_adc` 미확인 표시는 낡았다.** 옛 SRS `:2722` 는 "공식 문서 미확인" 이다. 지금은 공식 문서에 있다 [R1][R2].

## 5. 수집 항목 전체 표

**읽는 법** 칸의 명령은 Pi 에서 돌려 보지 않았다. 9.3절로 확인한다. `[R..]` 가 없는 칸은 저장소 코드가 근거이거나 공식 문서를 찾지 않은 일반 도구다 (`lsblk`, `fc-list`, `timedatectl`, `du`, `ps`).
**주기:** 1회 = 회차 시작에 한 번 (끝에 한 번 더). **권한:** `-` = 일반 사용자. `video` = `/dev/vcio` 접근 [R2]. 이 문장은 `vcmailbox` 설명이고 `vcgencmd` 를 직접 적은 문장은 없다. `adm` = 시스템 저널 (`infra/monitoring/README.md:138`).
**비용:** 파일 = 파일 읽기 (노트북 약 10 µs). fork = 프로세스 하나 (6.2). 무거움 = 6.2 경고.
**우선:** 필 = 필수. 권 = 권장. 나 = 나중.

### 5.1 고정 제원

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| 모델 | `/proc/device-tree/model` (`pi_check.sh:20`) | 글 | 1회 | - | 파일 | 필 | |
| 보드 리비전 | `/proc/cpuinfo` `Revision`. `d04171` = Pi 5 1.1, 8 GB, Sony UK [R2] | 글 | 1회 | - | 파일 | 필 | |
| 보드 일련번호 | `/proc/device-tree/serial-number`, `infra/devices.md:9` | 글 | 1회 | - | 파일 | 필 | 호스트 이름은 카드 값이다 |
| SoC | `/proc/device-tree/compatible` [R2]. BCM2712, 2.4 GHz A76 4코어 [R5] | 글 | 1회 | - | 파일 | 권 | |
| RAM 용량 | `/proc/meminfo` `MemTotal` | kB | 1회 | - | 파일 | 필 | |
| 저장장치 종류·용량 | `lsblk -d -o NAME,SIZE,TRAN,MODEL`, `/sys/block/mmcblk0/device/{name,manfid,oemid,date}` [R8] | 글, B | 1회 | - | fork | 필 | 카드 등급은 안 나온다 (의견) |
| 펌웨어 | `vcgencmd version` [R1] | 글 | 1회 | video | fork | 필 | |
| 부트로더 | `vcgencmd bootloader_version` [R2] (`version_check.sh:18`) | 날짜 | 1회 | video | fork | 필 | 보드 값이다 (`infra/version-pin.md:34`) |
| EEPROM `PSU_MAX_CURRENT` | `rpi-eeprom-config` [R2] | mA | 1회 | 확인 못 함 | fork | 권 | |
| OS·이미지 | `/etc/os-release`, `/etc/debian_version`, `/boot/firmware/issue.txt` (`infra/version-pin.md:19,26`) | 글 | 1회 | - | 파일 | 필 | |
| 커널·부트 인자 | `uname -r`, `/proc/cmdline` | 글 | 1회 | - | 파일 | 필 | |
| Python | `/usr/bin/python3 -V`, 쓰는 venv 의 `pyvenv.cfg` | 글 | 1회 | - | fork | 필 | 11/05 는 venv 가 단말마다 달랐다 (`:22`) |
| 고정 패키지 판 | `version_check.sh --dump`, venv `*.dist-info` 이름 대 lock | 글 | 1회 | - | fork 다수 | 필 | 4.3 구멍을 먼저 메운다 |
| 코드 판 | `~/e111/DEPLOYED` (`deploy.sh:78-84`) | 글 | 1회 | - | 파일 | 필 | `dirty` 칸도 본다 |
| 모델 파일 판·크기 | `ai/models/models.yaml` 대 `stat`. 해시는 `--verify` 일 때만 | B, 해시 | 1회 | - | 파일. 해시는 무거움 | 필 | Gemma 2.6 GB. 회차마다 해시하지 않는다 (의견) |
| 설정 지문 | `/etc/e111/common.json`, `device.json`, `/boot/firmware/config.txt` 의 sha256 | 해시 | 1회 | - | 파일 | 권 | `secrets.env` 는 열지 않는다 |
| 오디오 카드 | `/proc/asound/cards`, `aplay -l`, `arecord -l` (`pi_check.sh:68-69`), `wpctl status` | 글 | 1회 | audio | fork | 필 | |
| 화면 출력 | `/sys/class/drm/card*-HDMI-A-*/{status,enabled,modes}` (`infra/os-install.md:236`) | 글 | 1회 | - | 파일 | 필 | 읽는 값과 그리는 값이 다를 수 있다 (의견) |
| 터치 묶음 | `~/.config/labwc/rc.xml` 대 연결 포트 (11/05 `:85`) | 글 | 1회 | - | 파일 | 권 | |
| 한글 글꼴 | `fc-list :lang=ko` (11/05 `:87`) | 개 | 1회 | - | fork | 권 | |
| 버튼·LED 핀 | 코드 상수 `gpio_in.py`·`gpio_led.py`, `pinctrl get 5,12,13,19,20,21,26` | 번호 | 1회 | gpio | fork | 나 | 배선은 못 본다 (`backend/device/gpio_in.py:41-46`) |
| Wi-Fi 칩 | `journalctl -k -g brcmfmac`, `iw phy` | 글 | 1회 | adm | fork | 권 | 공식 제원은 "Dual-band 802.11ac" 뿐이다 [R5]. 칩 이름 문서는 확인 못 함 |
| 규제 국가 | `/usr/sbin/iw reg get` (`infra/version-pin.md:76`) | 글 | 1회 | - | fork | 권 | |
| USB 장치 | `/sys/bus/usb/devices/*/{product,bMaxPower}` | 글, mA | 1회 | - | 파일 | 필 | 선언값이다. 실제 소비가 아니다. 공식 문서 확인 못 함 |
| 쿨러 유무 | `fan1_input` > 0 [R10], 부팅 로그 `pwm-fan` (`infra/power-test-results.md:34`) | RPM | 1회 | - | 파일 | 필 | 50°C 미만이면 팬이 멈춘다 [R2]. 없음과 못 가른다 |
| 구성 메모 | `--setup "전원=27W 케이블=… 위치=…"` | 글 | 1회 | - | 없음 | 필 | 사람이 쓴다. 4.1 의 7번 빈칸을 막는다 |

### 5.2 전원

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| 입력 전압 | `vcgencmd pmic_read_adc EXT5V_V` [R1] | V | 5초 (전원 시험 1초) | video | fork | 필 | 순간 강하는 못 본다. 4.8 V 위 유지 [R3], 4.63 V 아래 저전압 감지 [R2]. 부스트 뒤면 셀 전압이 아니다 |
| PMIC 레일 V·A | `vcgencmd pmic_read_adc` [R1] | V, A | 5초 (위와 한 번에) | video | fork | 권 | **USB 전류는 안 보인다. 합이 전체 전력이 아니다** [R2] |
| 스로틀 비트 | `vcgencmd get_throttled` 비트 0·1·2·3·16·17·18·19 [R1] | 비트 | 5초 | video | fork | 필 | 16~19 는 부팅 뒤 이력이다. 회차 전 값을 기록한다. 급한 강하에서 비트 전에 리셋된다는 기록은 옛 조사 문서뿐이다 (공식 확인 못 함) |
| 전원 협상 | `/proc/device-tree/chosen/power/max_current` [R2] (`pi_check.sh:49`) | mA | 1회 | - | 파일 | 필 | `PSU_MAX_CURRENT` 를 쓰면 협상이 아니라 가정값이다 [R6] |
| USB 한도 | `chosen/power/usb_max_current_enable` [R2], `vcgencmd get_config usb_max_current_enable` | 0/1 | 1회 | video | 파일 | 필 | 1.6 A 또는 600 mA [R2][R6]. 팬과 나눠 쓴다 [R2] |
| USB 과전류 | `chosen/power/usb_over_current_detected` [R2] | 0/1 | 1회 | - | 파일 | 필 | OS 로 넘기기 전 부팅 동안의 값이다 [R2] |
| **PMIC 리셋 원인** | `chosen/power/reset_event` [R2] | 코드 | 1회 | - | 파일 | **필** | 값 표는 확인 못 함. 4.1 의 6번을 푼다 |
| PD 원본 | `chosen/power/uspd_power_data_objects` [R2] | 덤프 | 1회 | - | 파일 | 나 | "debug for advanced users" [R2] |
| 코어 전압 | `vcgencmd measure_volts core` [R1] | V | 30초 | video | fork | 나 | |
| USB 전체 전류 | **못 읽는다** [R2] | | | | | | 외부 측정기만 (2.2 C) |
| 보드 전체 전력 | **못 읽는다** [R2] | | | | | | 외부 측정기만 |

### 5.3 배터리

잔량·전압·지속 시간은 **2.2 결정 전까지 값이 없다.** `battery.state = "no_sensor"` 로 적는다. 안 B 를 고르면 I2C `0x36` [R31] 항목을 더한다 (권한 `i2c`, 공식 문서 확인 못 함).

### 5.4 열

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| SoC 온도 | `/sys/class/thermal/thermal_zone0/temp` [R3] | m°C | 5초 | - | 파일 | 필 | 부정확할 수 있다 [R2] |
| SoC 온도 교차 | `vcgencmd measure_temp` [R1] | °C | 1회, 끝 | video | fork | 권 | 차이가 작으면 뺀다 |
| 스로틀 현재·과거 | 5.2 비트 | | | | | 필 | 80~85°C 점진, 85°C 전체 [R2] |
| 팬 회전수 | `/sys/class/hwmon/hwmon*/fan1_input` [R10] | RPM | 5초 | - | 파일 | 권 | Pi 5 경로 확인 못 함. 1초 표본 외삽 [R10]. 최대 8000 RPM ±15% [R4] |
| 팬 세기 | `.../pwm1` [R10], `/sys/class/thermal/cooling_device*/cur_state` | 0~255 | 5초 | - | 파일 | 나 | 곡선 50·60·67.5·75°C [R2] |
| CPU 주파수 (실제) | `vcgencmd measure_clock arm` [R1] | Hz | 30초 | video | fork | 필 | 표본 순간 값 |
| CPU 주파수 (커널) | `.../cpu0/cpufreq/scaling_cur_freq` [R12] | kHz | 5초 | - | 파일 | 권 | 실제와 다를 수 있다 [R12] |
| 주파수 분포 | `.../cpufreq/stats/time_in_state` [R13] | 시간 | 1회, 끝 | - | 파일 | 권 | `CONFIG_CPU_FREQ_STAT=y` [R15]. Pi 에 켜졌는지 미확인 |
| 조속기 | `.../scaling_governor` [R12] | 글 | 1회 | - | 파일 | 필 | |

### 5.5 CPU

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| 코어별 사용률 | `/proc/stat` `cpuN` 차분 [R7] | % | 5초 | - | 파일 | 필 | USER_HZ. 운반기는 전체만 본다 |
| iowait | 같은 줄 | % | 5초 | - | 파일 | 권 | |
| load | `/proc/loadavg` [R7] | 수 | 5초 | - | 파일 | 필 | |
| PSI CPU | `/proc/pressure/cpu` [R9] | %, µs | 5초 | - | 파일 | 권 | **defconfig 기준 기본 꺼짐.** `CONFIG_PSI_DEFAULT_DISABLED=y` [R15], `psi=1` 필요 [R16]. 단말 값은 확인 안 함. 켜려면 부트 인자를 고치고 재부팅한다. 수집기는 켜지 않는다. 파일이 있을 때만 읽는다 |
| 프로세스별 CPU | `/proc/<pid>/stat` 차분 [R7] | % | 5초 | - | 파일 | 필 | 대상: `main`, `chromium*`, `mosquitto`, `pipewire`, `wireplumber`, `labwc`, `NetworkManager`. 이름으로 찾는다 (6.1) |
| 스레드별 CPU | `/proc/<pid>/task/*/stat` | % | 나중 | - | 파일 | 나 | 모델 스레드를 이름으로 가를 수 있는지 확인 못 함 |

### 5.6 메모리

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| 전체·`MemAvailable` | `/proc/meminfo` [R7] | kB | 5초 | - | 파일 | 필 | 추정값이다 [R7] |
| 스왑 | `/proc/meminfo`, `swapon --show` | kB | 5초 / 1회 | - | 파일 | 필 | N-06-R2 "쓰면 안 된다", D-95 미결 (옛 SRS `:2647`) |
| zram | `/sys/block/zram0/mm_stat` [R14] | B | 30초 | - | 파일 | 권 | `CONFIG_ZRAM=m` [R15]. 단말에서 쓰는지 미확인 |
| PSI 메모리 | `/proc/pressure/memory` [R9] | %, µs | 5초 | - | 파일 | 권 | 5.5 와 같다 |
| OOM 수 | `/proc/vmstat` `oom_kill` | 수 | 5초 | - | 파일 | 필 | 칸 설명 문서 확인 못 함. 노트북에서 칸 있음 |
| OOM 기록 | `journalctl -k -b -g 'Out of memory\|oom-kill'` [R24] | 글 | 끝 | adm | fork | 필 | |
| 프로세스 RSS·최대 | `/proc/<pid>/status` `VmRSS`, `VmHWM`, `RssAnon`, `RssFile` [R7] | kB | 5초 | - (다른 사용자도 읽힘, 노트북 확인) | 파일 | 필 | "may not be very precise" [R7]. 모델 mmap 이 RSS 를 키운다 (`infra/gemma-translator-pi.md:173`) |
| 프로세스 PSS | `/proc/<pid>/smaps_rollup` `Pss`, `Pss_Anon`, `Pss_File` [R7] | kB | **시작·끝·60초** | 같은 사용자 (`mosquitto` 는 못 읽음, 노트북에서 `/proc/1` 거부 확인) | **무거움** | 권 | 6.2 경고 |
| 유닛 메모리 | `systemctl --user show -p MemoryCurrent -p MemoryPeak` [R21], `memory.peak` [R17] | B | 1회, 끝 | - | fork | 권 | **Pi OS 는 기본으로 cgroup 이 안 켜진다고 k3s 문서가 적는다** [R18]. 단말 값은 확인 안 함. `MemoryPeak` 은 systemd 255 부터 [R21]. 값이 있을 때만 쓴다 |
| 모델 로드 전후 | `eval/model_mem.py` (T7): 새 프로세스로 하나씩 올린다 | kB | 모델이 바뀔 때 | - | 무거움 | 필 | 같은 프로세스라 회차 표본으로 못 나눈다 (4.3). 하나씩 잰 합과 함께 돌린 값은 다르다 (의견). 회차 값과 나란히 적는다 |
| 모델별 몫 | STT, VAD, 번역, TTS 를 T7 로. 백엔드 = `main` 빈 상태 | kB | 위와 같다 | - | 무거움 | 필 | 11/05 처럼 손으로 띄우면 유닛 이름이 없다 |
| 화면 앱 몫 | Chromium 프로세스 PSS 합 | kB | 시작·끝·60초 | - | 무거움 | 필 | 공유 메모리 때문에 RSS 합은 과대다. F-11-R18 증가 확인 (옛 SRS `:1852`) |
| 진행자 추가 몫 | `mosquitto` `VmRSS`, `VmHWM` | kB | 5초 | - | 파일 | 필 | 진행자 단말에만 |

### 5.7 저장

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| 여유 공간 | `os.statvfs` (운반기 `:238`) | B | 30초 | - | 파일 | 필 | |
| I/O | `/sys/block/mmcblk0/stat` 차분 [R11] | 512 B 섹터 [R19] | 5초 | - | 파일 | 필 | 수집기 쓰기도 들어간다 |
| 프로세스 I/O | `/proc/<pid>/io` | B | 끝 | 같은 사용자 | 파일 | 나 | `CONFIG_TASK_IO_ACCOUNTING=y` [R15] |
| SD 수명 | **표준 지표 확인 못 함.** `life_time`·`pre_eol_info` 는 커널 문서에 없다 [R8] | | 1회 | - | 파일 | 나 | 9.3 의 `ls` 로 본다. 대신 회차 쓰기량을 쌓는다 |
| 저널 크기 | `journalctl --disk-usage` [R24] | B | 1회, 끝 | adm | fork | 필 | 상한 200 MB. `--log` 는 하루 7~11.5 MB (노트북 값, -183 `infra/monitoring/e2e-trace.md:125`) |
| 회차 폴더 크기 | `du -sb ~/e111-runs/<회차>` | B | 끝 | - | fork | 필 | |
| 저장장치 오류 | `journalctl -k -b -g 'EXT4-fs error\|mmc0'` | 수 | 끝 | adm | fork | 권 | |

### 5.8 네트워크

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| 동작 모드 | `/usr/sbin/iw dev wlan0 info` | AP/managed | 30초 | - | fork | 필 | PATH 에 sbin 이 없다 (`hotspot_test.sh:19`) |
| 신호·링크 속도 (참여자) | `iw dev wlan0 link` [R20] | dBm, MBit/s | 30초 | - | fork | 필 | 표본 순간 값 |
| 접속 단말 (진행자) | `iw dev wlan0 station dump` [R20] (`hotspot_test.sh:72-76`) | 수, dBm, 재시도 | 30초 | - (`hotspot_test.sh:10`) | fork | 필 | 휴대폰·노트북도 STA 로 센다 |
| 재연결·끊김 | `journalctl -g 'CTRL-EVENT-(DIS)?CONNECTED\|dhcp4'` (`report.py:15-18`) | 사건 | 끝 | adm | fork | 필 | 벽시계 기준이다 |
| AP 쪽 끊김 | 직전 표본에 있던 MAC 이 사라짐 (`infra/scripts/README.md:68`) | 수 | 30초 | - | | 권 | 30초보다 짧으면 못 본다 |
| 인터페이스 수 | `/sys/class/net/wlan0/statistics/*` | B, 수 | 5초 | - | 파일 | 권 | |
| NM 상태 | `nmcli -t -f GENERAL.CONNECTION,GENERAL.STATE device show wlan0` [R25] | 글 | 30초 | - | fork | 권 | |
| 절전 | `iw dev wlan0 get power_save` (`infra/version-pin.md:82`) | on/off | 1회 | - | fork | 권 | |
| 브로커 접속 수 | `$SYS/broker/clients/connected`, `maximum` [R22] | 수 | 30초 | - | fork | 필 | 진행자만. `-V 5 -k 10` 필요 (11/05 `:84`). 10초마다 갱신 [R23]. 조회 자신이 +1 (`hotspot_test.sh:78`) |
| 브로커 처리량 | `$SYS/broker/messages/{received,sent}`, `store/messages/count`, `load/bytes/*` [R22] | 수 | 30초 | - | fork | 권 | `$SYS/broker/uptime` 은 문서에서 못 찾음 |
| 브로커 메모리 | `$SYS/broker/heap/current` [R22] | B | 30초 | - | fork | 나 | 빌드 옵션에 달렸다 [R22]. 5.6 `VmRSS` 로 갈음 |
| 시계 상태 | `timedatectl show -p NTPSynchronized`, `/sys/class/rtc/rtc0/since_epoch` | 글, 초 | 1회, 끝 | - | fork | 필 | -65 뒤에는 동기되지 않는다 |

### 5.9 애플리케이션

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| 발화별 구간 지연 | -183 `tools.utt_trace.report` | ms | 발화 | adm 없이 사용자 저널 | 줄당 19.9 µs (노트북, -183) | 필 | `--log` 필요. Pi 값 없음. 듣기만 한 단말은 시계 차 불가 (`e2e-trace.md:85`) |
| 재생 끊김 | `이어폰 출력 이상 N회` 경고 (`audio_out.py:419-426`) [R26] | 수 | 끝 | - | 파일 | 필 | 닫을 때만 찍힌다. 우리 쪽 공백은 못 잡는다 (`audio_out.py:658`) |
| 입력 유실 | `마이크 입력 이상 N회` (`audio_in.py:651-657`) [R26] | 수 | 끝 | - | 파일 | 필 | 같다 |
| 블록 유실 | `블록 N개를 소비자 예외로` (`audio_in.py:723-725`) | 수 | 끝 | - | 파일 | 권 | |
| PipeWire 끊김 | `pw-top -b -n 2` `ERR` [R28] | 수 | 30초 | - | fork | 권 | 무음도 ERR 로 잡힌다 (`evidence/2026-10-29-pi3-solo-wired/REPORT.md:71`) |
| ALSA 상태 | `/proc/asound/card*/pcm*/sub*/status` [R29] | 글 | 나중 | - | 파일 | 나 | 칸 설명 없음 [R29] |
| 재생 큐 | `queued_bytes()` (`audio_out.py:491`) | B | 코드 변경 필요 | | | 나 | 지금 밖으로 안 나온다. -183 `hold` 로 대신 본다 |
| 발언권 사건 | -183 `floor_pub`·`floor_recv`·`mic_open`, `floor_scenario` 판정 | 사건 | 회차 | - | 위와 같다 | 필 | 가짜 B 시나리오는 실물 경로가 아니다 |
| MQTT 사건 | `mqtt_pub`·`recv`·`drop`·`unsent`, `link_down`·`up` (`mqtt_log.py:1-13`) | 수 | 회차 | - | 위와 같다 | 필 | |
| 서비스 재시작 | `systemctl --user show -p NRestarts -p Result -p ExecMainStartTimestamp e111-backend e111-kiosk`, `mosquitto` | 수 | 1회, 끝 | - | fork | 필 | 노트북 systemd 255 에서 칸 있음. `NRestarts` 설명은 문서에서 못 찾음 [R21] |
| 재부팅 | `/proc/sys/kernel/random/boot_id`, `journalctl --list-boots` [R24] | 글 | 5초 | - | 파일 | 필 | |
| 오류 수 | `journalctl --user -u e111-backend -p warning` 유닛별 수 | 수 | 끝 | - | fork | 필 | 누른 줄은 안 센다 (`log_gate.py:124`) |
| healthz | `curl -s 127.0.0.1:8000/healthz` (`backend/httpd.py:10`) | JSON | 30초 | - | fork | 권 | |
| 모델 로드 시간 | `e2e_start` `load_s` (`speaker.py:247`) | 초 | 회차 | - | 없음 | 권 | 데모 도구에만 있다 |
| 무음 반납 | -156 판정, -183 줄 | 초 | 회차 | - | 없음 | 권 | Pi 값 없음 (자산 `미해결.md` 7) |

### 5.10 화면

| 항목 | 읽는 법 | 단위 | 주기 | 권한 | 비용 | 우선 | 한계 |
|---|---|---|---|---|---|---|---|
| 출력 해상도 | 5.1 화면 출력 | px | 1회 | - | 파일 | 필 | -69 미결. 10/15 기록은 800x480 (`infra/version-pin.md:81`) |
| 그리는 크기 | 화면 앱이 `innerWidth`, `innerHeight`, `devicePixelRatio` 를 `client_ws open` 에 싣는다 | px | 접속 때 | - | 코드 변경 | 권 | -183 `clientLog.ts` 뒤. 480x320 잘림 판단에 쓴다 |
| 화면 앱 메모리 | 5.6 화면 앱 몫 | kB | 60초 | - | 무거움 | 필 | |
| JS 힙 | `performance.memory` [R30] | B | 나중 | - | 코드 변경 | 나 | 비표준, 폐기 예정 [R30]. `measureUserAgentSpecificMemory` 는 격리 조건이 있다 [R30] |
| 렌더 지연 | 상태를 받은 뒤 다음 프레임까지 시간을 `client_state` 에 싣는다 (의견) | ms | 발화 | - | 코드 변경 | 나 | -183 은 그림이 그려진 시각을 모른다 (`e2e-trace.md:34`) |
| 긴 작업 | `PerformanceObserver` `longtask` [R30] | 수, ms | 나중 | - | 코드 변경 | 나 | 실험 기능. 50 ms 기준 [R30] |
| 화면 앱 재시작 | `NRestarts` e111-kiosk | 수 | 끝 | - | fork | 필 | `Restart=always` (`infra/systemd/e111-kiosk.service:22`) |

## 6. 설계안 비교

### 6.1 안 셋

| | **안 A 회차 묶음 (고른 것)** | 안 B 운반기 넓히기 | 안 C Pi 러너 CI 잡 |
|---|---|---|---|
| 어떻게 | 단말 수집기 → 파일 → 노트북이 모아 보고서 | `e111-logship` 칸 추가 → Loki → Grafana | `gitlab-runner` + 태그 `pi5` 잡이 수집기를 돌림 |
| 오프라인 | 된다 | **안 된다.** 잠금이 끈다 | **안 된다.** 러너가 GitLab 에 닿아야 한다 |
| 주기 | 5초 | 1분. 줄이면 fork 가 늘어난다 | 잡 동안 |
| 회차 단위 보고 | 된다 | 안 된다. 시간 범위로 손으로 자른다 | 된다 |
| 실시간 보기 | 없음 (T8 로 뒤에 올림) | 있음 | 없음 |
| 단말 설치 | 파일만 | 있음 (같은 파일 + 키) | `gitlab-runner` apt 저장소, 토큰 |
| 제품 영향 | 없음 | 없음 | 유닛 추가. shell executor 위험 [R27] |
| 11/05 같은 회차 | 된다 | 안 됐다 (EC2 못 닿음) | 안 된다 |
| 크기 | 스토리 2개 | 작다 | 안 A + 등록·운영 |

**고른 것: 안 A.** 안 B·C 는 안 A 의 파일을 쓰는 뒷단으로 뒤에 붙일 수 있다.

**버린 것과 이유**

| 버린 것 | 이유 |
|---|---|
| 운반기 넓히기를 기본으로 | 오프라인 회차가 빈다. 1분 oneshot 이다. 잠금과 스위치를 같이 쓴다 (6.3) |
| Pi 러너를 기본으로 | 위 표. 시연 때 러너를 멈춰야 한다 (`eval/README.md:76`) |
| Prometheus + node_exporter | -183 과 같은 이유로 버린다. 끌어갈 서버가 오프라인에 없다. 바이너리가 고정표에 더해진다 (`decisions/2026-11-06-trace-no-otel.md`) |
| 표본을 `EventLog` 에 넣기 | `Stage` 표를 넓힌다. journald 200 MB 를 같이 쓴다. 표본 줄이 `utt_trace` 입력에 섞인다 (`contract/eventlog.py:62`) |
| 백엔드 스레드에서 재기 | 수집기가 죽으면 제품이 같이 위험하다. 안 돌 때도 값이 필요하다 (재부팅 뒤, 백엔드 재시작 반복 때) |
| psutil | lock 에 패키지가 는다. `/proc` 로 된다 (의견) |

**감수하는 것**

- 회차 중 실시간 화면이 없다. 보려면 운반기를 따로 켠다 (잠금 안 한 단말만).
- 시작을 사람이 친다. `e111 run` 한 줄이다.
- 스로틀 표가 넷째 복사본이 된다 (`pi_check.sh:30-43`, `e111-logship:60-69`, `power_test.sh:119`). 이번에는 안 묶는다 (의견).
- 표본은 5초라 순간 전압 강하를 못 본다. 비트 16 과 `reset_event` 로 메운다.

### 6.2 측정 자체의 비용

| 값 | 크기 | 근거 |
|---|---|---|
| 지금 로거 한 바퀴 (`vcgencmd` 5회 + 도구 여럿) | 대기 약 56 ms, 4코어 부하 약 117 ms (벽시계) | **Pi 실측에서 계산.** 1초 주기 로거의 실제 간격 1.056 s, 1.117 s. `infra/power-tests/pi1-20261022-095444/power.csv`, `infra/scripts/power_monitor.sh:22-26` |
| 계획한 `vcgencmd` 비용 상한 | 5초에 3번 → 한 코어의 0.7~1.4% (벽시계) | 계산. 위 값을 5로 나눠 3을 곱함. CPU 시간은 이보다 작다 (의견). `measure_clock` 을 30초로 빼면 줄어든다 |
| 파일 11개 읽기 한 바퀴 | p50 103 µs, p99 327 µs | 노트북. 16코어 WSL2, load 1~1.5 |
| `json.dumps` 한 줄 | p50 8.9 µs | 노트북 |
| `/proc/<pid>/status` | p50 11 µs | 노트북 |
| **`smaps_rollup`, 작은 프로세스 → 1 GB 만진 프로세스** | **p50 50 µs → 6.6 ms** (p99 9.2 ms) | 노트북. 크기에 비례한다. 3 GB 이고 Pi 면 더 크다 (의견) |
| `python3 -c pass` 시작 | p50 13.5 ms | 노트북. 그래서 oneshot 이 아니라 상주로 돈다 |
| 표준 라이브러리 Python RSS | 약 12 MB | 노트북 |
| 표본 한 줄 | 922 B | 계산 (자리 채운 값). 30분 324 KB, 8시간 5.1 MB, 단말당 |

**⚠️ `smaps_rollup` 경고.** 읽는 동안 대상 프로세스의 메모리 맵을 훑는다. 모델이 있는 `main` 의 재생 스레드에 영향을 줄 수 있다 (의견, 안 쟀다). 그래서 5초 표본에서 뺀다. 시작·끝·60초만 읽고, A/B 시험으로 확인한다. 끊김이 늘면 시작·끝만 읽는다.

**쓰기.** 표본은 `samples.jsonl` 에 붙인다. 10초마다 `fsync` 한다 (의견, 재부팅 직전 값을 남기려는 값). 회차당 30분이면 180번이다. `fsync` 가 저널 쓰기를 막는지는 안 쟀다 (-183 도 안 쟀다). 전원 시험 때는 1초마다 한다.

### 6.3 오프라인 잠금과 EC2 전송 (-65 `a9bb845`)

**결론: 충돌한다. 잠금을 건 단말은 EC2 로 못 보낸다. 의도된 동작이다.**

- `apply` 가 타이머를 끄고 `logship.env` 를 `.off` 로 옮긴다 (-65 `infra/scripts/offline_lockdown.sh:137-160`).
- 판정 도구가 `e111-logship` 줄을 의심 줄로 세고, 한 줄이라도 있으면 실패다 (-65 `infra/scripts/offline_judge.py:76,272-273`, `infra/offline-lockdown.md:159`).
- **부작용: 모으기도 멈춘다.** 설정이 없으면 아무것도 안 한다 (`e111-logship:411-413`). 잠금 회차의 상태 줄이 사라진다.
- 잠금과 별개로 망이 막는다. -62 `e111-sta` 는 기본 경로·DNS 를 안 받고, NAT 를 끈다 (-62 `infra/scripts/wifi_profiles.sh:36,150`). 핫스팟에서 EC2 는 원래 안 닿는다.
- 노트북 ssh 는 된다. `10.42.0.0/24` 는 허용망이다 (-65 `infra/scripts/offline_judge.py:46`). 11/05 도 그렇게 했다 (11/05 `:37-40`). -183 절차도 같다 (`e2e-trace.md:19-21`).

**설계 규칙:** ① 수집기는 소켓을 열지 않는다. `mosquitto_sub` 만 `127.0.0.1` 로 붙는다 (허용망). ② 운반기와 스위치를 나눈다. ③ 이름에 `e111-logship` 을 쓰지 않는다. ④ 단말에 EC2 키가 없어도 된다. 올리기는 노트북이 한다. ⑤ `offline_judge.py` 로 수집기를 켠 채 0건을 확인한다 (9.2).

**같이 볼 충돌:** -155 `hotspot_offline.sh:9` 는 "시계는 NTP 로 맞춘 것을 믿는다" 이다. -65 `apply` 는 NTP 를 끈다. 그 회차에는 `apply` 하지 않는다 (`infra/offline-lockdown.md:205` 와 같은 뜻).

### 6.4 나머지 설계 규칙

| 고려 사항 | 규칙 | 근거 |
|---|---|---|
| 측정은 단말에 먼저 | `~/e111-runs/<회차>/` 에 쓰고 끝난다. 전송은 수집기 일이 아니다 | 지시, `infra/monitoring/README.md:248` |
| 운용 단말에 개발 도구 금지 | 유닛을 설치하지 않는다. `systemd-run --user` 로 회차 때만 띄운다. `infra/telemetry/` 는 파일로만 있다. -68 정리 목록에 더한다 | `infra/monitoring/README.md:4`, Jira -68 |
| 단말별 차이 | 역할을 설정이 아니라 실제 상태로 본다 (`iw info`, mosquitto active). 11/05 는 설정과 달랐다 | 11/05 `:17-18` |
| 프로세스 찾기 | 유닛 이름에 기대지 않는다. `cmdline` 으로 찾는다. 11/05 는 손으로 띄웠다 | 11/05 `:15-17,22` |
| 시각 맞춤 | 줄마다 `mono_ns` + `boot` + `wall_ms`. 같은 단말은 `mono_ns` 로 -183 줄과 잇는다. 같은 시계다 (`eventlog.py:70`) | `time.monotonic_ns` |
| 단말 사이 시계 | 노트북이 시작·끝에 ssh 왕복으로 시계 차를 재서 `clock.json` 에 쓴다. 여러 번 재서 왕복이 제일 짧은 값을 쓴다. 오차 상한은 왕복/2 다. ssh 왕복이 MQTT 보다 길어 -183 값보다 굵다 (의견). 시작과 끝의 차가 벌어지는 속도다. 듣기만 한 단말도 된다. -183 `clock.py` 와 교차 확인 | -183 `infra/monitoring/e2e-trace.md:82-86`, -65 `infra/offline-lockdown.md:209` |
| 무인 회차 (-155) | 수집기를 `--for 35m --run <id>` 로 시나리오 앞에 띄운다. 노트북은 나중에 모은다 | -155 `hotspot_offline.sh:1-20` |
| 의존성 | `/usr/bin/python3` 표준 라이브러리만. 운반기와 같다. lock·고정표 변경 0. 새 apt 0 (`iw`, `mosquitto-clients` 는 이미 있다) | `e111-logship:33`, `setup_base.sh:66-72` |
| `apt upgrade` 규칙 | 건드리지 않는다. 판이 다르면 보고서가 알린다 | `infra/version-pin.md:10` |
| 권한 | sudo 없이 돈다. 못 읽으면 칸을 비우고 이유를 적는다. 그룹은 시작 때 기록한다 (`video`, `adm`) | `infra/version-pin.md:78`, `pi_check.sh:67` |
| 실패해도 제품은 돈다 | 별도 프로세스. 제품 코드 import 없음. `Nice=15`, I/O idle. 하위 프로세스 5초 시한 (운반기 `:214`). 읽기 실패는 칸만 뺀다. 여유 < 1 GB 또는 최대 시간(기본 4시간)이면 스스로 끝난다. `RLIMIT_AS` 256 MB | 의견. `e111-logship.service:11` |
| 못 잰 값 | 빈칸을 0 으로 쓰지 않는다. 필수 칸이 비면 판정이 「판정 불가」 다 | `decisions/2026-11-06-offline-judge-fail-closed.md`, `e111-logship:31` |
| 개인정보 | 원문을 읽지 않는다. `secrets.env` 를 열지 않는다. 설정은 지문만. SSID 는 git 요약에서 뺀다 | `decisions/2026-11-06-log-text-default-off.md`, `infra/monitoring/README.md:176-178` |

## 7. 보고서 견본

**모든 값은 모양을 보이는 자리표시다. 실측이 아니다.**

### 7.1 `report.md`

```markdown
# 단말 실행 보고: r-20261110-1400-floor3pi

판정: **경고** <예시> · 실패 0 · 경고 2 · 판정 불가 칸 0 <예시>
회차: 2026-11-10 14:00~14:32 <예시> · 망 핫스팟 E111 <예시> · 코드 `abc1234`, dirty 0 <예시> · 구성: 전원=27W 쿨러=공식 <예시>
배터리: 측정 장치 없음 (no_sensor)

## 보완할 것
| 근거 | 무엇 | 값 | 제안 | 규칙 |
|---|---|---|---|---|
| 자동 | ssafy-02 재생 끊김 | <예시 3회> | 시각에 맞는 CPU·hold 를 본다 | AUD-1 |
| 자동 | ssafy-01 온도 80°C 넘음 | <예시 81.2°C, 4분> | 쿨러 밀착 확인 | THM-2 |
| 빠진 값 | ssafy-03 `fan_rpm` | 없음: <예시 파일 없음> | 경로 확인 | MISS |
| 지난 회차 대비 | `total` p50 | <예시 2.6 → 3.1 s> | 같은 구성 r-… 와 비교 | REG-1 |
| 사람 | 3호기 화면 일부 잘림 | notes.md | | |

## 단말별
| 항목 | ssafy-01 진행자 | ssafy-02 참여자 | ssafy-03 참여자 | 합격선 |
|---|---|---|---|---|
| 온도 최고 °C | <예시 81.2> | <예시 63.0> | <예시 61.5> | <85, 목표 <80 |
| 스로틀 OR | <예시 0x0> | <예시 0x0> | <예시 0x0> | 비트 0·16 없음 |
| EXT5V 최저 V | <예시 4.97> | <예시 5.02> | <예시 5.03> | ≥4.8 |
| 전원 협상 mA | <예시 5000> | <예시 5000> | <예시 5000> | 5000 |
| 재부팅 / 재시작 | <예시 0 / 0> | <예시 0 / 0> | <예시 0 / 1> | 0 / 0 |
| MemAvailable 최저 MB | <예시 4100> | <예시 4300> | <예시 4250> | ≥1024 |
| 스왑 최대 MB | <예시 0> | <예시 0> | <예시 0> | 0 |
| main 최대 RSS MB | <예시 1980> | <예시 1910> | <예시 1905> | 기록 |
| 화면 앱 PSS 시작→끝 MB | <예시 390→402> | <예시 385→391> | <예시 388→395> | 증가 기록 |
| CPU 코어 평균 / 최고 % | <예시 45 / 98> | <예시 52 / 100> | <예시 50 / 100> | 기록 |
| 재생 끊김 / 입력 유실 | <예시 0 / 0> | <예시 3 / 0> | <예시 0 / 0> | 0 / 0 |
| 신호 최저 dBm | <예시 -61 (AP)> | <예시 -55> | <예시 -67> | 기록 |
| 무선 끊김 | <예시 0> | <예시 0> | <예시 1> | 0 |
| 표본 수 / 빈 구간 | <예시 384 / 0> | <예시 384 / 0> | <예시 383 / 0> | 빈 구간 0 |
| 쓰기량 MB | <예시 12> | <예시 9> | <예시 9> | 기록 |

## 발화 (-183 utt_trace, 시계 보정)
| 구간 ms | p50 | p90 | max | n |
|---|---|---|---:|---:|
| total 말 끝 → 첫 샘플 | <예시 2600> | <예시 3100> | <예시 3800> | <예시 36> |
| stt / net / mt_first / tts_first / hold | … | … | … | … |
시계 차: ssafy-02 <예시 +12 ms ±4> · ssafy-03 <예시 -9 ms ±6> · NTP 동기 아님 <예시>

## 제원 요약
보드 ssafy-01: Pi 5 1.1 8GB <예시>, 부트로더 2026-05-11 <예시>, 커널 6.18.50 <예시>, 고정표와 다름 0 <예시> …
전체: spec.json 참고

## 원본
runs/r-20261110-1400-floor3pi/<단말>/ (spec.json, samples.jsonl, journal.txt, clock.json)
```

### 7.2 `report.json` 머리 (git 에 넣고 다음 회차와 비교)

```json
{"v":1,"run":"r-20261110-1400-floor3pi","verdict":"warn","code":"abc1234","setup":"<예시>",
 "battery":{"state":"no_sensor"},
 "devices":{"ssafy-01":{"role":"moderator","temp_max_c":"<예시>","ext5v_min_v":"<예시>","throttled_or":"<예시>",
   "reboots":"<예시>","nrestarts":{"e111-backend":"<예시>"},"mem_avail_min_mb":"<예시>","missing":["fan_rpm"]}},
 "latency_ms":{"total":{"p50":"<예시>","p90":"<예시>","n":"<예시>"}},
 "findings":[{"rule":"AUD-1","level":"warn","device":"ssafy-02","value":"<예시>","evidence":"journal.txt:<예시>"}]}
```

### 7.3 합격선과 경고 조건

| 규칙 | 조건 | 등급 | 근거 |
|---|---|---|---|
| PWR-1 | 비트 0 또는 16 켜짐 | 실패 | 옛 SRS `:2677`, `power_test.sh:121` |
| PWR-2 | `EXT5V` 최저 < 4.8 V | 경고 | [R3] "keep above 4.8 V" |
| PWR-3 | `max_current` ≠ 5000 | 경고 | [R2], N-07-R7 |
| PWR-4 | `usb_over_current_detected` 켜짐, 또는 USB 선언 합 > 한도 | 경고 | [R2], N-07-R7. 선언값이다 |
| PWR-5 | 회차 전 이력 비트 켜짐 | 경고 | `power_test.sh:40-41` |
| THM-1 | 온도 ≥ 85°C | 실패 | [R2], 옛 SRS `:2678` |
| THM-2 | 온도 ≥ 80°C, 또는 비트 1·2·3·17·18·19 | 경고 | [R2], 옛 SRS `:2678` |
| BOOT-1 | 재부팅 (`boot` 변화) | 실패 | 옛 SRS `:2646` |
| SVC-1 | `NRestarts` 증가 | 실패 | 옛 SRS `:2646` |
| MEM-1 | 스왑 사용 > 0 | 경고 | 옛 SRS `:2647` (D-95 미결) |
| MEM-2 | `oom_kill` 증가 | 실패 | 의견 |
| MEM-3 | MemAvailable < 1024 MB | 경고 | 의견 |
| MEM-4 | 시작·끝 차 > 50 MB 이고 뒤로 갈수록 증가 | 경고 | 의견. 옛 SRS `:2647,1852`. 기준은 첫 회차 뒤 고친다 |
| AUD-1 | 재생 끊김 또는 입력 유실 > 0 | 경고 | 의견. 11/05 는 끊김 0 |
| LAT-1 | 번역 경로 `total` p50 > 2.0 s | 경고 | 옛 SRS `:2384` (잠정). Pi·실제 조건일 때만 |
| NET-1 | 무선 끊김 > 0 | 경고 | 의견 |
| NET-2 | 신호 최저 < -70 dBm | 경고 | 의견. 공식 기준 없음 |
| DSK-1 | 여유 < 1 GB, 또는 저널 > 180 MB | 경고 | 의견. 상한 `setup_base.sh:125` |
| SMP-1 | 표본 간격 > 3배 | 경고 | 의견. 시스템 멈춤 또는 수집기 죽음 |
| VER-1 | 고정표와 다름, 또는 단말끼리 판이 다름 | 경고 | `infra/version-pin.md:10` |
| CLK-1 | 시계 차 ±오차 큼, 또는 듣기만 한 단말 | 표시 | `e2e-trace.md:84-85` |
| MISS | 필수 칸 비어 있음 | 판정 불가 | `decisions/2026-11-06-offline-judge-fail-closed.md` |

**판정:** 실패가 하나면 실패. 필수 칸이 비면 판정 불가. 경고가 하나면 경고. 나머지는 합격. 규칙은 `infra/telemetry/rules.json` 한 파일에 둔다.

### 7.4 「보완할 것」 칸 채우는 법

| 순서 | 출처 | 어떻게 | 누가 |
|---|---|---|---|
| 1 | 규칙 | 걸린 규칙마다 한 줄. 값·근거 줄·규칙의 제안 문구 | 도구 |
| 2 | 빠진 값 | 필수·권장 목록 대 실제 칸. 이유까지 적는다 | 도구 |
| 3 | 지난 회차 대비 | 같은 구성의 지난 `report.json` 과 비교해 p50 10% 또는 온도 5°C 악화 (의견) | 도구 |
| 4 | 사람 | `runs/<회차>/notes.md` 를 그대로 붙인다. 귀로 들은 것, 화면 잘림 | 사람 |

자동으로 Jira 를 만들지 않는다. 후보만 낸다. 사람이 정한다.

## 8. 구현 계획

### 8.1 순서

```
T0 Pi 읽기 명령 ─┬─ T1 제원 ─ T2 표본 ─ T3 회차 명령 ─ T4 보고서 ─ T5 Pi 실측 ─ T6 발화 합치기(-183 뒤)
                 │                                                 └ T7 모델별 메모리
                 └─ 선택: T8 노트북 → EC2, T9 CI 수동 잡, T10 N-07-R5
```

### 8.2 작업 단위

| T | 파일 | 변경 | 검증 | 크기 | 스토리 |
|---|---|---|---|---|---|
| T0 | 없음 | 9.3 명령을 사용자 터미널에서. 5절 칸을 확정 | 출력 저장 (evidence) | 30분 | - |
| T1 | `infra/telemetry/spec.py`, `tests/test_spec.py`, 표본 트리 | 5.1 + 전원 1회 값. `root` 를 받아 가짜 `/proc` 로 시험 (`e111-logship:224` 관습). 4.3 의 venv·모델 대조 | pytest, 빈 트리에서 `missing` 만 | 250줄 + 시험 200 | A |
| T2 | `infra/telemetry/probe.py`, `tests/test_probe.py` | 5초·30초·60초 표본, 프로세스 찾기, 시한, 자가 종료, `fsync`. 표준 라이브러리만 | pytest, `kill -9`, 디스크 하한 시험, 돌연변이 | 350줄 + 시험 300 | A |
| T3 | `infra/scripts/e111`, `infra/telemetry/README.md` | `e111 run start\|stop\|collect <라벨> N…`. `systemd-run --user`. 시계 차 왕복. `--setup`. 손으로 띄운 회차는 `--extra <로그 경로>` 로 같이 모은다 (11/05 방식) | `bash -n`, 가짜 ssh 시험 | 80줄 | A |
| T4 | `infra/telemetry/report.py`, `rules.json`, `tests/test_report.py`, `.gitlab-ci.yml:18,41` | `report` + `--sample`. 판정, 보완할 것, 비교. `journalctl` 줄 파싱. CI 경로 더함 | pytest, 표본 회차, CI | 350줄 + 시험 300 | B |
| T5 | `infra/telemetry/README.md`, `evidence` | Pi 한 대 A/B, 세 대 30분. 비용 표 채움 | 9.2 | 반나절 | A·B AC |
| T6 | `infra/telemetry/report.py` | -183 `tools.utt_trace` 표, 표본을 `mono_ns` 로 잇기, `verdict.md` 붙이기 | 진짜 회차 파일 fixture | 100줄 | B |
| T7 | `eval/model_mem.py`, `ai/README.md`, `eval/README.md` | 새 프로세스로 모델 하나씩: RSS 전후, `VmHWM`, `Pss_Anon/File`. 보고서 `eval/reports/mem-*` | mock 엔진 시험, Pi 실측 | 150줄 | C |
| T8 (선택) | `infra/telemetry/upload.py`, `ec2/alloy.alloy`, 대시보드 | 노트북이 `kind=sys` 줄을 EC2 `/srv/e111-logs` 로. -183 대시보드 뒤 | compose 표본 (`infra/monitoring/README.md:269-285`) | 100줄 + 패널 | D |
| T9 (선택) | `.gitlab-ci.yml`, `infra/telemetry/README.md` | 안 1 을 고르면. `device-report` 수동 잡, 태그 `pi5`. 산출물 `report.*` | 러너 등록은 사람 | 30줄 | E |
| T10 (선택) | `backend/device/health.py`, 화면 앱 | N-07-R5. 2절 6번 결과에 따라 | T-HW-04 | 별도 | F |

### 8.3 진행 중 스토리와 겹치는 곳

| 스토리 | 겹치는 파일·개념 | 처리 |
|---|---|---|
| -183 `c315247` push 전 | `utt_trace`, `EventLog` v2, 대시보드 패널 8~14, `e111-logship` 표본 | T6·T8 은 병합 뒤. T1~T5 는 독립. 표본 줄에 `stage` 를 안 쓴다. 비용 표를 같이 채운다 (`cost.py`) |
| -65 `a9bb845` push 전 | 잠금이 운반기를 끔. 판정 패턴 | 6.3 규칙. 수집기를 켠 채 0건 확인. `infra/offline-lockdown.md` 에 수집기 줄 추가 |
| -62 `a8e955c` push 전 | 망 경로 없음. `check` 가 `1.1.1.1` ping | 수집기는 영향 없음. 노트북 ssh 는 허용망 |
| -67 `fb07a1f` push 전 | `.gitlab-ci.yml:41`, `infra/README.md` | -62·-65·-67 도 같은 줄에 `infra/scripts` 를 더한다. 합칠 때 맞춘다. -181 은 병합됐다 (`4eb008d`) |
| -66 To Do | `power_test.sh`, 배터리 | C 단계 교체 AC 는 -66 에 둔다. 로거는 `probe --interval 1` 로 대체 가능 (뒤에). 배터리는 2.2 결정 |
| -68 To Do | AC 에 운반기 제거 확인 | `infra/telemetry`, `~/e111-runs` 제거 확인을 더한다 |
| -69 To Do | 해상도 | 5.10 값을 쓴다. 충돌 없음 |
| -70 To Do | `ops-guide.md` 9장 로그 내보내기 미정 (`:23`) | `e111 run collect` 를 쓰게 한다. 결정은 사용자 |
| -17, -155 `aa02fe5` | 핫스팟 모니터, 무인 실행, `mqtt_rtt.py` | 같이 돈다. `$SYS` 조회가 접속 수에 +1 이 겹친다. 무인 회차는 `--for` |
| -156 병합 | `floor_scenario` | `verdict.md` 를 붙인다. 코드 변경 없음 |
| -157 `0c1c294`, -166 | `e2e_demo`, mic → 이어폰 | 회차로 감싼다. 이 스토리의 첫 실사용 후보 (의견) |
| -140 `27cf41a` | 부하 도구 | 없음 |
| !91 (열림) | 화면 앱 | 안 읽었다. 5.10 코드 변경 때 확인 |

### 8.4 Jira 스토리 초안 (만들지 않았다)

에픽 -7. 포인트는 같은 에픽의 -183 5, -115 3, -123 2 와 비교한 추천이다.

**A. `[infra] 실행 1회 단말 제원·상태 수집기: 제원 한 번과 5초 표본을 단말에 남긴다` (3)**

- [ ] 표준 라이브러리만 쓴다. `requirements.lock.txt`·`version-pins.txt`·apt 가 안 바뀐다
- [ ] `spec.json` 에 5.1·5.2 필수 칸이 있고, 못 읽은 칸은 이유와 함께 `missing` 에 있다
- [ ] `samples.jsonl` 한 줄에 `mono_ns`·`boot`·`wall_ms` 와 5절 필수 칸이 있다
- [ ] 수집기를 `kill -9` 해도 백엔드와 화면 앱이 계속 돈다
- [ ] 여유 공간 하한과 최대 시간에서 스스로 끝난다
- [ ] 수집기를 켠 채 `offline_judge.py` 가 통과한다 (Pi 필요)
- [ ] Pi 한 대에서 켠 것과 끈 것을 비교해 CPU·RSS·쓰기량·재생 끊김을 표로 남긴다 (Pi 필요)

**B. `[infra] 실행 1회 보고서: 단말 묶음을 모아 합격선·보완할 것·빠진 값을 낸다` (3)**

- [ ] `e111 run start|stop|collect|report` 가 세 대를 묶는다
- [ ] `report.md`·`report.json` 이 7절 모양이다. 7.3 규칙이 `rules.json` 한 곳에 있다
- [ ] 필수 칸이 비면 판정이 「판정 불가」 다
- [ ] 노트북 ssh 왕복으로 잰 시계 차가 시작·끝 두 번 있다
- [ ] -183 발화 표와 `floor_scenario` 판정이 보고서에 붙는다 (-183 병합 뒤)
- [ ] 표본 회차로 CI 에서 돈다
- [ ] Pi 세 대 30분 회차 보고서 한 벌이 `eval/reports` 에 있다 (Pi 필요)

**C. `[infra] 모델별 메모리 몫 측정: STT·VAD·번역·TTS·백엔드·화면 앱` (2)**

- [ ] `eval/model_mem.py` 가 모델마다 새 프로세스로 RSS 전후·`VmHWM`·`Pss_Anon`·`Pss_File` 을 낸다
- [ ] pi 프로필 값으로 `ai/README.md:79`·`ai/config/pi.yaml:2` 를 고친다 (Pi 필요, AI 트랙 확인)
- [ ] 화면 앱·브로커 몫을 회차 값으로 적는다 (Pi 필요)

**D (선택). `[infra] 회차 표본을 노트북에서 EC2 Loki 로 올리고 대시보드에 그린다` (2)** · **E (선택). `[infra] CI 수동 잡으로 Pi 회차 보고서` (2)** · **F (선택, 이정범·이승현). `[be] 백엔드 10초 온도·스로틀 감시와 화면 앱 경고 (N-07-R5, T-HW-04)` (3)**

그리고 사용자가 할 일: -66 AC 를 2.2 결정에 맞게 고친다. -68 AC 에 한 줄 더한다.

## 9. 검증 계획

### 9.1 노트북에서 볼 수 있는 것

| 무엇 | 방법 |
|---|---|
| 읽기·파싱 | 가짜 `/proc`·`/sys` 트리, 가짜 `vcgencmd`·`iw` (PATH 앞). `infra/monitoring/pi/tests/test_logship.py` 관습. 비트 하나씩 |
| 못 읽음 처리 | 빈 트리, 시한 넘는 가짜 명령, 권한 거부 |
| 제품 분리 | `tools.floor_scenario.local` 을 돌리며 수집기를 `kill -9`. 판정표가 그대로인지 본다 |
| 사용자 유닛 | 진짜 systemd 사용자 관리자에서 `systemd-run --user` (`/run/user/1000`, 메모 `reference-wsl-user-unit-check`) |
| 보고서 | 표본 회차, 규칙마다 걸리는 입력과 안 걸리는 입력. 돌연변이 |
| 시계 | 로그에 시계 차를 더한 모의 (-183 방식) |
| 오프라인 판정 | -65 컨테이너 방식으로 수집기를 켠 채 0건 |
| CI | `test-backend` 경로에 넣고 `python:3.13-slim` 으로 돈다 |

### 9.2 Pi 에서만 볼 수 있는 것

| 무엇 | 방법 | 통과 |
|---|---|---|
| 칸이 실제로 읽히는가 | 9.3 묶음 A | 5절 「확인 못 함」 해소 |
| 수집기 비용 | 9.3 묶음 B, 회차 중 `VmHWM`·CPU | 한 코어 2% 이하 (의견) |
| **재생 영향 A/B** | 같은 WAV 세트를 같은 Pi 에서 끔·켬·끔 번갈아. `hold`·`total`·재생 끊김 비교 | 끊김 증가 0, `total` p95 차가 끔끼리의 차 안 |
| `smaps_rollup` 영향 | 60초 켬 / 끔을 위와 같이 | 같음 |
| `fsync` 영향 | 10초 / 없음을 위와 같이 | 같음 |
| 비트·전압 교차 | 1초 로거와 5초 표본을 같이 돌려 최저·OR 비교 | 비트 OR 같음 |
| `reset_event` 뜻 | 전원선 뽑기 등 재부팅별 값 기록 | 값 표 작성 |
| 잠금 상태 | `offline_lockdown.sh apply` 뒤 수집기 + `offline_capture.sh` | 통과, 확인 신호 2/2 |
| 세 대 30분 | 진행자 1 + 참여자 2. 핫스팟 | 보고서 판정 |

**Pi 에 쓰는 일은 사용자가 보는 터미널에서만 한다.** T5 는 팀에 먼저 알린다 (`infra/remote-access.md:90`). 다른 팀원이 쓰는 Pi 는 읽기도 안 한다.

### 9.3 사용자 터미널에서 돌릴 읽기 전용 명령

두 묶음 모두 sudo 가 없다. 파일을 쓰지 않는다. 설정을 안 바꾼다. 세션 중에는 돌리지 않는다. 노트북 WSL 에서 문법과 끝까지 도는 것을 확인했다. Pi 에서는 안 돌렸다. `mosquitto_sub` 는 브로커에 잠깐 붙는다. 13초 안에 끝난다.

**묶음 A: 칸 확인 (약 30초).** `ssafy-NN` 창에 붙여 넣는다. 출력을 evidence 에 저장한다.

```bash
bash <<'BUNDLE'
export PATH="$PATH:/usr/sbin:/sbin"
sec() { printf '\n=== %s\n' "$*"; }
run() { printf '$ %s\n' "$*"; timeout 8 "$@" 2>&1 | head -40; }
sec 신원·판
date -Is; hostname; id -nG; uptime -p
tr -d '\0' </proc/device-tree/model; echo
grep -E '^(Revision|Serial)' /proc/cpuinfo
cat /boot/firmware/issue.txt 2>&1 | head -2; . /etc/os-release; echo "$PRETTY_NAME $(cat /etc/debian_version)"; uname -r
cat ~/e111/DEPLOYED 2>&1 | head -6
sec 권한
ls -l /dev/vcio /dev/gpiomem* /dev/i2c-* 2>&1
sec 전원
run vcgencmd version; run vcgencmd bootloader_version; run vcgencmd get_throttled
run vcgencmd pmic_read_adc
run vcgencmd get_config usb_max_current_enable
for f in max_current usb_max_current_enable usb_over_current_detected reset_event; do printf '%s=' "$f"; od -An -tu4 --endian=big "/proc/device-tree/chosen/power/$f" 2>&1 | tr -d ' ' ; done
ls -l /proc/device-tree/chosen/power/ 2>&1
sec 열·클럭
run vcgencmd measure_temp; cat /sys/class/thermal/thermal_zone0/temp
run vcgencmd measure_clock arm; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
for d in /sys/class/hwmon/hwmon*; do printf '%s %s:' "$d" "$(cat "$d/name")"; ls "$d" | grep -E 'fan|pwm|in0|temp' | tr '\n' ' '; echo; done
grep . /sys/class/hwmon/hwmon*/fan1_input /sys/class/hwmon/hwmon*/pwm1 2>/dev/null
grep . /sys/class/thermal/cooling_device*/{type,cur_state} 2>/dev/null
ls /sys/devices/system/cpu/cpu0/cpufreq/stats/ 2>&1
sec 메모리·PSI·cgroup
grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo
swapon --show 2>&1; ls /sys/block | grep -E 'zram|mmcblk|nvme|sd'; cat /sys/block/zram0/mm_stat 2>&1
ls -l /proc/pressure/ 2>&1; cat /proc/cmdline; grep -E 'CONFIG_PSI|CONFIG_MEMCG=' "/boot/config-$(uname -r)" 2>&1
cat /sys/fs/cgroup/cgroup.controllers; grep memory /proc/cgroups
grep -E '^oom_kill|^pgmajfault|^pswpin|^pswpout' /proc/vmstat
sec 저장
lsblk -d -o NAME,SIZE,TRAN,MODEL 2>&1; df -h / | tail -1; journalctl --disk-usage 2>&1 | tail -1
ls /sys/block/mmcblk0/device/ 2>&1 | tr '\n' ' '; echo; grep . /sys/block/mmcblk0/device/{name,manfid,oemid,date} 2>/dev/null; cat /sys/block/mmcblk0/stat 2>&1
sec 시계
timedatectl show -p NTPSynchronized -p Timezone 2>&1; dpkg-query -W fake-hwclock 2>&1; cat /sys/class/rtc/rtc0/since_epoch 2>&1; date +%s
sec 네트워크
run iw dev wlan0 info; run iw dev wlan0 link; run iw dev wlan0 get power_save; run iw reg get
iw dev wlan0 station dump 2>&1 | grep -cE '^Station'
nmcli -t -f GENERAL.CONNECTION,GENERAL.STATE device show wlan0 2>&1
journalctl -k -g brcmfmac --no-pager -q -n 3 2>&1 | cut -c1-160
sec 브로커
systemctl is-active mosquitto
timeout 13 mosquitto_sub -V 5 -k 10 -h 127.0.0.1 -v -t '$SYS/broker/clients/connected' -t '$SYS/broker/clients/maximum' -t '$SYS/broker/messages/received' -t '$SYS/broker/store/messages/count' -t '$SYS/broker/heap/current' -W 12 -C 5 2>&1
sec 서비스·프로세스
systemctl --user show -p NRestarts -p Result -p MemoryCurrent -p MemoryPeak -p CPUUsageNSec e111-backend e111-kiosk 2>&1
systemctl show -p NRestarts -p MemoryCurrent mosquitto 2>&1
ps -eo pid,user,ni,pcpu,rss,etimes,comm,args --sort=-rss | head -14 | cut -c1-150
sec 오디오·화면·USB
cat /proc/asound/cards; wpctl status 2>&1 | sed -n 1,25p
for c in /sys/class/drm/card*-HDMI-A-*; do printf '%s %s %s mode=%s\n' "$c" "$(cat "$c/status")" "$(cat "$c/enabled")" "$(head -1 "$c/modes")"; done
fc-list :lang=ko 2>/dev/null | wc -l; grep -n 'mapToOutput\|mouseEmulation\|touch' ~/.config/labwc/rc.xml 2>&1 | head -5
for u in /sys/bus/usb/devices/*; do [ -e "$u/bMaxPower" ] && printf '%s %s %s\n' "$(basename "$u")" "$(cat "$u/bMaxPower")" "$(cat "$u/product" 2>/dev/null)"; done
sec 부팅 이력
journalctl --list-boots --no-pager 2>&1 | tail -6
journalctl -b -1 -k --no-pager -q -n 5 2>&1 | cut -c1-160
BUNDLE
```

**묶음 B: 비용 눈금 (약 5초).** 백엔드가 떠 있어야 `smaps_rollup` 값이 나온다. 재생 중에는 돌리지 않는다.

```bash
python3 - <<'PY'
import glob, os, shutil, subprocess, time
FILES = ["/proc/stat", "/proc/meminfo", "/proc/loadavg", "/proc/uptime", "/proc/vmstat", "/proc/diskstats",
         "/sys/class/thermal/thermal_zone0/temp", "/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq",
         "/proc/net/dev", "/proc/net/wireless", "/proc/self/status"]
def rd(p):
    try:
        with open(p) as f: return f.read()
    except OSError: return None
def t(fn, n):
    xs = []
    for _ in range(n):
        s = time.perf_counter_ns(); fn(); xs.append(time.perf_counter_ns() - s)
    xs.sort(); return f"n={n} p50={xs[n//2]/1e3:.0f}us p99={xs[int(n*.99)]/1e3:.0f}us max={xs[-1]/1e3:.0f}us"
print("파일 11개 읽기", t(lambda: [rd(p) for p in FILES], 1000))
vc = shutil.which("vcgencmd")
if vc:
    for a in (["get_throttled"], ["pmic_read_adc"], ["measure_clock", "arm"]):
        print("vcgencmd", *a, t(lambda: subprocess.run([vc, *a], capture_output=True), 20))
print("python3 시작", t(lambda: subprocess.run(["/usr/bin/python3", "-c", "pass"]), 5))
me = os.getuid()
for p in glob.glob("/proc/[0-9]*"):
    a = (rd(p + "/cmdline") or "").split("\0")
    if "python" in a[0] and (("-m", "main") in zip(a, a[1:]) or ("-m", "control.node") in zip(a, a[1:])) and os.stat(p).st_uid == me:
        print("상주 프로세스", p, " ".join(a)[:60])
        print("  status", t(lambda: rd(p + "/status"), 50))
        print("  smaps_rollup", t(lambda: rd(p + "/smaps_rollup"), 10))
        print(" ", [l.strip() for l in (rd(p + "/status") or "").splitlines() if l.startswith(("VmHWM", "VmRSS", "RssAnon", "RssFile", "Threads"))])
        print(" ", [l.strip() for l in (rd(p + "/smaps_rollup") or "").splitlines() if l.startswith(("Pss:", "Pss_Anon", "Pss_File"))])
PY
```

## 10. 위험과 되돌리는 법

| 위험 | 어디서 드러나나 | 줄이는 법 | 되돌리는 법 |
|---|---|---|---|
| 수집기가 재생을 끊는다 | A/B, `hold`, 끊김 | 낮은 우선순위. `smaps_rollup` 60초. `vcgencmd` 3회 | `e111 run stop`. 주기를 늘린다 |
| `fsync` 가 저널·모델을 막는다 | A/B | 10초. 필요하면 끄고 재부팅 직전 값을 포기 | 설정 하나 |
| `vcgencmd` 가 멈춘다 | 빈 칸, `SMP-1` | 5초 시한 | 없음 (칸만 빈다) |
| 디스크가 찬다 | `DSK-1` | 하한·최대 시간 자가 종료 | `rm -rf ~/e111-runs/<회차>` |
| 회차를 끄는 것을 잊는다 | 다음 부팅 뒤 안 돈다. 유닛을 설치하지 않았다 | 최대 4시간 | 재부팅 또는 `systemctl --user stop e111-probe` |
| 잠금 판정이 수집기를 잡는다 | `offline_judge.py` | 소켓 없음. `127.0.0.1` 만. 이름 분리 | `mosquitto_sub` 를 뺀다 |
| `$SYS` 조회가 접속 수를 흔든다 | -17 표 | 보고서가 -1 하고 표시 | 30초 → 끔 |
| 값을 잘못 믿는다 (`BATT_V`, PMIC 합, 선언 전류) | 리뷰 | 칸 이름에 한계를 쓴다 (`pmic_rail_sum_w`). 규칙에 안 쓴다 | 칸 제거 |
| 노트북 업로드를 Loki 가 거부한다 (T8) | 7일 넘은 줄 거부 (`infra/monitoring/ec2/loki.yaml:34-35`). 단말 시계가 틀리면 그래프 위치도 틀린다 (`infra/monitoring/README.md:267`) | 회차 직후 올린다. `clock.json` 으로 보정한 시각을 쓴다 | 올린 파일을 지운다 |
| 합격선이 임의다 | 「의견」 규칙 | 경고만 낸다. 실패는 요구사항 근거가 있는 것만 | `rules.json` 한 곳 |
| 보고서가 단말 식별값을 퍼뜨린다 | MR 리뷰 | git 요약에는 단말 번호만. 일련번호는 원본에 | 파일 제거 |
| 운용 이미지에 남는다 | -68 확인 | 정리 목록, `find` 확인 | 파일 제거 |
| -183 줄 모양이 바뀐다 | T6 시험 | `utt_trace` 함수만 부른다 | T6 만 끈다 |
| 기간이 모자란다 | M4 11/13 (옛 SRS `:2739`), 프로젝트 끝 11/30 (메모리 `project-offline-interpreter`) | T1~T4 먼저. 선택은 뺀다 | T6 까지만 |

**전체 되돌리기:** `infra/telemetry/` 커밋을 revert 한다. 단말: `systemctl --user stop e111-probe; rm -rf ~/e111-runs ~/e111/infra/telemetry`. 유닛·cron·apt·pip·설정 파일을 바꾸지 않으므로 그 밖에 되돌릴 것이 없다.

## 11. 확인하지 않은 것

**Pi 에서 안 본 것 (접속 금지)**

- 5절 명령 전부. `reset_event` 값의 형식과 뜻. `hwmon` 팬 경로. `/proc/pressure` 유무. memcg 유무. `life_time` 유무. `/dev/vcio` 권한. `rpi-eeprom-config` 의 sudo 여부. 지금 `swap`·zram 구성.
- 수집기 비용. 6.2 의 노트북 값이 Pi 에서 몇 배인지. `vcgencmd` 1회 CPU 시간. `smaps_rollup` 이 재생을 흔드는지. `fsync` 영향. 표본 줄 실제 크기.
- `bcm2712_defconfig` 는 GitHub `rpi-6.18.y` 머리다. 단말의 `6.18.50+rpt-rpi-2712` 패키지 설정과 같은지 안 봤다.
- 단말 `~/e111-selfcheck/` 내용. 겹치면 T1 이 줄어든다.
- Pi 에서 `lab.ssafy.com` 도달, `gitlab-runner` arm64 설치 (`eval/README.md:78` 미검증). 러너 토큰을 만들지 않았다.
- `systemd-run --user` 로 띄운 수집기가 ssh 를 끊은 뒤에도 사는지. linger 없는 단말이 있다 (`infra/monitoring/README.md:113`). 자동 로그인 단말은 산다고 본다 (의견). 안 되면 `nohup` 으로 바꾼다.

**문서로 확인 못 한 것**

- `systemd` 의 `NRestarts` 설명 [R21]. 노트북 systemd 255 에서 칸이 있는 것만 봤다.
- `/proc/vmstat oom_kill`, `/sys/bus/usb/.../bMaxPower`, `iw` 의 AP 쪽 칸 설명 (`CTRL-EVENT` 포함).
- Pi 5 Wi-Fi 칩 이름. AP 동시 접속 한도 (`Jira -17` 도 "공식 수치가 없다"). MAX17048 문서 (타임아웃). `power-z.com` (403). 27W 어댑터 제품 페이지 (404). 어댑터 PDO 는 [R6] 에만 있다. CDP `Performance.getMetrics` (리다이렉트 스텁).
- `raspberry-pi.html` 은 웹 조회 도구로 읽었다. 약 2만 자는 요약만 봤다. 범위는 USB 부팅·네트워크 부팅·NVMe 쪽이다. 직접 `curl` 은 막혔다 (Cloudflare 안내 페이지).

**사실 관계로 남은 것**

- 11/02 "하드웨어를 더 안 받기로" 의 출처는 코드 주석뿐이다 (`gpio_in.py:37-38`). 회의 기록은 못 찾았다. 전지·부스트의 실제 유무를 모른다. 사용자 요청의 "배터리" 가 지금 있는 물건을 뜻하는지 모른다.
- 옛 SRS ID 가 지금도 유효한지. 저장소에 정본이 없다 (`CLAUDE.md`). -183·-65 RESULT 도 같은 옛 값을 쓴다.
- -183·-65·-62·-67·-155·-157·-140 은 push 전이다 (`git ls-remote` 0건, 11/06 15:40). 행 번호가 바뀔 수 있다.
- `eval-mt-pi` 실행 0 은 최근 잡 100개 기준이다. 그 앞은 안 봤다.
- 11/05 기록 4호기 원인, 6회차 원인, 1회차 7초 원인. 값이 없어 이 계획으로도 지난 회차는 못 푼다.
- 수집기 쓰기 주기·경고 기준의 「의견」 값 전부. 첫 Pi 회차 뒤 고친다.
- !91 내용. EC2 현재 상태 (자산 `미해결.md` 32·33).
- `ai/README.md:80` 70°C 와 `ai/config/pi.yaml:2` 70~76°C 중 어느 쪽이 맞는지.

## 출처

| 번호 | URL |
|---|---|
| R1 | https://www.raspberrypi.com/documentation/computers/os.html (`get_throttled`, `pmic_read_adc`, `measure_*`) |
| R2 | https://www.raspberrypi.com/documentation/computers/raspberry-pi.html (`#power-supply`, `#power-supplies-and-raspberry-pi-os`, `#frequency-management-and-thermal-control`, `#raspberry-pi-5-fans`, `#measure-temperatures`, `#real-time-clock-rtc`, revision codes, `#PSU_MAX_CURRENT`, `/dev/vcio` 는 Device-specific private key 절) |
| R3 | https://www.raspberrypi.com/documentation/computers/config_txt.html (Monitoring voltage, Monitoring core temperature) |
| R4 | https://www.raspberrypi.com/products/active-cooler/ |
| R5 | https://datasheets.raspberrypi.com/rpi5/raspberry-pi-5-product-brief.pdf |
| R6 | https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009856-WP-1-USB%20Power%20delivery%20on%20Raspberry%20Pi%205.pdf |
| R7 | https://docs.kernel.org/filesystems/proc.html |
| R8 | https://docs.kernel.org/driver-api/mmc/mmc-dev-attrs.html |
| R9 | https://docs.kernel.org/accounting/psi.html |
| R10 | https://docs.kernel.org/hwmon/pwm-fan.html |
| R11 | https://docs.kernel.org/admin-guide/iostats.html |
| R12 | https://docs.kernel.org/admin-guide/pm/cpufreq.html |
| R13 | https://docs.kernel.org/cpu-freq/cpufreq-stats.html |
| R14 | https://docs.kernel.org/admin-guide/blockdev/zram.html |
| R15 | https://raw.githubusercontent.com/raspberrypi/linux/rpi-6.18.y/arch/arm64/configs/bcm2712_defconfig |
| R16 | https://docs.kernel.org/admin-guide/kernel-parameters.html (`psi=`), `init/Kconfig` `PSI_DEFAULT_DISABLED` |
| R17 | https://docs.kernel.org/admin-guide/cgroup-v2.html |
| R18 | https://docs.k3s.io/installation/requirements ("do not start with cgroups enabled") |
| R19 | https://docs.kernel.org/block/stat.html ("standard UNIX 512-byte sectors") |
| R20 | https://wireless.docs.kernel.org/en/latest/en/users/documentation/iw.html |
| R21 | https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.systemd1.html |
| R22 | https://mosquitto.org/man/mosquitto-8.html |
| R23 | https://mosquitto.org/man/mosquitto-conf-5.html |
| R24 | https://www.freedesktop.org/software/systemd/man/latest/journalctl.html |
| R25 | https://networkmanager.dev/docs/api/latest/nmcli.html |
| R26 | https://python-sounddevice.readthedocs.io/en/latest/api/misc.html |
| R27 | https://docs.gitlab.com/runner/executors/shell/ |
| R28 | https://docs.pipewire.org/page_man_pw-top_1.html |
| R29 | https://docs.kernel.org/sound/designs/procfile.html |
| R30 | https://developer.mozilla.org/en-US/docs/Web/API/PerformanceLongTaskTiming, https://developer.mozilla.org/en-US/docs/Web/API/Performance/memory, https://developer.mozilla.org/en-US/docs/Web/API/Performance/measureUserAgentSpecificMemory |
| R31 | https://wiki.geekworm.com/X1200, https://wiki.geekworm.com/X1200_Hardware |
| R32 | https://wiki.geekworm.com/X120X_Software |
| R33 | https://batteryuniversity.com/article/bu-903-how-to-measure-state-of-charge |
| R34 | https://www.ti.com/product/INA219 |
| R35 | https://github.com/PiSugar/PiSugar/wiki/PiSugar-3-Series |

DONE
