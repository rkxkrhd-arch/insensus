# gemma-translator Pi 5 설치·실행 확인

| 항목 | 내용 |
|---|---|
| 작성 | 2026-10-19, 1호기(`ssafy-01`)에 설치하며 기록. 같은 날 2호기(`ssafy-02`)에 §4 절차로 같은 상태를 만들어 확인 |
| 스토리 | S15P31E111-21 `[ai] gemma-translator Pi 5 설치·실행 확인` |
| 결과 버전 | [version-pin.md](version-pin.md) §8 |
| 쓴 파일 | [gemma-translator/](gemma-translator/): 해시 고정 `requirements.lock.txt`, 번역 시험 `mt_smoke.py`, 벤치마크 `bench_cool.sh` |
| 이어받는 사람 | ② MT 트랙. 이 문서와 위 폴더만 보고 같은 상태를 만들 수 있게 쓴다 |

> 이번 범위는 **번역(MT)만**이다. 음성 인식·합성(moonshine), 화면 앱(Node), systemd 등록은 하지 않았다(§9).
> 인터넷은 설치할 때 한 번만 쓰고, 번역 실행은 오프라인으로 된다(§7). sudo는 쓰지 않았다.

## 0. 결과 요약

| 항목 | 결과 |
|---|---|
| 설치 | 업스트림 `47f9b3b` + 파이썬 패키지 41개(해시 고정) + Gemma 4 E2B `.litertlm`. 1호기 약 10분(모델 다운로드 7분 포함), 2호기 약 9분(1호기에서 복사, 모델 7분) |
| 같은 버전 | 2호기의 wheel·모델 SHA256, `pip freeze`, 설치된 패키지 파일 해시가 1호기와 모두 같다(§4) |
| 번역 | 1·2호기 모두 한→영, 영→한 1문장씩 성공. 출력도 두 대가 글자까지 같다(§5) |
| 첫 토큰까지 | **입력이 128토큰 이하면 약 1.3초, 넘으면 약 10.5초**(§6) |
| 생성 속도(decode) | 약 5.9 tok/s |
| 메모리 | 최대 RSS 1693MB |
| 오프라인 | 네트워크를 막은 상태에서도 같은 번역이 나옴(§7) |
| 발열 | 쿨러 없이 약 1분 연속 계산하면 80°C에 닿는다(§6.3) |

## 1. 전제

| 조건 | 확인 |
|---|---|
| [os-install.md](os-install.md)를 마친 단말(Trixie, Python 3.13.5) | `python3 -V` |
| 디스크 여유 7GB 이상 | 모델 원본 2.5G, import 사본 2.5G, XNNPACK 캐시 0.8G, venv 0.4G, wheel 0.1G를 쓴다 |
| SSH가 중간에 끊기지 않을 것 | Wi-Fi가 AP에서 떨어지는 문제가 있다(§8). 접속은 `ssh -o ServerAliveInterval=15 ...`로 한다 |
| 쿨러 | 10/19에는 없었다. 측정할 때 온도와 `vcgencmd get_throttled`를 같이 적는다 |

## 2. 설치한 것

| 구성 | 값 | 위치 |
|---|---|---|
| 업스트림 | `google-gemma/gemma-translator` `47f9b3ba40ca3650fb80ee42264a76d6a2b5f8ba`(2026-08-14). 로컬 브랜치 `e111-pi`, 태그 `upstream-base` | `~/e111/gemma-translator` |
| venv | Python 3.13.5, pip 25.1.1(시스템 `ensurepip` 판). 시스템 파이썬은 건드리지 않는다 | `~/e111/gemma-translator/venv`(업스트림 `start.sh`가 쓰는 경로와 같게) |
| 파이썬 패키지 | `backend/requirements.txt` 41개. 해시를 넣은 판은 [requirements.lock.txt](gemma-translator/requirements.lock.txt) | venv |
| 모델 | `litert-community/gemma-4-E2B-it-litert-lm`의 `gemma-4-E2B-it.litertlm`, 리비전 `b3ca0d2f…`, SHA256 `181938…a63c` | `~/.litert-lm/models/gemma4-e2b/model.litertlm` |
| 오프라인 사본 | wheel 41개, 모델 원본. 2·3호기에 복사하는 원본이다 | `~/e111/offline/wheels`, `~/e111/offline/models` |
| 기록 | pip 보고서(`pip-report.json`), `pip-freeze.txt`, 해시, 측정 로그 | `~/e111/logs` |
| 시험 스크립트 | 이 저장소의 `gemma-translator/` 두 파일과 같다 | `~/e111/bench` |

