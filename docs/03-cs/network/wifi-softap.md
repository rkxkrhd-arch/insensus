# Wi-Fi SoftAP on Raspberry Pi 5 — 802.11 기초부터 범위 이탈 경고까지

> 작성일: 2026-10-12 · 대상 트랙: 네트워크·프로토콜
> 1차 출처
> - Raspberry Pi 5 제품 페이지: https://www.raspberrypi.com/products/raspberry-pi-5/
> - Raspberry Pi Bookworm 발표: https://www.raspberrypi.com/news/bookworm-the-new-version-of-raspberry-pi-os/
> - Raspberry Pi 공식 튜토리얼(hotspot): https://www.raspberrypi.com/tutorials/host-a-hotel-wifi-hotspot/
> - NetworkManager nmcli 설정 레퍼런스: https://networkmanager.dev/docs/api/latest/nm-settings-nmcli.html
> - raspberrypi/linux 이슈 #3010 (AP 클라이언트 수): https://github.com/raspberrypi/linux/issues/3010
> - RFC 9119 Multicast Considerations over IEEE 802 Wireless Media: https://www.rfc-editor.org/rfc/rfc9119.html
> - RFC 2131 DHCP: https://www.rfc-editor.org/rfc/rfc2131.html , RFC 6762 mDNS: https://www.rfc-editor.org/rfc/rfc6762.html

---

## 1. 802.11 최소 개념

### 1.1 AP vs STA
- **AP(Access Point)**: 비콘을 내보내며 BSS(Basic Service Set)를 만드는 쪽. 모든 STA 간 통신은 **AP를 경유**한다(STA→AP→STA). 즉 참가자 A→참가자 B 패킷도 무선 구간을 두 번 탄다.
- **STA(Station)**: AP에 연결(associate)하는 클라이언트.
- **SoftAP**: 전용 AP 장비가 아닌 일반 기기(여기선 Pi)가 소프트웨어로 AP 역할을 하는 것.
- 우리 구조: 사회자 Pi = AP + DHCP 서버 + MQTT 브로커. MQTT는 "참가자→브로커(=AP 자신)" 이므로 STA 간 무선 2-hop이 생기지 않는다는 장점이 있다.

### 1.2 채널과 대역
| 대역 | 채널 | 특징 |
|---|---|---|
| 2.4 GHz | 한국 1–13, 20 MHz 폭 기준 비중첩 1/6/11 | 벽 투과·도달거리 유리, 블루투스·전자레인지·주변 AP로 혼잡 |
| 5 GHz | 36–48(UNII-1), 149–161/165 등. 52–144는 DFS | 채널 많고 덜 혼잡, 도달거리 짧음. **DFS 채널은 SoftAP에서 레이더 감지 의무 때문에 보통 쓰지 않음** |

