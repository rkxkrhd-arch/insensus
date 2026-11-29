# 단말 설정 파일 형식·경로 (WP-106, D-33·D-83·D-11)

| 항목 | 내용 |
|---|---|
| 작성 | 2026-10-20 손정민 (인프라) |
| 상태 | **제안 → 이의 없으면 10/23 확정**. 읽고 쓰는 코드는 이정범(B-9), 형식·경로는 인프라 |
| 정본 | SRS §6.1. 이 문서가 그 §6.1을 채우는 초안 |
| 근거 | infra-spec §5.3, 멘토 없음(팀 결정 사항) |

## 1. 결정 (표준값으로)

| D | 질문 | 결정 | 이유 |
|---|---|---|---|
| D-33 | 단말 설정 저장 위치 | **파일 하나**, 사용자 홈 아래 `~/.config/e111/device.json` | 백엔드가 sudo 없이 읽고 써야 함. `/etc`·`/boot/firmware`는 root 전용 |
| D-83 | 공통 설정 위치·형식 | `/etc/e111/common.json`, root 소유 **읽기 전용**(0644) | 이미지에 굽는 값. 단말이 바꾸면 안 됨 |
| D-83 | 무선망 비밀번호 보관 | `/etc/e111/secrets.env`(0600, root), Git·문서에 안 적음. 이미지 만들 때 손으로 넣음 | F-14-R3 |
| 형식 | JSON vs TOML | **JSON** (둘 다) | 아래 §2 |
| D-11 | 단말 번호 형식 | `ssafy-NN` 두 자리, = 호스트 이름 = 물리 라벨 | 지금 상태 그대로. 바꿀 때 셋 다 같이 |
| D-77 | 구운 뒤 단말 번호 넣기 | 부트 파티션 `/boot/firmware/e111-device-id`에 한 줄 → 첫 부팅 oneshot이 호스트 이름·`device.json`에 반영 | PC에서 카드에 파일만 쓰면 됨 |

> SRS §6.1 의 예시는 `device.toml`로 적혀 있지만 형식은 "미정 ⚠️, 추천: JSON 또는 TOML 하나"다. 여기서는 JSON을 고른다(§2). TOML로 가기로 하면 키·규칙은 그대로 두고 확장자만 바꾼다.

### 2. 왜 JSON인가
- Python 표준 라이브러리로 **읽고 쓰기** 둘 다 됨. TOML은 읽기(`tomllib`)만 표준이고 쓰기는 `tomli-w` 의존성이 추가로 필요 → 해시 고정 lock에 패키지 하나 더
- 백엔드↔화면 WebSocket 이벤트가 이미 JSON이라 같은 직렬화 코드 재사용
- 주석이 안 되는 단점은 이 문서와 `common.json` 옆의 `common.schema.json`으로 보완
- 이의가 있으면 TOML로 바꿔도 구조는 같음. 결정만 하나로

## 3. 단말 설정 파일 `~/.config/e111/device.json` (단말마다 다른 값만)

```json
{
  "schema": 1,
  "device_id": "ssafy-02",
  "role": "participant",
  "lang": "ko",
  "updated_at": "2026-10-20T14:05:12+09:00",
  "app_version": "0.1.0"
}
```

| 키 | 타입 | 값 | 누가 쓰나 | 언제 |
|---|---|---|---|---|
| `schema` | int | 1 | 인프라 | 형식 바뀔 때만 |
| `device_id` | str | `ssafy-NN` | 인프라(첫 부팅 oneshot) | 굽거나 복제한 직후 한 번. **화면에서 안 바꿈** |
| `role` | str | `moderator` / `participant` | 백엔드 | 설정 화면 "입장" |
| `lang` | str | `ko` / `en` (목록은 common) | 백엔드 | 설정 화면 "입장" |
| `updated_at` | str | ISO 8601 +09:00 | 백엔드 | 저장할 때 (로그용, 시계 신뢰 안 함) |
| `app_version` | str | 백엔드 버전 | 백엔드 | 저장할 때 |

**규칙 (SRS §6.1)**
1. 단말마다 다른 값은 이 파일에만. 코드·공통 설정에 `device_id` 하드코딩 금지
2. 백엔드는 sudo 없이 읽고 씀. 경로는 `$XDG_CONFIG_HOME/e111/device.json`(없으면 `~/.config/e111/`). systemd 유닛에서는 `%h/.config/e111/`. 사용자 이름 하드코딩 금지
3. **원자적 쓰기**: 같은 디렉터리에 `device.json.tmp` → `fsync` → `os.replace()`
4. 파일이 깨졌거나 `schema`가 다르면 백엔드는 종료하지 않고 **"설정 오류" 상태**로 설정 화면을 띄움 (재시작 반복 방지). 파일이 없는 것은 설정 오류가 아님(§6). ⚠️ 지금 종료하지 않는 것은 `--name` 을 준 회차뿐이다 — 깨진 파일은 `device_id` 도 버려져 유닛은 시작에서 끝난다. `device_id`만 있고 `role`·`lang`이 없으면 = 첫 부팅, 설정 화면
5. 화면 앱은 이 파일을 직접 읽고 쓰지 않음 (IF-W05, 백엔드 경유)
6. 퍼미션 0600, 디렉터리 0700

## 4. 공통 설정 `/etc/e111/common.json` (전 단말 동일, 읽기 전용)