업스트림 `setup.sh`와 `download_model.sh`는 쓰지 않았다. 이유는 §8에 있다.

## 3. 1호기 설치 (인터넷 필요, sudo 없음)

Pi에 SSH로 접속해 차례로 친다. 새로 접속할 때마다 ②의 `cd`와 `export`를 다시 한다.

```bash
# ① 업스트림 받기 (약 3MB)
mkdir -p ~/e111/{logs,offline/wheels,offline/models,bench} && cd ~/e111
git clone https://github.com/google-gemma/gemma-translator.git && cd gemma-translator
git checkout -b e111-pi 47f9b3b && git tag upstream-base 47f9b3b
python3 -m venv venv

# ② 환경 (접속할 때마다)
cd ~/e111/gemma-translator
export PIP_CONFIG_FILE=/dev/null PIP_DISABLE_PIP_VERSION_CHECK=1 HF_HUB_DISABLE_TELEMETRY=1

# ③ wheel 받기: PyPI에서만, 바이너리만 (약 127MB, 30초)
venv/bin/pip download --only-binary=:all: --index-url https://pypi.org/simple \
  -r backend/requirements.txt -d ~/e111/offline/wheels 2>&1 | tee ~/e111/logs/pip-download.log | tail -3
ls ~/e111/offline/wheels | wc -l                     # 41
(cd ~/e111/offline/wheels && sha256sum *.whl) > ~/e111/logs/wheels.sha256

# ④ 받은 폴더에서만 설치 (10초)
venv/bin/pip install --no-index --find-links ~/e111/offline/wheels \
  -r backend/requirements.txt --report ~/e111/logs/pip-report.json 2>&1 | tail -2
venv/bin/pip check                                   # No broken requirements found.
venv/bin/pip freeze > ~/e111/logs/pip-freeze.txt

# ⑤ 실행 확인 (Illegal instruction이 나오면 멈춘다)
venv/bin/litert-lm --help | head -5
venv/bin/python -c "import litert_lm, numpy; print('ok', numpy.__version__)"   # ok 2.5.1

# ⑥ 모델: 리비전을 고정해 받고 해시를 확인한 뒤 import (2.59GB, 약 7분)
venv/bin/hf download litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm \
  --revision b3ca0d2f076785a8f4b2219ddbd2bdb99954eae1 --local-dir ~/e111/offline/models
sha256sum ~/e111/offline/models/gemma-4-E2B-it.litertlm | tee ~/e111/logs/model.sha256
#   181938105e0eefd105961417e8da75903eacda102c4fce9ce90f50b97139a63c 가 아니면 멈춘다
venv/bin/litert-lm import ~/e111/offline/models/gemma-4-E2B-it.litertlm gemma4-e2b   # 25초
venv/bin/litert-lm list                              # gemma4-e2b  2.4 GB
```

- `PIP_CONFIG_FILE=/dev/null`은 Pi OS의 `/etc/pip.conf`에 들어 있는 piwheels 추가 저장소를 끈다. 빠뜨리면 PyPI와 다른 wheel이 섞일 수 있다.
- ③에서 받은 wheel 41개의 SHA256은 PyPI가 공개한 값과 모두 같았다(노트북에서 PyPI JSON API로 대조). 그 값을 [requirements.lock.txt](gemma-translator/requirements.lock.txt)에 넣었다.
- `pip-report.json`의 41개 설치 출처는 모두 `file://`(④는 인터넷을 쓰지 않음)이다.

## 4. 2·3호기 설치 (1호기 사본 복사, 인터넷 없이)

1호기의 `~/e111/offline`을 노트북을 거쳐 복사하고, lock 파일의 해시로 확인하며 설치한다. 인터넷에서 다시 받지 않으므로 버전이 어긋날 여지가 없다.

