> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# E111 보안 점검 보고서 (OWASP 기준, 2026-11-06)

기준: origin/develop `66fe017`. 읽기 전용 점검이다. 코드, 커밋, push, Jira, Pi, EC2·공개 주소는 건드리지 않았다.
재현 환경: 노트북 WSL2, 전용 브로커(빈 포트, 127.0.0.1), mosquitto 2.0.18, Python 3.13.13, paho 2.1.0, aiohttp 3.14.5. 단말 고정 판은 mosquitto 2.0.21 이다(`infra/version-pins.txt:17`). 재현 프로세스는 전부 내렸고, 시스템 1883 은 쓰지 않았다.

## 1. 결론

"오프라인이라 안전하다"는 인터넷 쪽 공격에만 맞다. 위험은 같은 Wi-Fi 안, 단말 자체, 그리고 **제품이 아닌 공개 EC2** 에 있다.

1. **메시지 하나로 전 단말이 꺼진다 (S-01, 재현).** 익명으로 retained 메시지 한 개를 넣으면 진행자·참여자가 모두 죽고, 재시작해도 또 죽는다. 브로커를 재시작해야 풀린다.
2. **익명 브로커로 남의 마이크를 켠다 (S-02·03·04·05, 재현).** 위조 `floor_state` 한 개로 마이크가 열렸고 1.0초 뒤 받아 적힌 문장이 공격자에게 왔다. 위조 자막, 진행자 무력화도 된다. 개발 중에는 공용 `SSAFY_202` 에 붙은 사람이면 조건이 충족된다(`infra/os-install.md:128`).
3. **대화 문장이 로그를 타고 공개 EC2 까지 간다 (S-08·09, 코드 읽음).** 로그 운반을 켠 단말의 문장이 EC2 에 쌓이고, EC2 원본을 지우는 자리는 저장소에 없다. 인터넷에 열린 Grafana 로그인 하나가 그 앞을 막는다.

**시연 전에 꼭 고칠 것:** ① S-01 경계 처리 (사본에서 확인, 약 20줄) ② 브로커 크기·접속 상한과 복구 절차 (S-07) ③ 문장 로그 제거, 시연 이미지에서 로그 운반 제거 (S-08) ④ 인증 여부 결정. 안 쓰면 5절 조건을 지킨다.

## 2. 공격 경로

| # | 공격자 | 필요한 조건 | 닿는 곳 | 피해 |
|---|---|---|---|---|
| P1 | 교육장 사람 (개발 중) | `SSAFY_202` 접속, 공용 비밀번호 (`infra/os-install.md:128`). 단말 주소는 저장소에 있다 (`infra/remote-access.md:28`) | 브로커 1883, SSH 22 | S-01~07, S-13 |
| P2 | 핫스팟에 붙은 기기 (시연) | 핫스팟 비밀번호. 단말 SD 에서도 얻는다 (P3) | 브로커 1883, SSH 22 | 위와 같다 |
| P3 | 단말을 손에 쥔 사람 | 물리 접근, USB 키보드 또는 SD 리더 | SD 전체, 키오스크, 로그 | 비밀번호·키·대화 로그 (S-11·12) |
| P4 | 화면 앱에 값을 넣는 사람 | P1·P2 의 위조 발화 | 화면 앱 표시 | XSS 는 막힘. 거짓 문장은 표시됨 (S-05) |
| P5 | 인터넷의 누구나 | 없음 | nginx 443: Grafana 로그인, 미리보기, `/ws`, `/__state` | S-09·10, 로그 열람은 로그인 뚫린 뒤 |
| P6 | 개발 경로 | 팀원 계정, 패키지·모델 출처, 탈취한 키 | CI, Pi 러너, 배포, 로그 키 | S-17·18·19 |
| P7 | 로그를 볼 수 있는 사람 | 단말 로그인 또는 Grafana 계정 | 대화 문장 | S-08 |

P4 의 `/ws`·`/healthz`·번들은 같은 Wi-Fi 에서 닿지 않는다. 127.0.0.1 로만 듣는다 (B, `backend/httpd.py:29`).

## 3. 발견 목록

표기: 재현 = 이번에 돌려 봄. 코드 = 읽기만 함. 심각도는 왼쪽이 오프라인 시연, 오른쪽이 공개 EC2 다. `-` 는 해당 없음. 크기 S 는 반나절 이하, M 은 1~2일, L 은 3일 이상이다 (의견).