```json
{
  "schema": 1,
  "languages": ["ko", "en"],
  "network": {
    "ssid": "E111",
    "band": "bg",
    "channel": 6,
    "gateway": "10.42.0.1",
    "prefix": 24
  },
  "mqtt": { "host": "10.42.0.1", "port": 1883, "keepalive_s": 7 },
  "link": { "rssi_warn_dbm": -70, "lost_after_s": 10,
            "will_delay_s": 5, "session_expiry_s": 60, "reconnect_min_s": 1, "reconnect_max_s": 8 },
  "gpio": { "button": 17, "led_r": 22, "led_g": 27, "led_b": 23 },
  "led": { "idle": "off", "requested": "yellow_blink", "speaking": "green" },
  "audio": { "input_card": "", "output_card": "", "capture_gain_db": 0, "volume_pct": 70 },
  "queue": { "max_items": 3 },
  "paths": { "glossary": "/etc/e111/glossary.json", "blacklist": "/etc/e111/blacklist.json" },
  "backend": { "port": 8000, "healthz": "/healthz" },
  "test": { "loopback": false }
}
```

- 값은 **전부 잠정** ⚠️. 핀 번호·LED 색·RSSI·큐 한도는 담당자(이정범·김상해·권준선)가 채움. 인프라는 `network`·`mqtt`·`paths`·`backend.port`만 책임
- 브로커 주소와 끊김 값은 백엔드가 읽음 (`backend/control/settings.py`, S15P31E111-139). 읽는 키: `mqtt.host`·`port`·`keepalive_s`, `link.will_delay_s`·`session_expiry_s`·`reconnect_min_s`·`reconnect_max_s`
  - 우선순위: 명령 인자(`--host`·`--port`) > 이 파일 > 코드 기본값(위 예시와 같은 값). 경로는 `--common`으로 바꿈
  - 파일이 없으면 기본값으로 돔(노트북). 깨졌으면(JSON 오류, 객체 아님, `schema`가 1이 아님) 경고 한 줄 남기고 파일을 통째로 무시
  - 값이 틀린 키는 그 키만 기본값을 쓰고 키마다 경고 한 줄 남김. 나머지 키는 파일 값을 씀. `mqtt`·`link`·`backend`가 객체가 아니면 그 묶음만 기본값
  - `keepalive_s` 7 · `will_delay_s` 5 는 -100 실측값(T-NET-03, D-17): 멈춤은 10.7~16.7초 뒤 끊김, 강제 종료는 5.1~6.0초 뒤 offline. `keepalive_s`는 브로커 `max_keepalive 10` 이하여야 함
  - `session_expiry_s`는 `will_delay_s` 이상이어야 Will Delay가 의미 있음. `reconnect_*`는 재접속 간격(1초부터 두 배씩, F-12-R9)
  - `link.rssi_warn_dbm`·`lost_after_s`는 아직 안 읽음
- 비밀번호는 여기 없음. `/etc/e111/secrets.env`:
  ```
  E111_WIFI_PSK=<이미지 만들 때 손으로>
  ```
  무선망 프로필 생성 스크립트(`infra/scripts/wifi_profiles.sh`, S15P31E111-62)만 root로 읽음. 백엔드는 안 읽음. 값은 NM 프로필 파일(`e111-ap`·`e111-sta`, 0600 root)에도 들어간다. STA가 사람 없이 자동으로 붙으려면 NM이 값을 가져야 하기 때문이다. 양식은 `infra/scripts/secrets.env.example`
- `network.*`는 무선망 스크립트가 읽음. 값이 없으면 기본값으로 채우지 않고 멈춤. `channel`은 비DFS만 받음(2.4GHz 1~13, 5GHz 36~48·149~161, F-14-R11). STA 프로필은 `ssid`만 쓰고 대역·채널을 잠그지 않음
- 같은 파일을 백엔드·역할 적용 유닛·무선망 스크립트가 읽음 (§6.1 #7). 셸에서 읽을 땐 `jq -r .mqtt.host /etc/e111/common.json`

## 5. 첫 부팅 oneshot (D-77, WP-115에서 구현)

```
/boot/firmware/e111-device-id   ← PC에서 카드 구운 직후 "ssafy-02" 한 줄
e111-firstboot.service (oneshot, Before=NetworkManager.service)
  1. 파일 있으면 hostnamectl set-hostname, /etc/hosts 갱신
  2. 사용자 홈 ~/.config/e111/device.json 에 device_id 기록 (role·lang 없음 = 첫 부팅)
  3. machine-id 비어 있으면 systemd가 자동 생성, SSH 호스트 키 재생성
  4. 파일을 /boot/firmware/e111-device-id.done 으로 이름 바꿈 (멱등)
```

## 6. 백엔드에 넘기는 요약 (이정범)
- 읽기: `json.load`, 경로 `Path(os.environ.get("XDG_CONFIG_HOME", Path.home()/".config"))/"e111"/"device.json"`
- 쓰기: 임시 파일 → `fsync` → `os.replace`. `role`·`lang`·`updated_at`·`app_version`만 바꿈. `device_id`·`schema`는 보존
- 오류: 깨짐/schema≠1/값이 틀림 → `config_error` (상태 LED 빨강 점등). **없음은 오류가 아니다** — 첫 부팅이 늘 만들고(§5), 노트북에서는 보통 상태다. 깨진 파일은 `device_id` 도 버려져 `--name` 없이 띄운 유닛은 시작에서 끝난다
- 공통: `/etc/e111/common.json` 읽기 전용. 없으면 코드 기본값으로 돔(노트북. S15P31E111-139, §4)

## 7. 남은 것
- [ ] 이정범 확인: JSON OK? 키 이름 OK?
- [x] 김상해: `mqtt.keepalive_s`와 `link.*` 끊김 값 (S15P31E111-139). `link.rssi_warn_dbm`·`lost_after_s`는 RSSI 거리 실측 뒤
- [ ] 10/23 팀 확인 후 SRS §6.1에 옮기고 "확정"으로