```bash
# 노트북(WSL)에서: 1호기 → 2호기 (scp -3은 노트북을 거쳐 복사한다)
# zsh에서는 "${B}:"처럼 중괄호를 쓴다. $B:e111이라고 쓰면 :e가 zsh 수정자로 읽혀 경로가 깨진다
# 주소는 10/19 값이다. 바뀔 수 있으니 그날 Pi 화면의 hostname -I로 확인한다(remote-access.md)
K=~/.ssh/id_ed25519_e111; A=ssafy-01@192.168.30.58; B=ssafy-02@192.168.30.84
ssh -i $K "$B" 'mkdir -p ~/e111/{logs,offline/wheels,offline/models,bench}'
scp -i $K infra/gemma-translator/{requirements.lock.txt,mt_smoke.py,bench_cool.sh} "${B}:e111/bench/"
scp -3 -i $K "${A}:e111/logs/wheels.sha256" "${B}:e111/logs/wheels-from-ssafy-01.sha256"
scp -3 -r -i $K "${A}:e111/offline/wheels" "${B}:e111/offline/"
scp -3 -i $K "${A}:e111/offline/models/gemma-4-E2B-it.litertlm" "${B}:e111/offline/models/"
```

```bash
# 2호기에서
cd ~/e111 && git clone https://github.com/google-gemma/gemma-translator.git && cd gemma-translator
git checkout -b e111-pi 47f9b3b && git tag upstream-base 47f9b3b && python3 -m venv venv
venv/bin/pip install --require-hashes --no-index --find-links ~/e111/offline/wheels \
  -r ~/e111/bench/requirements.lock.txt --report ~/e111/logs/pip-report.json
venv/bin/pip check && venv/bin/pip freeze > ~/e111/logs/pip-freeze.txt   # 1호기 것과 diff 하면 같아야 한다
sha256sum ~/e111/offline/models/gemma-4-E2B-it.litertlm                 # 181938…a63c
venv/bin/litert-lm import ~/e111/offline/models/gemma-4-E2B-it.litertlm gemma4-e2b
```

그다음 §5, §7을 같은 명령으로 확인한다.

**2호기 결과 (10/19 11:08~11:24)**

| 확인 | 결과 |
|---|---|
| 업스트림·venv | `47f9b3ba…`, Python 3.13.5, pip 25.1.1 |
| 복사 시간 | wheel 28초, 모델 7분 20초(노트북을 거쳐 Wi-Fi를 두 번 타서 초당 약 6MB) |
| wheel | `sha256sum -c`로 41개 모두 1호기 기록과 일치 |
| 설치 | `--require-hashes`로 lock 파일 해시를 강제해 설치 통과, `pip check` 통과, 12초 |
| 1호기와 비교 | `pip freeze` 같음. 설치된 패키지 파일 해시(각 `RECORD`에서 실행 스크립트·`.pyc` 줄을 뺀 것)도 42개(41 + pip) 모두 같음 |
| 모델 | SHA256 `181938…a63c` 일치, import 후 `gemma4-e2b 2.4 GB` |
| 번역·측정 | §5, §6.2 |
| 오프라인 | §7 방법으로 같은 번역(11:23) |

**3호기**는 다른 팀원이 따로 설치하고 있어 이 절차로 맞추지 않았다. 설치가 끝나면 아래 "같은 상태인지 비교하는 법"으로 1호기와 비교한다.

**같은 상태인지 비교하는 법** (2호기에 쓴 방법)

```bash
# 각 Pi에서. 출력을 1호기 것과 diff 한다
cd ~/e111/gemma-translator            # 다른 경로에 설치했으면 그 경로
venv/bin/pip freeze
sha256sum ~/.litert-lm/models/gemma4-e2b/model.litertlm
# 설치된 패키지 파일 해시 (실행 스크립트·.pyc·설치 기록 줄은 경로가 달라 뺀다)
for r in venv/lib/python3.13/site-packages/*.dist-info/RECORD; do
  printf "%s %s\n" "$(grep -v -E '^\.\./|__pycache__|,,$' $r | grep -v -E 'dist-info/(RECORD|INSTALLER|REQUESTED|direct_url.json),' | sort | sha256sum | cut -c1-16)" "$(basename $(dirname $r))"
done
```

`pip freeze`가 같아도 wheel이 다른 곳(piwheels 등)에서 왔으면 마지막 비교에서 다르게 나온다.

## 5. 번역 확인

```bash
cd ~/e111/gemma-translator
venv/bin/python ~/e111/bench/mt_smoke.py 2>&1 | tee ~/e111/logs/mt-smoke.log
```