| ID | 오프라인 / EC2 | 내용 | OWASP | 근거 | 확인 | 고치는 법 | 크기 |
|---|---|---|---|---|---|---|---|
| S-01 | **CRITICAL** / - | 메시지 하나로 프로세스 종료. retained 면 재시작마다 죽음 | IoT I2, Web A10, API10, ASVS V15·V16 | `backend/control/node.py:176-178`[^1], `:525-578`, `floor_link.py:55-58`, `presence.py:161-164`, `device_info.py:71-74`, `device_link.py:90-92`[^2], `infra/systemd/e111-backend.service:15,33-34` | 재현 R5·R6 | `consume` 에 사건 단위 경계, `change.get("device")`. 사본에서 R5·R6 통과, `test_node.py` 48개 통과 (R14) | S |
| S-02 | **HIGH** / - | 브로커 익명, ACL 없음, 모든 주소에서 들음. 도청과 전 토픽 쓰기 | IoT I2·I9, Web A01·A02·A07, API2·API5, ASVS V6·V8 | `infra/scripts/mosquitto/e111.conf:3-4`[^3], `setup_base.sh:93-94` | 재현 R1 | 단말별 사용자 + ACL + `use_username_as_clientid` (A1 에서 확인). `node.py` 에 자격 증명 추가 | L |
| S-03 | **HIGH** / - | 위조 `floor_state` 로 남의 마이크 개방, 문장 탈취 | IoT I6, Web A01·A06, ASVS V8·V14 | `floor_link.py:153-174`(sender 를 안 묶음), `:236-247`, `device_link.py:95-101`, `node.py:215` | 재현 R3·R11 | ACL 로 `floor/state` 쓰기를 진행자만. 진행자가 그 토픽을 구독해 남의 글을 덮고 경고 | S-02 + S |
| S-04 | **HIGH** / - | 진짜 epoch + 큰 seq 로 진행자 무력화. 진행자를 재시작할 때까지 안 풀림. 줄도 안 남음 | Web A06·A09, IoT I2 | `floor_link.py:236-238`[^4], `node.py:515` | 재현 R4 | ACL. 받는 쪽에서 seq 급등 거부와 버림 로그 (의견) | S-02 + S |
| S-05 | **HIGH** / - | 발화 위조·발언자 사칭. 자막과 소리로 나간다. 현장 안전 문장을 다루므로 피해가 크다 | Web A01·A08, IoT I2, API10 | `node.py:267`(토픽 버림), `receive_filter.py:241-265`, `:250-253`(다음 발언 번호면 #4·#5 건너뜀) | 재현 R2 | 토픽 끝 = `sender` 검사 (`parse_cmd` 와 같게), 앞선 발언 번호 상한, ACL | S |
| S-06 | MEDIUM / - | presence·Will·발언권 명령 위조, 단말 번호 가로채기 | IoT I2, Web A01·A07, API2·API5 | `presence.py:186`, `floor_link.py:95`(둘 다 같은 글자인지만 봄), `node.py:228` | 재현 R7·R8 | S-02 의 ACL 과 `use_username_as_clientid`. A1 에서 막힘 확인 | S-02 |
| S-07 | MEDIUM / - | 크기·접속·속도 상한 없음. 대기열 무제한. `queue.max_items` 는 문서에만 있음 | IoT I2, API4·API6, LLM10, ASVS V2 | `e111.conf`(상한 항목 없음), `floor.py:213`, `device-config.md:78`(backend 검색 0건), `device_b.py:353`, `receive_filter.py:147` | 재현 R9·R10 | `message_size_limit`, `max_connections`, 대기열·재생 줄 상한. 4096 이하는 금지: R15 주의 | S |
| S-08 | MEDIUM / **HIGH** | 대화 문장이 journald → 로그 운반 → EC2 로 간다. EC2 원본을 지우는 자리 없음 | IoT I6·I7, Web A09, LLM02, ASVS V14·V16 | `node.py:309`[^5], `device_b.py:989-995,1080-1087`, `setup_base.sh:122-125`, `e111-logship:21`, `loki.yaml:32` | R3 은 재현, 나머지 코드 | 문장 대신 글자 수·utt 키. `보냄 #N:` 앞부분은 유지 (`monitoring/README.md:263-265`). 원본 보존 기간을 정해 지움 | S |
| S-09 | - / **HIGH** | 공개 Grafana 앞이 로그인 하나. 첫 계정은 기본값, 시도 수 제한 없음, 컨테이너 강화 없음 | Web A02·A07, IoT I1·I3, ASVS V6·V13 | `monitoring/README.md:67,177-178`, `nginx/e111-grafana.conf:43-48`, `ec2/compose.yaml:32-57` | 코드 | 터널 전용 또는 허용 주소 제한, `limit_req`, 미리보기 수준의 compose 제한 | S |
| S-10 | - / MEDIUM | 미리보기: 인증 없는 `/__state`, 연결·속도 상한 없음, 보안 머리글 없음. nginx 를 Grafana 와 같이 쓴다 | Web A01·A02, API4·API5, ASVS V3 | `preview/server.py:211-218,248`, `preview/README.md:30`, `nginx/e111-grafana.conf:21-37` | 재현 R12 (로컬) | `limit_conn`·`limit_req`, 패널에 간단한 인증 또는 POST 차단 | S |
| S-11 | MEDIUM / LOW | SD 평문: 핫스팟 비밀번호, 무암호 로그 키, 로그 | IoT I7·I10, ASVS V14 | `device-config.md:16`, `monitoring/README.md:80`, -62 `wifi_profiles.sh:17` | 코드 | 시연 이미지에서 키 제거 (`monitoring/README.md:150-159`), 행사마다 비밀번호 교체 | S |
| S-12 | MEDIUM / - | 키오스크 탈출 방어 없음. 개발자 도구·주소 차단 정책과 키 바인딩 설정이 저장소에 없음 | IoT I9·I10 | `infra/scripts/kiosk.sh:54-58`, `infra/systemd/README.md:11` | 코드 (Pi 동작 미확인) | Chromium 정책, labwc 단축키 제거, USB 마개 (의견) | S |
| S-13 | MEDIUM / - | SSH 비밀번호 로그인, 저장소에 방화벽 설정 없음, 사용자 이름이 저장소에 적혀 있음. sudo 비밀번호는 있음 | IoT I1·I2·I9, Web A07 | `infra/os-install.md:56`, `infra/remote-access.md:28`, `version-pin.md:78` | 코드 | 운용 이미지는 키 전용 + `AllowUsers`. nft 로 필요한 포트만 (의견) | S |
| S-14 | LOW / - | 핫스팟: 8자 허용, AP 격리·PMF 없음, 시험 스크립트가 비밀번호를 명령 인자로 넘김 | IoT I1·I7 | `hotspot_test.sh:33,42,45`, -62 `wifi_profiles.sh:93,101-127` | 코드 | -62 에 16자 이상과 `ap-isolation` 추가. PMF 는 하드웨어 확인 후 | S |
| S-15 | LOW / - | `/ws`: Origin 검사 없음, 3MB 수용, 연결 수 상한 없음, 진행자 명령에 인증 없음. 다만 127.0.0.1 전용 | Web A01, API2·API4·API5, ASVS V4 | `device/screen_ws.py:506,511,541-542` | 재현 W1~W6 | Origin 허용 목록, `max_msg_size=4096` (미리보기와 같게), 연결 상한, `RecursionError` 처리 | S |
| S-16 | LOW / - | MQTT 평문. 같은 비밀번호를 쥔 사람은 캡처로 읽는다 (의견) | IoT I7, Web A04, ASVS V12 | `e111.conf:3` | 코드 | 5절 받아들임 후보. 필요하면 TLS | M |
| S-17 | MEDIUM / - | AI 의존성에 해시·상한이 없음. Gemma·합성·quickmt 모델 해시 없음. Gemma lock 에 알려진 취약점 | IoT I4·I5, Web A03·A08, LLM03·LLM04 | `ai/pyproject.toml`, `ai/requirements/pi.txt:2`, `ai/models/models.yaml:6,24,29`, `download.py:21-25`, `install_model.sh:27`, `version-pins.txt:36-38` | D: 감사 재현, 나머지 코드 | ai 해시 고정판, 모델 전부 SHA256, 반입 때 검사 | M |
| S-18 | LOW / MEDIUM | 배포·운반 SSH 첫 접속 무조건 신뢰. 비밀번호 쓰는 도구는 모든 호스트 키 수락. tar 제외가 `.gitignore` 보다 좁음. 단말 키로 다른 단말 폴더에 쓸 수 있음 (의견) | Web A02·A08, IoT I3 | `check_devices.py:29,31`, `deploy.sh:25,45-46`, `e111:23`, `e111-logship:311`, `monitoring/README.md:89` | 코드 | known_hosts 고정, `RejectPolicy`, 제외 목록 통일, 단말별 폴더로 rrsync 제한 | S |
| S-19 | LOW / LOW | CI: MR 수동 잡이 Pi 러너에서 돈다 (러너 등록 미확인). 고정 안 된 설치. 비밀 검사 잡 없음 | Web A03·A08 | `.gitlab-ci.yml:60,92,105-127,172` | 코드 | Pi 잡은 보호 브랜치만, 설치 고정, gitleaks 잡 | S |
| S-20 | LOW / LOW | 저장소 이력에 비밀번호 모양의 값 두 자리. 같은 값이고 예시 단어가 없음. 실제 값인지 미확인 | Web A02, ASVS V13 | 커밋 `c19dd6d` `docs/03-cs/network/wifi-softap.md:117`, `ea1b227` `docs/01-requirements/_wip/extract-network-system.md:800` | 패턴 검사 (값 안 옮김) | 사람이 대조. 실제 값이면 교체 | S |
| S-21 | LOW / LOW | 로그 위조: 받은 글자를 줄바꿈 처리 없이 찍음. 대시보드가 그 줄을 정규식으로 센다 | Web A05·A09, ASVS V1·V16 | `node.py:466`, `device_b.py:919,1010`, `monitoring/README.md:263` | 코드 | `%r` 또는 제어 문자 제거 | S |
| S-22 | LOW / - | Gemma 모드에서 말로 프롬프트 주입 가능. 단말 기본은 quickmt 라 프롬프트가 없다. 도구 없음 | LLM01 | `ai/src/interp/mt/prompt.py:27`, `ai/config/pi.yaml:11` | 코드 (모델 안 돌림) | Gemma 를 쓸 때만 구분자·출력 길이 상한 | S |
| S-23 | LOW / - | 평가 음성 105개가 저장소와 모든 단말에 간다. 화자 동의 여부 모름 | IoT I6, ASVS V14 | `git ls-files eval/asr/data`, `deploy.sh:22`, `eval/asr/README.md:39` | 코드 | 배포 경로에서 `eval` 제외, 저장소 공개 전 확인 | S |

[^1]: `node.py:176-178`. `RecursionError` 와 `ValueError`(큰 정수)가 안 걸린다.
    ```python
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
    ```
[^2]: `device_link.py:90-92`. `change.device` 를 검사하는 곳이 없어 `KeyError` 가 난다. `consume` 에 경계가 없어 프로세스가 끝난다.
    ```python
    if (change.get("kind"), change.get("reason")) == (Kind.REVOKE.value, EndReason.BARGE_IN.value) \
            and change.get("device") != self.node.name:
        self.send(StopPlay(change["device"]))
    ```
[^3]: `e111.conf:3-4`.
    ```
    listener 1883 0.0.0.0
    allow_anonymous true
    ```
[^4]: `floor_link.py:236-238`. 보낸 쪽을 안 묻는다. 큰 seq 를 먼저 넣으면 진짜 진행자 글이 버려진다.
    ```python
    if data["epoch"] == self.epoch:
        if data["seq"] < self.seq or (data["seq"] == self.seq and self.synced):
            return False  # §4.4 받을 때 2
    ```
[^5]: `node.py:309`.
    ```python
    err(f"보냄 #{msg['index']}: {msg['text']}")
    ```

### 재현 기록

모두 로컬 프로세스다. 스크립트: `/tmp/claude-1000/-home-ssafy-orca-workspaces-S15P31E111-security-owasp-review/db89b107-e647-458a-a38e-4adb3e0e449e/scratchpad/repro/` (임시 폴더). 대부분 가짜 B(`control.node`) 회차다. R11·W·R13 만 진짜 `DeviceB` 다(소리는 WAV, 모델은 목 엔진).

| ID | 한 일 | 결과 |
|---|---|---|
| R1 | 익명으로 `e111/#`, `$SYS` 구독 | 발화 원문, retained `floor/state`·presence·info, `$SYS` 전부 읽힘 |
| R2 | 위조 발화 (없는 단말 + 다음 발언 번호 / 다른 토픽 + 현재 발언자 이름) | 참여자·진행자에 둘 다 찍힘 |
| R3 | 새 epoch `floor_state` retained, 03 을 발언자로 | 03 `나: 발언 중`, 승인 없이 `보냄 #1: …`. 진행자의 다음 알림이 덮음 |
| R4 | 진짜 epoch + seq 10^12 | 진행자 승인 뒤 02·03 발언권 줄 0, 세션 종료도 0. 진행자 재시작으로 풀림 |
| R5 | `change.device` 를 뺀 `floor_state` retained | 02·03 `exit 1`, `KeyError: 'device'`. 진행자 resync 가 덮어 재시작하면 살아남 |
| R6 | 깊은 JSON(`[` 20만 개) retained, 토픽 `e111/v1/utterance/x` | 세 프로세스 `exit 1`, `RecursionError`. 재시작 3회 모두 다시 죽음 |
| R6b·c | 5000자리 정수 / 깊은 JSON 을 presence·명령·info 토픽에 | 정수·presence 는 셋 다 죽음. 명령·info 는 진행자만 죽음 |
| R7 | presence 위조 / Will 위조 / 같은 번호 8회 접속 | 02·03 `연결 끊김`, 발언자 `revoke disconnect`, 이후 승인 `device_disconnected`. 같은 번호는 끊김 줄 16개 (회수까지는 안 감) |
| R8 | 남의 이름으로 반납·요청·취소 | 전부 통과 |
| R9 | 없는 단말 500개 요청 | `floor_state` 500개, 마지막 7.1 KB, 단말당 합계 1.8 MB, 대기열 500 |
| R10 | 20MB 메시지 / 익명 300 접속 / 발화 2만 개 | 20MB 전달 0.29초 / 300개 성공 / 2만 개 전부 재생 쪽으로, 6.3초, RSS 48→54 MB, 거부 없음 |
| R11 | 진짜 `DeviceB`, 위조 `floor_state` 1개 | `마이크 열림 (발언 1, 1ms)`, 1.0초 뒤 공격자가 문장 받음. 진행자 불필요 |
| W1~W6 | `/ws`: Origin 위조, 깊은 JSON, 3·5MB, 500 연결, 참여자 승인, 진행자 세션 시작 | 101 접속 / 그 연결만 끊김 (프로세스 생존) / 3MB 수용, 5MB 끊김 / 500 성공 / `not_moderator` 거부 / 세션 시작됨 |
| B | 듣는 주소, 경로 탈출 4종 | `127.0.0.1` 만, LAN 주소 거부, 전부 404 |
| R12 | 미리보기 로컬 실행 | Origin 위조 POST 200, 남의 화면 바뀜, 보안 머리글 0, WS 1000개 성공 57 MB, 5KB 메시지는 1009 로 끊김, 경로 탈출 5종 404 |
| R13 | 빌드한 화면 앱 V1·V2 + Chromium 에 `<img onerror>`·`<script>`·`<svg onload>` 발화 | 글자로 표시, 실행 0, 요소 0, 오류 0 |
| R14 | 사본 `consume` 에 경계 추가 후 R5·R6 재실행 | 전부 생존, 독약이 남은 채 재시작해도 생존, 정상 회의 진행 |
| R15 | 복구, `message_size_limit 4096` | 토픽 비우기 또는 브로커 재시작으로 복구. 넘는 QoS 0 은 버림. **넘는 QoS 1 은 보낸 쪽 paho 2.1.0 네트워크 스레드가 `ValueError` 로 죽음** |
| A1 | 사용자·ACL·`use_username_as_clientid` conf | 익명 거부, 남의 토픽 쓰기 `Not authorized`, `floor/state` 는 진행자만, 남의 번호 가로채기 실패, 남의 presence 로 맡긴 Will 안 나감 |
| D | `npm audit`, `pip-audit` | 화면 앱 0건. `backend/requirements.lock.txt` 0건. `infra/gemma-translator/requirements.lock.txt` 는 anyio 3, certifi 2, filelock 9, urllib3 3건 (단말에서 닿는지는 미확인) |

A1 에서 쓴 ACL (스크래치 시험값, 임의 비밀번호, 파일 삭제함). 진행자 번호를 고정한 모양이라 역할 변경과 맞물린다.

```
user ssafy-01
topic write e111/v1/floor/state
topic read e111/v1/floor/cmd/+
pattern write e111/v1/utterance/%u
pattern write e111/v1/floor/cmd/%u
pattern write e111/v1/device/%u/presence
pattern write e111/v1/device/%u/info
pattern read e111/v1/utterance/+
pattern read e111/v1/floor/state
pattern read e111/v1/device/+/presence
pattern read e111/v1/device/+/info
```

### 이미 막혀 있는 것

| 항목 | 근거 |
|---|---|
| 화면 앱 XSS: 위험한 삽입 API 없음, 실행 안 됨 | R13, `frontend/src` 검색 0건 |
| `/ws`·`/healthz`·번들은 같은 Wi-Fi 에서 안 닿음 | B, `backend/httpd.py:29` |
| 정적 파일 경로 탈출 | B, R12 |
| 네트워크 입력이 명령·`eval` 로 안 감 (`backend`, `ai/src`, 미리보기 서버 검색) | `subprocess` 호출은 `backend/tools` 시험 도구에만 있다 |
| Grafana·Loki·미리보기 포트를 127.0.0.1 에만 엶 | `ec2/compose.yaml:34-35`, `preview/compose.yaml:15-16` |
| 미리보기 컨테이너 최소 권한, 메시지 상한 | `preview/compose.yaml:19-24`, `server.py:33,199` |
| 로그·배포 키를 rrsync 로 제한 | `monitoring/README.md:89`, `preview/README.md:94` |
| 배포 잡 보호 변수, 호스트 키 엄격 검사 | `.gitlab-ci.yml:177,184`, `preview/README.md:96` |
| 단말 lock 해시 고정, STT 모델 해시, 압축 해제 경로 차단 | `backend/requirements.lock.txt`, `install_stt_models.sh:19-21`, `download.py:32` |
| 현재 tree 에 실제 비밀 없음 (패턴 검사 한도 안에서). `hosts.example.json:2-4` 는 세 줄 같은 자리표시 단어 | 8절 |
| 음성 기본 저장 없음, 화면 앱 저장 없음, 프로필 tmpfs | `audio_out.py:209`·`audio_in.py:880` 은 시험 깃발일 때만, `kiosk.sh:6`, `frontend/src` 검색 0건 |
| 백엔드 일반 사용자 실행, sudo 비밀번호 필요 | `e111-backend.service:1`, `version-pin.md:78` |

### 개인정보: 대화와 음성이 남는 곳

| 위치 | 무엇 | 기간 | 근거 |
|---|---|---|---|
| 단말 journald | 말한 단말: 원문. 받은 단말: 번역문 (`--mic` 회차) | 영구, 상한 200MB | `node.py:309`, `device_b.py:989-995`, `setup_base.sh:122-125` |
| `~/e111-logship/out` | 같은 줄 (운반을 켠 단말) | 올린 뒤 7일 | `e111-logship:51,339-358` |
| EC2 `/srv/e111-logs` | 같은 줄 | **지우는 자리 없음** | `git grep` 결과 없음, `alloy` 는 읽기 전용 (`compose.yaml:27`) |
| EC2 Loki | 같은 줄 | 14일 | `loki.yaml:32` |
| Wi-Fi 구간 | 원문 평문 | 전송 중 | `e111.conf:3` |
| 브로커 | retained 상태만. 발화는 retained 아님 | 재시작하면 사라짐 | `e111.conf:5`, `node.py:306` |
| 화면 앱 | 메모리만 | 탭이 살아 있는 동안 | `sessionStore.tsx:124-125` |
| 음성 | 메모리만 (기본 회차) | 처리 중 | 위 표 |
| 평가 데이터 | WAV 105개 (spkA) | 저장소 이력, 단말 복사본 | S-23 |
| `interp` 의 `asr_segment`·`mt_done` 문장 | 단말 백엔드에서는 안 남음. `setup_logging` 을 `ai/tools/check_e2e.py:84` 만 부른다 | - | `sensevoice.py:217`, `quickmt.py:188` |

`e111-backend.service:23` 기본 깃발은 `--gpio` 라 가짜 B 다. 실제 단말이 `--mic` 인지는 `backend.env` 에 달렸다 (8절).

## 4. OWASP 대응표

판정: 위험 = 고칠 것 있음. 일부 = 일부만 해당. 양호 = 확인했고 문제 없음. N/A = 해당 없음.

### IoT Top 10 (2018, 주 기준)

출처: https://owasp.org/www-project-internet-of-things/ , https://owasp.org/www-pdf-archive/OWASP-IoT-Top-10-2018-final.pdf

| 항목 | 판정 | 내용 |
|---|---|---|
| I1 Weak, Guessable, or Hardcoded Passwords | 일부 | 브로커는 비밀번호 자체가 없음. Grafana 첫 계정 기본값. Pi 비밀번호 강도 미확인 (S-02·09·13·14) |
| I2 Insecure Network Services | 위험 | 1883 익명, SSH (S-01~07, S-13) |
| I3 Insecure Ecosystem Interfaces | 위험 | Grafana, 미리보기, rsync (S-09·10·18) |
| I4 Lack of Secure Update Mechanism | 일부 | SSH 배포, 서명 없음, 세션 중 배포 차단 있음 (`deploy.sh:53-71`), 모델 해시 일부 (S-17) |
| I5 Use of Insecure or Outdated Components | 일부 | 백엔드·화면 앱 깨끗, Gemma lock 취약점, AI 고정 안 됨 (S-17) |
| I6 Insufficient Privacy Protection | 위험 | 마이크 개방, 문장 로그, 평가 음성 (S-03·08·23) |
| I7 Insecure Data Transfer and Storage | 일부 | MQTT·SD 평문 (S-08·11·16) |
| I8 Lack of Device Management | 일부 | 점검·버전 대조 도구 있음. 분실 단말 처리와 키 회수 일람 없음 (의견) |
| I9 Insecure Default Settings | 위험 | `allow_anonymous`, SSH 비밀번호 (S-02·13) |
| I10 Lack of Physical Hardening | 위험 | SD, USB, 키오스크 (S-11·12) |

### Top 10 (Web, 2025)

출처: https://top10.owasp.org/2025 . 적용 범위: 화면 앱, `/ws`, EC2.

| 항목 | 판정 | 내용 |
|---|---|---|
| A01:2025 Broken Access Control | 위험 | `/__state`, 공개 패널, `/ws` 명령 (S-10·15), MQTT 쪽 S-02 |
| A02:2025 Security Misconfiguration | 위험 | 머리글·상한·컨테이너 제한 없음 (S-09·10) |
| A03:2025 Software Supply Chain Failures | 일부 | S-17·19 |
| A04:2025 Cryptographic Failures | 일부 | LAN 평문은 S-16. EC2 TLS 는 certbot 이 넣는다고 적혀 있으나 사본 미확인 |
| A05:2025 Injection | 양호에 가까움 | XSS 막힘 (R13), 명령 주입 없음, 로그 주입만 (S-21) |
| A06:2025 Insecure Design | 위험 | 진행자 신원을 확인할 방법이 없음 (S-03·04) |
| A07:2025 Authentication Failures | 위험 | S-02·09·13 |
| A08:2025 Software or Data Integrity Failures | 일부 | 모델 해시, 위조 상태 수용 (S-05·17·18) |
| A09:2025 Security Logging and Alerting Failures | 일부 | 위조·seq 버림 줄 없음 (S-04), 문장 과다 기록 (S-08) |
| A10:2025 Mishandling of Exceptional Conditions | 위험 | S-01 |

### API Security Top 10 (2023)

출처: https://api-security.owasp.org/editions/2023/en/0x11-t10 . 적용 범위: WebSocket 명령 면.

| 항목 | 판정 | 내용 |
|---|---|---|
| API1:2023 Broken Object Level Authorization | N/A | 사용자별 객체가 없음. 대상 단말은 진행자 단말에서 판정 |
| API2:2023 Broken Authentication | 일부 | `/ws` 무인증, 127.0.0.1 전용 (S-15) |
| API3:2023 Broken Object Property Level Authorization | N/A | 쓰는 속성 면이 없음 |
| API4:2023 Unrestricted Resource Consumption | 일부 | 연결 수·크기 (S-07·10·15) |
| API5:2023 Broken Function Level Authorization | 일부 | 진행자 명령 무인증 (S-15), `/__state` (S-10). 역할 판정은 A 가 함 (W5) |
| API6:2023 Unrestricted Access to Sensitive Business Flows | 일부 | 요청·발화 홍수 (S-07) |
| API7:2023 Server Side Request Forgery | N/A | 서버가 입력 URL 로 요청하지 않음 |
| API8:2023 Security Misconfiguration | 일부 | Origin 없음 (S-15) |
| API9:2023 Improper Inventory Management | 일부 | 미리보기 서버가 손으로 맞춘 사본 (`preview/README.md:32`) |
| API10:2023 Unsafe Consumption of APIs | 위험 | 다른 단말 메시지를 믿고 처리 (S-01·03·05) |

### Top 10 for LLM Applications (2025)

출처: https://genai.owasp.org/llm-top-10/ . 단말 기본 번역기는 quickmt 다 (`ai/config/pi.yaml:11`). LLM 은 Gemma 로 돌릴 때만 해당된다.

| 항목 | 판정 | 내용 |
|---|---|---|
| LLM01:2025 Prompt Injection | 일부 | Gemma 일 때 말로 주입 가능, 도구 없음 (S-22). quickmt 는 프롬프트 없음 |
| LLM02:2025 Sensitive Information Disclosure | 일부 | 번역문이 로그로 나감 (S-08) |
| LLM03:2025 Supply Chain | 위험 | 모델 해시 없음 (S-17) |
| LLM04:2025 Data and Model Poisoning | 일부 | quickmt 를 손으로 복사, 해시 없음 (`models.yaml:29-36`) |
| LLM05:2025 Improper Output Handling | 양호 | 글자로 표시 (R13). 합성 입력으로만 감. 실제 모델 출력은 미실행 |
| LLM06:2025 Excessive Agency | N/A | 도구·함수 호출 없음 |
| LLM07:2025 System Prompt Leakage | N/A | 프롬프트에 비밀 없음 (`prompt.py:21-28`) |
| LLM08:2025 Vector and Embedding Weaknesses | N/A | 임베딩·검색 없음 |
| LLM09:2025 Misinformation | 일부 | 오역이 안전 문장에 닿을 수 있음. 평가 스토리 몫, 공격 아님 (의견) |
| LLM10:2025 Unbounded Consumption | 일부 | 재생 줄 상한 없음 (`device_b.py:353`). 글자 수는 500 으로 막음 (`receive_filter.py:28`) |

### ASVS 5.0.0 (장 단위만)

출처: https://asvs.owasp.org/ , https://github.com/OWASP/ASVS/tree/master/5.0/en

| 장 | 판정 | 내용 |
|---|---|---|
| V1 Encoding and Sanitization | 일부 | 화면 양호, 로그 S-21 |
| V2 Validation and Business Logic | 위험 | 타입은 보지만 크기·깊이는 안 봄 (S-01·07) |
| V3 Web Frontend Security | 일부 | 공개 미리보기 머리글 (S-10) |
| V4 API and Web Service | 일부 | S-15 |
| V5 File Handling | 양호 | B, R12, `download.py:32` |
| V6 Authentication | 위험 | S-02·09·13 |
| V7 Session Management | 일부 | Grafana 쿠키 Secure (`compose.yaml:51`). 세션 정책은 미확인 |
| V8 Authorization | 위험 | S-02·03 |
| V9 Self-contained Tokens | N/A | 토큰 없음 |
| V10 OAuth and OIDC | N/A | 안 씀 |
| V11 Cryptography | 일부 | 자체 암호 없음, WPA2·TLS 에 맡김 |
| V12 Secure Communication | 일부 | S-16 |
| V13 Configuration | 일부 | S-02·09·20 |
| V14 Data Protection | 위험 | S-08·11 |
| V15 Secure Coding and Architecture | 위험 | S-01·17 |
| V16 Security Logging and Error Handling | 위험 | S-01·08·21 |
| V17 WebRTC | N/A | 안 씀 |

## 5. 설계 결정으로 받아들일 후보

정하는 것은 사용자 몫이다. 조건을 지킬 수 없으면 후보에서 뺀다.

| 후보 | 조건 |
|---|---|
| MQTT 인증 없음 (S-02~06) | S-01·07 은 먼저 고친다. 핫스팟 비밀번호는 16자 이상, 팀만 안다. 단말을 참석자에게 맡기지 않는다. 개발 중 공용 Wi-Fi 에서 받는 위조·도청은 감수한다 |
| MQTT TLS 없음 (S-16) | 위 조건과 같다. 민감한 대화를 시연에 쓰지 않는다 |
| `/ws` 인증 없음 (S-15) | 127.0.0.1 유지. 키오스크가 외부 페이지를 열지 않음. Origin·크기 상한은 작으니 넣는 쪽을 추천 (의견) |
| SD 암호화 없음 (S-11) | 무인 부팅과 충돌한다. 단말을 팀이 관리한다. 시연 이미지에 로그 키가 없다. 행사 뒤 비밀번호를 바꾼다 |
| 미리보기 로그인 없음 (S-10) | 이미 README 에 받아들인 결정이다 (`preview/README.md:30`). 가짜 데이터만 둔다. 속도 상한은 추가 |
| 키오스크 키 조합 잔존 (S-12) | 키보드를 안 주고 USB 가 가려져 있다 |
| 개발 중 SSH 비밀번호 (S-13) | 운용 이미지에서 끈다 |
| WPA2 / PMF 없음 (S-14) | 하드웨어가 지원하지 않으면 받아들인다. 끊김 공격은 시연에서 감수 |
| Gemma 모델 해시 없음 (S-17 일부) | quickmt 가 기본으로 남는 동안 |

## 6. 고치는 순서와 Jira 초안

포인트는 추천이다 (의견). 팀 환산표를 확인하지 않았다. 작성은 사람이 한다.

| 순서 | 제목 | 포인트 | AC | 겹치는 곳 |
|---|---|---|---|---|
| 1 | `[be-fix]` 받은 메시지 하나로 단말이 꺼지지 않게 한다 | 2 | R5·R6·R6b·R6c 입력에 세 프로세스 생존. 실패 줄은 `LogGate` 로 제한. 시험 추가 | 없음 |
| 2 | `[infra-feature]` 브로커 크기·접속 상한과 복구 절차 | 1 | `e111.conf`, `setup_base.sh:92-99` 일치. `message_size_limit` 는 정상 최대보다 크게(16 KB 추천, 의견). R15 를 알고 정함. 운용 가이드에 복구 절차 | 없음 |
| 3 | `[be-fix]` 대화 문장을 로그에 남기지 않는다 | 2 | `node.py:309`, `device_b.py` 문장 줄을 글자 수로. `보냄 #N:` 유지, 대시보드 값 유지. 시험 깃발은 켤 때만 | -115 대시보드 |
| 4 | `[be-fix]` 발화 토픽·발신자 일치, 앞선 번호 상한, 대기열·재생 줄 상한 | 3 | R2, R9, R10 재실행 결과 위조 차단·상한 동작. `queue.max_items` 를 실제로 읽음 | 화면 쪽 대기열 표시 |
| 5 | `[infra-fix]` 공개 EC2 축소: Grafana 접근 제한, nginx 상한, 로그 원본 보존 | 3 | 결정한 접근 방식 동작. 원본 N일 뒤 삭제. Loki 와 보존 기간 일치. 미리보기 상한 동작 | -123, -181 |
| 6 | `[be-feature]` + `[infra-feature]` 브로커 단말별 인증·ACL (7절 결정 시) | 5 | R1~R4, R7, R8 실패. 정상 회의 통과. 12개 파일 수정: `backend/control/{node,presence,sub}.py`, `backend/tools/e2e_demo/common.py`, `infra/scripts/{deploy.sh,e111,hotspot_test.sh,setup_base.sh,README.md}`, `infra/version-pin.md`, `sim/{device/stub_device.py,docker-compose.yml}`, 브로커 시험 2개 | -62 `wifi_profiles.sh:288` 익명 시험, -63 역할 유닛, -68 이미지 |
| 7 | `[infra-feature]` 운용 이미지 잠금: SSH 키 전용, Chromium 정책, 로그 키·파일 삭제 | 3 | 8절 명령 결과가 조건과 일치. 체크리스트에 포함 | -65, -68 |
| 8 | `[be-fix]` `/ws` Origin·크기·연결 수 | 1 | W1·W3·W4 거부. 키오스크 정상 동작 | -65 `kiosk.sh` |
| 9 | `[ai-chore]` AI 의존성과 모델 전부 해시 고정 | 3 | 해시 lock 설치, `--check` 로 모델 전부 검사. Gemma lock 판 올림 또는 사용 안 함 판정 | 없음 |
| 10 | `[infra-chore]` 배포·CI 정리 | 2 | known_hosts, `RejectPolicy`, 제외 목록, Pi 잡 제한, 비밀 검사 잡 | 없음 |

진행 중 스토리와 겹치는 곳 (둘 다 로컬 브랜치, `ls-remote` 에 없음, 작업 트리 깨끗):

| 스토리 | 이미 다루는 것 | 다루지 않는 것 |
|---|---|---|
| `-65` 오프라인 잠금 (`a9bb845`) | 시간 동기, apt, VNC·Pi Connect, 로그 운반 타이머와 설정 치움 (`offline_lockdown.sh:29-42,137-160`), Chromium 외부 이름 차단 | mosquitto, sshd, 방화벽, journald, `~/.ssh/e111_logship`, `~/e111-logship/out`, Chromium 정책 (스크립트 검색 0건) |
| `-62` Wi-Fi 프로필 (`a8e955c`) | 비밀번호 파일 0600, 명령 인자로 안 넘김, NAT 끔, 기본 경로 안 받음, WPA2 고정 | 8자 하한, `ap-isolation`, PMF, 브로커 인증이 들어오면 `wifi_profiles.sh:288` 이 깨짐 |

`-62` 가 합쳐지기 전이면 16자·`ap-isolation` 은 그 스토리에 넣는 편이 작다 (의견).

## 7. 사용자가 정할 것

1. 시연 위협 모델: 단말을 참석자에게 맡기나? 핫스팟 비밀번호를 팀 밖에 주나?
2. MQTT 인증: 단말별 ACL (추천, 5포인트) / 공유 비밀번호 / 안 씀 (5절 조건).
3. 시연 이미지에 SSH 를 둘까? 운용 가이드는 노트북 접속을 전제로 한다 (`infra/ops-guide.md:91`).
4. 시험 때 문장 로그를 켤 깃발이 필요한가?
5. 공개 Grafana 를 유지할까, 터널 전용으로 돌릴까? 팀원이 계정을 어떻게 나눠 쓰는가?
6. EC2 원본 로그 보존 기간. 실제 대화가 올라간 적이 있으면 지울까?
7. 이력의 값 (S-20) 이 실제 비밀번호면 교체하고, 이력을 지울까?
8. 평가 음성의 화자 동의와 저장소 공개 계획.
9. 시연 날짜. 순서 1~3 은 그전에 끝내고, 나머지는 날짜에 맞춰 자른다.

## 8. 확인하지 않은 것

- **Pi 실제 상태 전부.** 접속하지 않았다. 듣는 포트, sshd, 방화벽, 실제 깃발, 키오스크 키 조합.
- **EC2 실제 상태 전부.** 스캔·로그인 안 했다. nginx 사본, TLS, 보안 그룹, Grafana 비밀번호 변경 여부, 계정, 시도 제한, 원본 로그 크기와 내용.
- Grafana·Loki·Alloy·nginx 판의 취약점, mosquitto 2.0.21 동작 차이.
- 진짜 Wi-Fi, 진짜 모델(SenseVoice·quickmt·Gemma·합성). R11 은 WAV 와 목 엔진이다. 실제 프롬프트 주입 결과도 안 봤다.
- 실제 마이크가 무음 한도(20초)로 닫히는 동안 위조를 반복했을 때의 동작.
- GitLab CI 변수의 Protected 설정, 키 등록 여부, Pi 러너 등록 여부, 열린 MR·Jira 상태.
- 코드 주석의 요구사항·결정 ID (N-, F-, D-). 출처가 저장소에 없어 근거로 쓰지 않았다.
- `pip-audit` 항목이 단말에서 실제로 닿는지. `ai/` 의존성은 고정판이 없어 감사하지 않았다.
- 비밀 검사 범위: 자체 패턴 검사, 추적 중인 텍스트 파일과 이력의 추가 줄. 음성·이진 파일·`package-lock.json` 은 뺐고 gitleaks 같은 전용 도구는 안 돌렸다.
- ASVS 는 장 단위로만 맞췄다. 요구사항 번호까지 대조하지 않았다.
- OWASP IoT 는 프로젝트 페이지에 2018 판만 보여 그것을 썼다. 최신 판 여부는 추가 확인하지 않았다.

### 사용자 터미널에서 돌릴 읽기 전용 명령

비밀 값을 찍지 않게 골랐다. 이 세션에서는 돌리지 않았다.

```bash
# 단말마다 (ssafy-NN, 보이는 창)
sudo ss -ltnp | grep -E ':(22|1883|5900|8000)\b'
sudo sshd -T | grep -E '^(passwordauthentication|permitrootlogin|maxauthtries|allowusers) '
sudo grep -rn -E '^(persistence|allow_anonymous|listener) ' /etc/mosquitto/   # 진행자 단말
sudo nft list ruleset | wc -l                 # 0 이면 방화벽 없음
systemctl is-enabled ssh mosquitto; systemctl --user is-enabled e111-logship.timer
cut -d= -f1 ~/.config/e111/backend.env 2>/dev/null; grep -c -- '--mic' ~/.config/e111/backend.env
ls -l ~/.config/e111/ ~/.ssh/; sudo ls -l /etc/e111/ /etc/NetworkManager/system-connections/
lsblk -f | grep -c crypto_LUKS                # 0 이면 암호화 없음
sudo grep -rl NOPASSWD /etc/sudoers /etc/sudoers.d/
grep -E '^autologin-user' /etc/lightdm/lightdm.conf
ls /etc/chromium/policies/managed/ 2>/dev/null; grep -c '<keybind' /etc/xdg/labwc/rc.xml ~/.config/labwc/rc.xml 2>/dev/null
journalctl --user -u e111-backend --no-pager | grep -c -E '보냄 #|옮김 \[|재생 \['   # 문장 줄 수만
journalctl --disk-usage; du -sh ~/e111-logship 2>/dev/null
```

```bash
# EC2 (사람이)
sudo ufw status verbose
sudo ss -ltnp | grep -E ':(22|80|443|3000|3100|8090)\b'
sudo docker ps --format '{{.Names}} {{.Image}} {{.Ports}}'
sudo nginx -T 2>/dev/null | grep -E 'ssl_protocols|limit_(req|conn)|server_tokens|add_header|worker_connections'
sudo sshd -T | grep -E '^passwordauthentication '
cut -d' ' -f1 ~/.ssh/authorized_keys | sort | uniq -c   # restrict 줄 수
du -sh /srv/e111-logs; sudo find /srv/e111-logs -name '*.jsonl' -mtime +14 | wc -l
sudo grep -rlE '"msg":"(보냄 #|옮김 \[|재생 \[)' /srv/e111-logs | wc -l   # 문장 든 파일 수만
```

```bash
# 노트북 (S-20. 값이 화면에 뜬다. 혼자 보고 대조한다)
git show c19dd6d:docs/03-cs/network/wifi-softap.md | sed -n 117p
```

복구 절차 (S-01 이 고쳐지기 전): 진행자 단말에서 `sudo systemctl restart mosquitto`. `persistence false` 라 retained 가 비워진다 (R15, `e111.conf:5`). 단, Debian 기본 설정과 합쳐졌을 때의 실제 값은 단말에서 미확인이다.

DONE