- Pi 5 무선 스펙: **"Dual-band 802.11ac Wi-Fi"**, Bluetooth 5.0/BLE (제품 페이지). 칩은 Infineon(Cypress, 구 Broadcom) **CYW43455**, 1×1 단일 스트림, 최대 80 MHz 폭 (https://wifidiving.substack.com/p/raspberry-pi-5-in-built-wifi — 2차 출처, 패킷 캡처 기반 분석).
- **WLAN country(규제 도메인)를 반드시 KR로 설정**해야 한다. 설정하지 않으면 Raspberry Pi OS에서 Wi-Fi가 rfkill로 막혀 있거나 채널 사용이 제한된다 (`raspi-config` → Localisation → WLAN Country).
- 우리 트래픽은 텍스트 수백 바이트 수준이라 **대역폭이 아니라 연결 안정성·간섭**이 관건이다. 시연장에 AP가 많으면 5 GHz(비-DFS)가, 벽/거리 여유가 필요하면 2.4 GHz가 유리 → 현장 측정으로 결정.

### 1.3 비콘과 연결 과정
```
 AP ──Beacon(SSID, 채널, 보안, 기본 ~100 TU 주기)──▶ (주변 모두)        1 TU = 1024 µs
 STA ──Probe Request──▶ AP        (능동 스캔, 선택)
 STA ◀─Probe Response── AP
 STA ──Authentication(Open System)──▶ AP   ※ WPA2 비밀번호 검증은 여기가 아님
 STA ◀─Authentication── AP
 STA ──Association Request──▶ AP
 STA ◀─Association Response (AID 할당)── AP
 STA ◀═ EAPOL 4-way handshake (WPA2-PSK 키 유도) ═▶ AP   ← 비밀번호 틀리면 여기서 실패
 STA ──DHCP DISCOVER (broadcast)──▶ …  (아래 §4)
```
- **DTIM**: 몇 번째 비콘마다 버퍼링된 브로드캐스트/멀티캐스트를 내보낼지. 절전 STA는 DTIM 비콘에 맞춰 깨어난다.

### 1.4 RSSI
- 수신 신호 세기, 보통 **dBm**(음수, 0에 가까울수록 강함). -50 dBm은 아주 좋음, -70 dBm대는 보통, -80 dBm 이하는 불안정해지기 시작한다는 것이 업계 경험칙(벤더 가이드 수준, 표준 규정 아님).
- 같은 거리에서도 몸의 방향, 손으로 기기 잡는 위치, 사람 밀집으로 **±5–10 dB 흔들림이 흔하다** → 단일 샘플로 판단하면 경고가 깜빡인다(§7 히스테리시스).
- `nmcli`의 SIGNAL은 0–100 **퍼센트**(NetworkManager 내부 환산값)이고, `iw`의 `signal`은 **dBm**이다. 혼동 주의.

### 1.5 Wi-Fi에서 브로드캐스트/멀티캐스트가 약한 이유 (RFC 9119)
- **ACK·재전송 없음** (§3.1.1): 5% 이상 손실도 드물지 않다.
- **가장 느린 기본 속도(basic rate)로 전송** (§3.1.2): 유니캐스트보다 수백~천 배 느릴 수 있고 airtime을 잡아먹음 (§3.1.3).
- **절전 STA가 있으면 DTIM까지 버퍼링** (§4.3, §3.1.4) → 지연.
- 완화책: 멀티캐스트→유니캐스트 변환 (§4.6).

> **우리 프로젝트에서는?** "UDP 브로드캐스트로 모두에게 뿌리면 간단하지 않나?"라는 질문에 대한 근거가 이것이다. **TCP 유니캐스트 위의 MQTT**는 브로커가 구독자마다 개별 전송하므로 802.11 ACK·재전송을 모두 누린다(참가자 10명이면 10번 전송하지만 텍스트라 무시 가능). mDNS(멀티캐스트)는 이 약점을 그대로 가지므로 핵심 경로에 두지 않는 것이 좋다(§5).

---

## 2. Pi 5 내장 Wi-Fi(CYW43455)로 AP를 할 때의 한계

### 2.1 최대 클라이언트 수 — **공식 수치 없음**
- Raspberry Pi 공식 문서에서 AP 모드 최대 STA 수를 명시한 자료는 찾지 못했다. ❓ 확인불가 (공식)
- raspberrypi/linux 이슈 #3010 "Number of wireless clients in AP mode is very limited" (https://github.com/raspberrypi/linux/issues/3010) 에서 확인되는 내용:
  - Raspberry Pi 엔지니어(pelwell, 2019-11-14): 43438과 43455 칩은 모바일/핸드헬드용으로 설계되었고 펌웨어와 공유하는 작은 RAM이 자원을 제한한다는 취지로 설명하며 **"19 and 14 sounds pretty good"** 이라고 언급 (문맥상 43438→19, 43455→14로 읽히나 명시적 매핑은 아님).
  - 같은 이슈에서 **"minimal" 펌웨어(`cyfmac43455-sdio-minimal.bin`)가 "up to 19 clients"를 지원**한다는 인용이 있음 (2022-01).
  - 30대 목표에 대해 pelwell(2022-01-14): **"not achievable on what is essentially a 10 year old mobile phone class WLAN chip."**
  - 사용자 보고: Pi 4에서 5대, 7대, "때때로 10대 미만"에서 문제를 겪은 사례. Pi 3B+에서 ~20대에서 멈춤 등. (저전압 등 다른 요인도 언급됨)
  - Pi 5는 Pi 4와 **같은 무선 칩·같은 펌웨어**, 단 더 빠른 SDIO 인터페이스(주로 처리량 개선)라는 메인테이너 언급.
- Infineon 커뮤니티에는 CYW43455 SoftAP가 펌웨어 빌드에 따라 8 또는 16에서 제한되었다는 사용자 글도 있으나 Pi 펌웨어와 동일 빌드인지 불명 ❓.

**결론**: 요구사항 "참가자 최대 ~10대 + 사회자 자신"은 **이론적으로 가능 범위 안이지만 여유가 크지 않고, 공식 보증이 없다.** → 1주차에 **실기 10대 동시 접속 + MQTT 트래픽 30분 유지 테스트**를 반드시 한다. 실패 시 대안: minimal 펌웨어 시도, 5 GHz/2.4 GHz 전환, USB Wi-Fi 동글(스펙상 "추가 무선 없음" 제약과 충돌하므로 멘토 확인 필요).

### 2.2 기타 제약
- **동시 AP+STA**: 칩은 동일 채널 AP+STA 동시 동작을 지원한다는 Infineon 답변이 있으나, 사회자 Pi를 외부 Wi-Fi에 붙인 상태로 AP를 운용하면 채널이 외부 AP에 묶이고 불안정 사례가 보고됨(#3010의 CM4 사례: STA 연결 중 AP에 1대만 접속). → **오프라인 운용이므로 사회자 Pi는 AP 전용**으로.
- **WPA3**: Pi 4/5 내장 Broadcom Wi-Fi는 지원 암호 제약으로 WPA3 AP가 어렵다는 포럼 보고 (https://forums.raspberrypi.com/viewtopic.php?t=364824) → WPA2-PSK 사용 가정.
- **PMF 문제**: 일부 모델에서 NM hotspot의 PMF로 인증 타임아웃이 발생해 `wifi-sec.pmf disable`로 회피한 사례가 Adafruit 가이드에 있다(Pi 3B 사례, Pi 5 해당 여부 ❓).

---

## 3. 구성 방법: hostapd+dnsmasq vs NetworkManager hotspot

### 3.1 Bookworm 기본은 NetworkManager — 확인됨
- Raspberry Pi 공식 Bookworm 발표: NetworkManager가 **"now the default network controller for Bookworm, replacing the previous system, dhcpcd"** (https://www.raspberrypi.com/news/bookworm-the-new-version-of-raspberry-pi-os/).
- 업그레이드 설치는 자동 전환되지 않음(raspi-config에서 선택) — 포럼 공지. **새로 이미지를 굽는다면 NM이 기본.**
- 이후 Raspberry Pi OS에서 Netplan이 설정의 "source of truth"가 되고 NM이 렌더러로 동작한다는 포럼 언급이 있음 ❓ (공식 원문 미확인, 사용 중인 이미지에서 `/etc/netplan/` 존재 여부 확인).

### 3.2 비교

| 항목 | hostapd + dnsmasq (스펙 원안) | NetworkManager hotspot (멘토 허용 대안) |
|---|---|---|
| AP 데몬 | hostapd | NM이 **wpa_supplicant의 AP 모드**를 사용 (NM 구현 동작; 공식 문서 문구 ❓) |
| DHCP/DNS | 별도 dnsmasq 서비스 설정 | `ipv4.method shared` 시 NM이 DHCP 서버+DNS forwarder 기동 (dnsmasq 사용, `dnsmasq-base` 필요) |
| IP | 직접 지정(예 192.168.4.1/24) | 기본 **10.42.x.1/24**, 변경 가능 (`ipv4.addresses`) |
| 리스 시간 | dnsmasq 설정 | 기본 3600s (`ipv4.shared-dhcp-lease-time`) |
| 세밀한 제어 | `max_num_sta`, `ap_max_inactivity`, `beacon_int`, `dtim_period`, `ap_isolate` 등 풍부 | 제한적 (band, channel, ap-isolation, 보안 정도) |
| Bookworm과 충돌 | NM이 wlan0를 관리하면 충돌 → `nmcli dev set wlan0 managed no` 등 필요 | 없음, 공식 튜토리얼 방식 |
| 설정 난이도 | 파일 3–4개 + systemd 순서 | 명령 1–2줄 |
| 발표 시 설명력 | AP/DHCP 개념을 각각 보여 주기 좋음 | "OS 표준 도구 사용" 논리 |

hostapd 참고 수치: `ap_max_inactivity` 기본 **300초** — STA로부터 이 시간 동안 프레임이 없으면 null-data 프레임으로 확인 후 응답 없으면 disassociate (hostapd 패치 메일링 https://lists.infradead.org/pipermail/hostap/2011-September/023995.html, hostapd 소스 `sta_info.h` 주석). 즉 **Wi-Fi 연결 목록은 이탈 감지 지표로 너무 느리다.** (공식 hostapd.conf 원문은 작성 시 접근 차단으로 직접 확인 못함 ❓)

### 3.3 NM hotspot 최소 명령 (공식 튜토리얼 기반)
```bash
# 공식 튜토리얼 형태
sudo nmcli device wifi hotspot ssid <SSID> password <PASSWORD> ifname wlan0
nmcli connection                       # 생성된 연결 UUID/이름 확인
sudo nmcli connection modify <UUID> connection.autoconnect yes connection.autoconnect-priority 100
```
더 세밀하게 (nmcli 설정 레퍼런스의 속성 사용 — 값은 예시):
```bash
sudo nmcli connection add type wifi ifname wlan0 con-name orca-ap autoconnect yes ssid ORCA-ROOM \
  802-11-wireless.mode ap 802-11-wireless.band bg 802-11-wireless.channel 6 \
  ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'change-me-please'
sudo nmcli connection up orca-ap
```

> **우리 프로젝트에서는?** 6주 일정에서 **NM hotspot이 위험이 낮다**(Bookworm 기본, 공식 튜토리얼, 충돌 없음). 단 `max_num_sta` 같은 제어가 필요하거나 NM 방식에서 클라이언트 수 문제가 생기면 hostapd로 전환할 수 있게 두 방법 모두 1회는 띄워 볼 것. 어느 쪽이든 결국 "칩 펌웨어 한계"는 같다.

---

## 4. DHCP — DORA (RFC 2131 §3.1)

```
 Client(0.0.0.0)                        Server(10.42.0.1)
   │── DHCPDISCOVER  (src 0.0.0.0 → dst 255.255.255.255, broadcast) ──▶│
   │◀── DHCPOFFER    (yiaddr=10.42.0.23 제안, lease time 등) ───────────│
   │── DHCPREQUEST   (broadcast, "그 서버의 그 주소 받을게") ──────────▶│
   │◀── DHCPACK      (확정, lease 시작) ─────────────────────────────────│
   … T1(기본 lease×0.5)에 서버에 유니캐스트로 갱신 시도, T2(×0.875)에 브로드캐스트 재바인딩 (RFC 2131 §4.4.5)
```
- 주소가 없는 클라이언트는 출발지 0.0.0.0, 목적지 255.255.255.255 브로드캐스트를 쓴다 (§4.1, §4.4.1).
- **참가자에게 중요한 주소는 사실상 하나: 브로커 주소 = AP 게이트웨이 주소(예 10.42.0.1).** DHCP가 주는 default gateway가 곧 브로커이므로, 참가자 앱은 "게이트웨이 IP로 접속" 하거나 상수로 고정하면 된다.

### 4.1 Static lease가 필요한가?
- 참가자 IP를 고정하면 로그·디버깅이 편해지지만, **MQTT에서 신원은 IP가 아니라 client_id**이므로 필수는 아니다.
- NM shared 모드에서 추가 dnsmasq 옵션은 `/etc/NetworkManager/dnsmasq-shared.d/*.conf` 에 둘 수 있다(NM 동작; 사용 버전에서 확인 권장 ❓). 예: `dhcp-host=<MAC>,10.42.0.11`.
- hostapd+dnsmasq 방식은 `/etc/dnsmasq.conf`에 `dhcp-host=` 로 직접.

## 5. mDNS (avahi) — `moderator.local`
- RFC 6762: `.local` 도메인을 링크-로컬 멀티캐스트(224.0.0.251:5353)로 해석. Raspberry Pi OS는 avahi-daemon이 기본 탑재되어 `<hostname>.local`로 접근 가능.
- 장점: IP가 바뀌어도 이름으로 접근. 단점: **Wi-Fi 멀티캐스트 신뢰성 문제(§1.5)**, 해석 지연.
- 우리 구조에서는 브로커 IP가 AP 설정으로 고정되므로 **mDNS는 개발 편의(ssh `pi-moderator.local`) 용도로만** 쓰고 앱 핵심 경로는 고정 IP를 권장.

## 6. 인터넷 없는 AP — "captive/no-internet" 동작
- 휴대폰·노트북 OS는 연결 후 특정 URL로 인터넷 연결성을 검사한다. 실패하면 "인터넷 없음" 표시, **다른 알려진 Wi-Fi나 모바일 데이터로 자동 전환**하거나 확인을 묻는 경우가 있다(OS별 상이).
- NetworkManager도 connectivity check 기능이 있으나 `NetworkManager.conf`의 `[connectivity]` 설정이 있을 때만 동작한다. Raspberry Pi OS 기본값에서 활성 여부 ❓ → `nmcli networking connectivity` 로 확인.
- **실전 위험**: 참가자 Pi에 SSAFY 교육장 Wi-Fi 등 다른 SSID가 저장되어 있으면 범위 이탈·재연결 시 그쪽으로 붙을 수 있다. → 참가자 Pi는 **우리 SSID만 저장**하거나 `autoconnect-priority`를 최상위로.
- 디버깅용 폰을 붙일 때 브라우저가 captive portal 탐지 화면을 띄울 수 있다. 필요하면 dnsmasq `address=/#/10.42.0.1` 로 모든 DNS를 사회자 Pi로 돌려 로컬 UI를 띄우는 기법이 있으나 우리 범위 밖.

---

## 7. 범위 이탈 경고를 위한 RSSI 읽기

### 7.1 참가자(STA) 쪽 — "내가 AP에서 멀어지는 중"
```bash
iw dev wlan0 link
#  Connected to aa:bb:cc:dd:ee:ff (on wlan0)
#      SSID: ORCA-ROOM
#      freq: 2437
#      signal: -61 dBm          ← 이 값
#      tx bitrate: 72.2 MBit/s ...

nmcli -t -f IN-USE,SSID,SIGNAL device wifi       # SIGNAL은 0~100 퍼센트, 스캔 캐시 기반이라 갱신이 느릴 수 있음
cat /proc/net/wireless                            # level 열 (dBm), 폴링하기 쉬움
```
- 1초 주기 폴링 + 이동평균(예: 최근 5개) + **히스테리시스**(예: 진입 경고 -75 dBm, 해제 -70 dBm, N초 지속 시에만 전이) 구조가 일반적. 임계값은 10 m 실측으로 정한다.
- **tx bitrate 하락, 재전송 증가**(`iw dev wlan0 station dump`의 `tx retries`, `tx failed`)도 보조 지표가 될 수 있다.
- 연결이 완전히 끊기면 RSSI도 못 읽는다 → 이 경우는 MQTT 끊김 이벤트(on_disconnect)로 "연결 끊김" 표시.

### 7.2 사회자(AP) 쪽 — "누가 멀어지는 중"
```bash
iw dev wlan0 station dump
# Station 11:22:33:44:55:66 (on wlan0)
#     inactive time:  320 ms
#     signal:         -72 [-72] dBm
#     signal avg:     -70 dBm
#     tx retries / tx failed ...
```
- MAC ↔ client_id 매핑이 필요하다(참가자가 MAC을 presence 메시지에 포함하거나, DHCP 리스 + IP로 연결).
- `inactive time`은 Wi-Fi 계층 무수신 시간이라 보조 이탈 지표로 쓸 수 있음.

```mermaid
stateDiagram-v2
    [*] --> OK
    OK --> WEAK: RSSI 평균 < -75dBm 3s 지속
    WEAK --> OK: RSSI 평균 > -70dBm 3s 지속
    WEAK --> LOST: MQTT 끊김 / 연결 해제
    OK --> LOST: MQTT 끊김
    LOST --> OK: 재연결 + RSSI 정상
```
(임계값은 예시. 실측 후 결정)

> **우리 프로젝트에서는?** 경고는 **참가자 기기 자체 판단(RSSI)** 을 1차로 하는 게 가장 빠르고 네트워크에 의존하지 않는다. 사회자 화면에 "p03 신호 약함"을 띄우려면 참가자가 RSSI를 주기적으로 publish하거나, 사회자가 `station dump`를 직접 읽는 두 가지 방법이 있다. 후자는 Wi-Fi 전용이므로 LoRa 이식성을 고려하면 전자가 일관적이다(LoRa도 RSSI/SNR을 제공).

---

## 8. 부팅 순서 (systemd 관점 메모)
```
NetworkManager(AP up, 10.42.0.1 할당) → mosquitto(리스너 바인딩) → 사회자 앱(MQTT 연결) → 백엔드/키오스크
```
- mosquitto를 특정 IP에 바인딩하면 AP IP가 생기기 전에 시작될 경우 실패한다 → `0.0.0.0` 바인딩 + 방화벽, 또는 `After=NetworkManager-wait-online.service` 등 의존성 지정.
- 참가자: AP가 아직 안 떴으면 paho 첫 연결 실패 → 재시도 루프 필요 (`mqtt-deep-dive.md` §11).

---

## 설계 시 결정해야 할 질문
1. NM hotspot vs hostapd+dnsmasq — 최종 선택과 그 근거(멘토 허용 범위 내)는?
2. 2.4 GHz vs 5 GHz, 채널 번호는 고정할 것인가, 현장에서 바꿀 수 있게 할 것인가?
3. 실측 결과 10대 동시 접속이 불안정하면 대안은? (minimal 펌웨어, 참가자 수 축소, 동글 — 동글은 스펙 위반 여부 확인)
4. 참가자는 브로커 주소를 어떻게 아는가? (게이트웨이 IP 상수 / DHCP 게이트웨이 자동 / mDNS)
5. SSID·비밀번호 운영 방식: 고정? 회의마다 변경? 다수 회의실이 동시에 운용되는 시나리오가 있는가(SSID 충돌·채널 간섭)?
6. RSSI 경고 임계값·평균 창·히스테리시스 값 (10 m 실측 후)?
7. RSSI 정보를 사회자에게 보고할 것인가? 보고 주기는?
8. 참가자 Pi에 다른 Wi-Fi 프로파일을 남겨 둘 것인가 (개발 편의 vs 운용 안정성)?