[mt_smoke.py](gemma-translator/mt_smoke.py)는 LiteRT-LM Python API(`Engine` → `create_conversation` → `send_message_async`)로 두 문장을 번역한다. 같은 입력이면 같은 출력이 나오게 `top_k=1`로 둔다. 시스템 프롬프트는 "Translate Korean to English. Output only the translation."이다(JSON 출력 요구 없음). 첫 토큰 시간, 생성 속도, 최대 메모리를 재고 마지막 줄을 JSON으로 출력한다.

**1호기 결과 (10/19 10:47)**

| 방향 | 입력 | 출력 | 첫 토큰 | 전체 | decode |
|---|---|---|---|---|---|
| 한→영 | 오늘 회의는 세 시에 시작합니다. | Today's meeting starts at three o'clock. | 1410ms | 3082ms | 5.98 tok/s (11토큰) |
| 영→한 | Please wear your safety helmet before entering the site. | 현장에 들어가기 전에 안전모를 착용하십시오. | 1254ms | 3095ms | 5.97 tok/s (12토큰) |

**2호기 결과 (10/19 11:17)**: 출력이 1호기와 같다. 첫 토큰 1424ms·1262ms, decode 5.91·5.92 tok/s. 첫 로딩은 13.9초, 최대 RSS는 1548MB, 54.9→56.5°C, `throttled=0x0`.

- 입력은 채팅 템플릿을 포함해 35토큰이다.
- 모델 로딩은 첫 실행 10.8초, 두 번째부터 0.34초다. 첫 로딩 때 모델 옆에 XNNPACK 캐시(`model.litertlm.xnnpack_cache_*`, 788MB)를 만들기 때문이다.
- 최대 RSS는 1693MB다(`ru_maxrss`, 명세의 "약 1.4GB"보다 크다). 메모리 매핑한 모델 파일 중 읽은 부분이 포함된 값이다.
- 실행 전후 온도는 56.5°C, `throttled=0x0`이었다.

## 6. 측정

### 6.1 방법

```bash
COOL=55 ~/e111/bench/bench_cool.sh <prefill 토큰> <decode 토큰> <횟수> ~/e111/logs/bench-cool.log
```

[bench_cool.sh](gemma-translator/bench_cool.sh)는 `litert-lm benchmark`를 돌린다. 쿨러가 없으므로 매 회 시작 전에 55°C 아래로 식을 때까지 기다린다. 실행 중에는 1초마다 `get_throttled`를 읽어 스로틀이 섞였는지 기록한다. 모델 캐시는 이미 만들어진 상태라 첫 회를 버리지 않았다(`Init time` 약 0.68초).

### 6.2 결과 (1호기 10/19 10:53~10:58, 2호기 11:17~11:24, litert-lm 0.13.1, CPU)

표시가 없는 줄은 1호기다. 두 대의 값이 같은 범위에 있다.

| prefill / decode 토큰 | 횟수 | 첫 토큰 | prefill tok/s | decode tok/s | 시작→끝 온도 | 스로틀 |
|---|---|---|---|---|---|---|
| 120 / 16 | 2 | 1.31, 1.35초 | 105.0, 101.8 | 5.82, 5.83 | 43→59°C | 없음 |
| 136 / 16 | 2 | 10.86, 10.22초 | (12.7, 13.5) | 5.76, 5.78 | 52→68°C | 없음 |
| 150 / 40 | 3 | 10.29, 10.46, 10.14초 | (14.8, 14.6, 15.1) | 5.87, 5.91, 5.90 | 53→74°C | 없음 |
| 1024 / 256 | 2 | 10.97, 10.42초 | 94.8, 99.9 | 5.98, 5.90 | 55→81°C | 2회차 끝에 온도 상한(`0xe0008`) |
| **2호기** 120 / 16 | 2 | 1.30, 1.33초 | 106.9, 103.7 | 5.74, 5.77 | 55→64°C | 없음 |
| **2호기** 136 / 16 | 1 | 10.66초 | (13.0) | 5.76 | 54→71°C | 없음 |
| **2호기** 150 / 40 | 2 | 10.33, 10.26초 | (14.8, 14.9) | 5.85, 5.84 | 54→74°C | 없음 |
| **2호기** 1024 / 256 | 1 | 10.68초 | 97.5 | 5.73 | 57→83°C | 끝 무렵 온도 상한(`0x80008`) |
| (참고) 공식, Pi 5 16GB | – | 7.8초 | 133 | 7.6 | – | – |
| (참고) Google 블로그, Pi 5 8GB | – | – | 99 | 9 | – | – |

