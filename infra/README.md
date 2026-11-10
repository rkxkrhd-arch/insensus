# infra — 단말 OS·배포·하드웨어

담당: 인프라 트랙(손정민). 컨벤션상 `infra` 라벨 작업은 이 폴더에 둔다.

| 문서 | 내용 | 상태 |
|---|---|---|
| [os-install.md](os-install.md) | Raspberry Pi 5에 OS를 굽고, SSH로 접속하고, 업데이트·기본 설정·MAC 등록·화면 터치까지 하는 절차와 겪은 문제 | v1 (10/15, 1호기 설치 + 2호기 터치) |
| [version-pin.md](version-pin.md) | 버전 고정표: 이미지, OS, 커널, 부트로더, Python, 주요 패키지, 설정, 결정 필요 | v1 (10/15, 1호기) |
| [remote-access.md](remote-access.md) | 팀원용 원격 접속(SSH) 안내: 주소, 비밀번호·키 접속, 짧은 이름, 공용 단말 규칙, 안 될 때 | v1 (10/19) |
| [devices.md](devices.md) | 단말 대장: 보드 일련번호, MAC 주소, SSAFY Wi-Fi 등록 상태 | 3대 기록 (10/15) |
| [gemma-translator-pi.md](gemma-translator-pi.md) | 번역 실행 환경(gemma-translator, LiteRT-LM, Gemma 4 E2B) 설치 절차, 번역 확인, 첫 토큰·속도 측정, 오프라인 확인. 스크립트와 해시 고정 파일은 [gemma-translator/](gemma-translator/) | v1 (10/19, 1·2호기) |

| [systemd/README.md](systemd/README.md) | systemd 사용자 유닛(백엔드·키오스크)과 부팅 순서, 설치·검증 절차 | v1 (10/30, -64) |
| [offline-lockdown.md](offline-lockdown.md) | 외부 접속 차단: 끄는 항목·되돌리기·개발망 프로필 방침·외부 접속 0건 측정(T-OPS-02)·시계 영향 | v1 (11/06, -65). Pi 측정 전 |
| [portability.md](portability.md) | 타 OS 이식성 표: OS 별 됨/안 됨/미확인, 차이점, 되돌리기, Pi 에서 확인할 명령 | v1 (11/06, -67, 컨테이너 실측) |

앞으로 이 폴더에 더할 것: 무선망(핫스팟) 프로필 스크립트, 골든 이미지 절차
