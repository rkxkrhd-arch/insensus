# 자체망(SoftAP) 1회차 시험 결과 보고서 + 부족한 점·고도화 (11/10 저녁, 사용자 요청)

「지금 실험 결과 정리해서 보고서. Grafana 를 통해 모든 정보 다시 끌어모아서. 부족했던 점, 고도화하면 좋을 점」.

## 시험 사실 (관제가 아는 것)
- 1회차: T=17:07 예정이었으나 02 sudo 자동 입력 실패로 다시 걸어 T=17:10, F=20. 02 on 17:05:34, 01 on 17:06:09(본 실행 pid 12252). 01 핫스팟 17:10, 02 E111-TEST 붙음 17:11:10, 브로커 전환 T+4=17:14, 시나리오 끝 17:31:08(SIGTERM), 02 SSAFY 복귀 17:32:11, 01 17:33:20. 핫스팟 ping 0% 손실 avg 8.7ms. monitor 동시 접속 최대 1, 끊김 0.
- 2회차(T=17:38 F=60)는 걸리지 않았다(02 sudo 입력란에서 대기, T 지남, 창 닫음).
- 배포: 16:44 develop 최신(!129 포함), 두 단말 backend.env 에 `--log`(-183 계측 줄, 원문 없음). 01 `--lang en`, 02 `--lang ko`.
- 사람이 시험 중 무엇을 했는지(발화·발언권)는 관제가 모른다 → 로그로 찾는다.

## 모을 것 (읽기만. Pi 는 키 `ssh -i ~/.ssh/e111_pi ssafy-0N@192.168.30.58/.84`, 03·04 금지)
1. 두 단말 `~/e111-hotspot/20261110-170601-host/`, `20261110-170411-join/` 전체(run.log, summary.md, baseline·hotspot·monitor·payload). 복사해 이 폴더 raw/ 에.
2. 두 단말 journal 17:00~17:40: `journalctl --user -u e111-backend -u e111-kiosk -o short-iso-precise` 와 시스템 쪽 NetworkManager·mosquitto(`journalctl -u NetworkManager -u mosquitto`, sudo 없이 되는 만큼). raw/ 에.
3. 계측 줄로 발화별 구간 표: `python -m tools.utt_trace`(backend/tools/utt_trace, 사용법은 그 README·--help). 발언권 요청·승인·반납, 말 끝 → STT → MT → TTS → 상대 이어폰 첫 소리. 발화가 없으면 「발화 없음」으로 적는다.
4. Grafana·Loki(EC2): 17:00~17:45 구간 status·spec·log 줄이 복귀 뒤 채워졌는지. logship 은 `--after-cursor` 로 이어 올린다(e111-logship:168-181). Loki 가 늦은 옛 시각 줄을 받았는지 실제로 쿼리(EC2 접속 `set -a; . ~/.config/e111/ec2.env; set +a; ssh -p "${EC2_SSH_PORT:-22}" -i "$EC2_KEY" "$EC2_USER@$EC2_HOST"` 후 로컬 Loki API, 또는 /srv/e111-logs/ssafy-0N/ssafy-0N-2026-11-10.jsonl 을 시각으로 거름). 단말 줄 수와 EC2 줄 수 비교. 전원·온도·CPU(텔레메트리, -207) 시험 구간 값도 뽑는다.
5. 대시보드 화면 캡처(가능하면 Grafana 렌더 API 또는 Playwright 로 e111-pi 대시보드 17:00~17:45).

## 보고서
- 카파시 스타일(결론 1~2줄 → 근거 표·숫자 → 사실과 다른 곳 → 확인하지 않은 것). 그림 1장(시간선: on → 핫스팟 → 붙음 → 전환 → 끝 → 복귀, 각 시각).
- 「부족했던 점」: 오늘 실제로 막힌 것 위주. 예: 고정 T+4 대기(02 는 70초 만에 붙었는데 4분 기다림), on 부터 T 까지 3분 규칙과 PSK 단말마다 두 번, sudo 자동 입력 실패와 창 닫힘, 시험 중 노트북이 E111-TEST 로 가면 관제가 끊김(관측 수단 없음), Grafana 「연결 단말」이 3분 늦게 바뀌고 자체망 안은 못 봄, journal 상한 200M 에 180M, 2회차 실패 원인. 각각 근거(로그 줄·시각).
- 「고도화 제안」: 효과 큰 순, 각각 예상 효과·비용·스토리 초안 제목(명사형). 예: 붙음 감지 즉시 전환, PSK 미리 받기(파일 아님, 한 번 입력으로 두 단말), 자체망 안 관측(01 에 로컬 수집기·작은 대시보드), 시험 시나리오 자동 발화(WAV 재생)로 사람 없이 재기, 복귀 뒤 자동 보고서 생성.
- 산출: 이 폴더 REPORT.md 와 TeX PDF(11/09 보고서 양식 `~/1557591/job/projects/S15P31E111/reports/2026-11-10/branches/preamble.tex`, tectonic 으로 컴파일, 결과 `~/1557591/job/projects/S15P31E111/reports/2026-11-10/softap/E111_자체망시험_1110.pdf`, Downloads 에도 사본). PDF 는 pdftoppm(메모리 reference-wsl-pdf-tools)으로 쪽마다 렌더해 넘침·깨짐 확인.
- 맨 끝 줄 DONE. 저장소·GitLab·Jira·Pi 쓰기 금지.