- 괄호 안 prefill 값은 실제 입력 토큰 수로 나눈 값이라 낮게 보인다. 이유는 6.3에 있다.
- 10:47~10:49에 식히지 않고 150/40을 연속으로 돌린 2회도 결과가 같았다(첫 토큰 10.4, 10.5초). 다만 2분 만에 80.7°C에 닿아 멈췄다.

### 6.3 해석

**128토큰 경계.** 모델 안에 prefill 계산 그래프가 `prefill_128`과 `prefill_1024` 두 개뿐이다(엔진 로그 `signature=prefill_128`, `signature=prefill_1024`). 입력이 128토큰 이하면 128칸 그래프로 1.3초에 끝난다. 128을 넘으면 **실제 길이와 상관없이** 1024칸 그래프로 계산해 10.5초쯤 걸린다. 136토큰과 1024토큰의 첫 토큰 시간이 거의 같고, 둘의 차이(8배)가 1024÷128과 같다.
→ MT 트랙: **시스템 프롬프트 + 용어집 + 입력 문장(템플릿 포함)을 128토큰 안에** 넣으면 첫 토큰이 약 1.3초다. 지금 시험 프롬프트가 35토큰이므로 용어집과 긴 문장에 쓸 여유는 약 90토큰이다. 이 경계가 버전에 따라 바뀌는지(0.18.0, `prefill_chunk_size` 설정)는 확인하지 않았다.

**prefill 속도 자체는 정상**이다(95~105 tok/s, 블로그의 8GB 수치 99와 비슷). 엔진은 CPU 4스레드(`number_of_threads: 4`)로 돈다.

**decode가 공식값보다 느리다**(5.9 대 7.6~9 tok/s). 엔진 로그에서 KV 캐시 크기가 4096으로 잡혀 있다. `max_num_tokens`를 키우면 decode가 느려진다는 보고(LiteRT-LM #2568)가 있어서, 512·1024로 줄여 보는 것이 다음 실험이다. 번역문이 10~12토큰이면 생성에 약 2초가 걸린다.

**발열.** 쿨러 없이 1분 안팎 연속 계산하면 80°C를 넘고 온도 상한(soft limit)이 걸린다. 식힌 뒤 한 번씩 재면 결과가 같지만, 시연처럼 계속 돌리면 스로틀이 걸린다. 능동 쿨러가 필요해 보인다.

## 7. 오프라인 (N-01)

**확인 방법.** Wi-Fi는 그대로 두고, 번역 시험만 네트워크가 없는 공간에서 돌린다. `unshare -rn`은 sudo 없이 네트워크 장치가 `lo`뿐인 공간을 만든다.

```bash
HF_HUB_OFFLINE=1 unshare -rn venv/bin/python ~/e111/bench/mt_smoke.py 2>&1 | tee ~/e111/logs/mt-smoke-offline.log
```

결과: 1호기(10:50)는 같은 번역에 첫 토큰 1414ms·1259ms, decode 5.96·6.02 tok/s였다. 2호기(11:23)는 같은 번역에 첫 토큰 1412ms·1380ms, decode 5.60·5.63 tok/s였다. 2호기는 1024/256 측정 직후라 온도 상한이 걸린 채였다. 번역 실행 중에는 인터넷을 쓰지 않는다.

**환경변수 자리.** 나중에 systemd 유닛(`Environment=`)이나 `start.sh`에 넣는다.

| 변수 | 값 | 이유 |
|---|---|---|
| `HF_HUB_OFFLINE` | `1` | huggingface_hub가 네트워크로 확인·다운로드하지 않게 한다. 지금 번역 경로는 로컬 파일만 쓰지만, 실수로 `--from-huggingface-repo` 같은 호출이 들어가도 막힌다 |
| `HF_HUB_DISABLE_TELEMETRY` | `1` | 통계 전송을 끈다 |
| `LITERT_LM_DIR` | (기본 `~/.litert-lm`) | 모델 위치를 바꿀 때만 |
| `PIP_CONFIG_FILE` | `/dev/null` | 설치할 때만. piwheels를 끈다 |

**남은 것.**
- XNNPACK 캐시는 첫 로딩 때 모델 옆에 **쓴다**(다운로드는 아님). 읽기 전용 이미지로 만들면 캐시 위치(`Engine(cache_dir=...)`)를 정해야 한다.
- moonshine 한국어 STT·TTS 모델은 첫 요청 때 인터넷에서 받는다. 이번 범위 밖이다(§9).
- 업스트림 `start.sh`는 시작할 때 `ping 8.8.8.8`로 최대 15초 기다린다. 우리 구조에서는 뺀다.

## 8. 겪은 문제와 해결 (10/19)

| 증상 | 원인 | 해결 |
|---|---|---|
| (예방) 업스트림 `setup.sh`가 바로 실패한다 | `pip install --require-hashes`인데 `requirements.txt`에 해시가 없다 | `setup.sh`를 쓰지 않고 §3으로 설치. 해시는 [requirements.lock.txt](gemma-translator/requirements.lock.txt)로 고정 |
| (예방) PyPI가 아닌 wheel이 섞일 수 있음 | Pi OS `/etc/pip.conf`에 `extra-index-url=https://www.piwheels.org/simple` | `PIP_CONFIG_FILE=/dev/null` |
| (예방) 모델 버전을 고정할 수 없음 | `litert-lm import --from-huggingface-repo`(0.13.1)에 리비전 옵션이 없다 | `hf download --revision`으로 받고 SHA256 확인 후 로컬 파일을 import |
| 노트북에서 1·2·3호기로 `No route to host`. Pi 화면의 `hostname -I`는 주소를 그대로 보여 줌 | SSAFY AP가 쉬고 있는 기기를 목록에서 지운다. Pi는 모른 채 "연결됨"으로 있다가, 무언가를 보내는 순간 AP가 `reason=6`으로 끊어 다시 붙는다(wpa_supplicant 로그). Wi-Fi 절전을 꺼도 쉬고 있으면 떨어졌고, 15초마다 통신이 있으면 20분 동안 한 번도 떨어지지 않았다 | 작업할 때는 SSH `ServerAliveInterval=15`로 연결을 유지하고, 떨어지면 Pi 화면에서 `ping -c 3 192.168.30.1`로 깨운다. 자세한 기록은 [os-install.md](os-install.md) §6, 대책은 [version-pin.md](version-pin.md) V-6 |
| `litert-lm benchmark` 중 Ctrl+C가 바로 안 먹음 | 네이티브 코드가 도는 동안 SIGINT를 처리하지 않는다 | 기다리거나 다른 창에서 `kill <pid>` |
| 150/40 벤치마크 2회 만에 80.7°C | 쿨러 없음 | `bench_cool.sh`로 식혀 가며 측정 |
| 조사 문서의 "패키지 42개"와 다름 | `requirements.txt`는 41줄이다 | 41개로 기록 |

## 9. 하지 않은 것과 다음

- **3호기 맞추기**: 2호기는 §4로 1호기와 같게 맞췄다. 3호기는 다른 팀원이 설치 중이라, 끝난 뒤 §4의 비교법으로 확인한다. 다르면 venv만 지우고 §4로 다시 깔면 된다(시스템은 건드리지 않는다).
- **설치 스크립트로 옮기기**: §3·§4를 `provision.sh`로 옮기고, §4의 비교를 `verify.sh`로 만든다. 그러면 골든 이미지(V-2)를 만들 때도 같은 스크립트를 쓴다.
- **음성·화면(원본 앱 전체)**: sudo로 `libportaudio2`(sounddevice), `nodejs npm`(화면 앱 빌드)을 깔고, moonshine 한·영 모델을 미리 받아야 한다. apt는 세 대에 똑같이 하고, 먼저 `apt-get -s install`로 기존 패키지가 올라가지 않는지 본다.
- **MT 트랙 실험**: `max_num_tokens` 512·1024의 decode 속도, litert-lm 0.18.0과 비교, 128토큰 예산 안의 프롬프트·용어집, `temperature`·`top_k` 품질 비교, `litert-lm serve` 경유와 Python API 직접 호출의 첫 토큰 비교.
- **쿨러**: 연속 운용 시 스로틀이 걸린다. 리스크 표에 올린다.
- **fork 위치**: 업스트림을 어디에 fork할지(팀 GitLab 저장소 안, 별도 저장소) 정하지 않았다. 지금은 Pi에 업스트림을 그대로 받아 두었다.
