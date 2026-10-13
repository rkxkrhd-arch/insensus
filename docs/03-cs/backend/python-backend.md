# 이 프로젝트에 필요한 Python 백엔드

- 작성일: 2026-10-12
- 대상: Java 경험자, Python 입문
- 범위: 이 프로젝트에서 실제로 쓰는 것만. 버전은 손정민님의 버전 고정표를 따른다 (Trixie 기반 → Python 3.13 예상).

## 1. Java → Python 빠른 전환

| Java | Python | 주의 |
|---|---|---|
| `class` + getter/setter | `@dataclass` 또는 pydantic `BaseModel` | getter/setter를 만들지 않는다 |
| `interface` | `typing.Protocol` (구조적 타입) | 상속 없이도 메서드만 맞으면 통과 |
| `enum` | `enum.Enum` / `StrEnum` | 상태 머신 상태에 사용 |
| `List<String>` | `list[str]` | 타입 힌트는 실행 시 검사하지 않음 → `mypy`/`pyright`로 검사 |
| `ExecutorService` | `concurrent.futures`, `asyncio` | §3, §6 참고 |
| `synchronized` | `threading.Lock` | 가능하면 큐로 넘겨서 락 자체를 피한다 |
| Maven/Gradle | `uv` 또는 `pip` + `venv` | Pi에서는 오프라인 설치를 위해 wheel을 미리 받아 둔다 |
| JUnit | `pytest` (+ `pytest-asyncio`) | 테스트 함수는 그냥 `def test_...():` |

## 2. 메시지 모델 — pydantic

MQTT로 오가는 JSON은 **반드시 모델로 검증**한다. 버전이 다른 단말이 섞여도 이상한 메시지 때문에 죽지 않게 하기 위해서다.

```python
from enum import StrEnum
from pydantic import BaseModel, Field

class Lang(StrEnum):
    KO = "ko"
    EN = "en"

class Utterance(BaseModel):
    v: int = 1                      # 스키마 버전
    msg_id: str                     # 중복 제거용 (uuid)
    sender: str                     # 자기 발화 필터용 device_id
    lang: Lang
    text: str = Field(max_length=500)
    ts_ms: int                      # 송신 단말 기준 시각 (단말 간 비교 금지)

raw = b'{"msg_id":"a1","sender":"dev-03","lang":"ko","text":"안전모 착용","ts_ms":1}'
u = Utterance.model_validate_json(raw)     # 형식이 틀리면 ValidationError
payload = u.model_dump_json()              # str
```

> 실제 필드는 `04-architecture/mqtt-protocol.md`에서 확정한다. 위는 예시다.

## 3. 핵심 난이도: 스레드와 asyncio 섞기

한 프로세스 안에 실행 방식이 다른 것이 세 종류 있다.

| 구성요소 | 실행 방식 |
|---|---|
| paho-mqtt (`loop_start()`) | **자체 네트워크 스레드**에서 콜백 호출 |
| gpiozero (`when_pressed`) | **자체 스레드**에서 콜백 호출 |
| FastAPI / WebSocket, 타이머 | **asyncio 이벤트 루프** (메인 스레드) |

규칙은 하나다. **모든 이벤트를 asyncio 루프 하나로 모으고, 상태 변경은 그 루프 안에서만 한다.** 그러면 락이 필요 없다. 다른 스레드에서 루프로 넘길 때는 `loop.call_soon_threadsafe`를 쓴다.

```python
import asyncio
import paho.mqtt.client as mqtt

async def main() -> None:
    loop = asyncio.get_running_loop()
    events: asyncio.Queue[tuple[str, bytes]] = asyncio.Queue()

    def on_message(client, userdata, msg):            # ← paho 스레드에서 실행됨
        # 여기서 상태를 바꾸거나 await 하면 안 된다. 루프로 넘기기만 한다.
        loop.call_soon_threadsafe(events.put_nowait, (msg.topic, msg.payload))

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="dev-01")
    client.on_message = on_message
    client.connect("localhost", 1883, keepalive=6)
    client.subscribe("demo/#", qos=1)
    client.loop_start()                                # 네트워크 스레드 시작

    while True:
        topic, payload = await events.get()            # ← 메인 루프에서 처리
        print(topic, payload)

asyncio.run(main())
```

- paho-mqtt 2.x는 `Client(...)` 첫 인자로 `CallbackAPIVersion`을 요구한다. 1.x 예제 코드를 그대로 쓰면 에러가 나거나 콜백 시그니처가 다르다.
- gpiozero 콜백도 똑같이 `call_soon_threadsafe`로 넘긴다.
- 대안: `aiomqtt`(asyncio 네이티브 MQTT 래퍼). 다만 버전 고정 대상이 하나 늘어나므로 팀 합의 후 결정한다.

## 4. asyncio 최소 개념

| 개념 | 한 줄 설명 | 이 프로젝트에서 |
|---|---|---|
| `async def` / `await` | 기다리는 동안 다른 작업에 양보 | WS 송신, 큐 대기 |
| `asyncio.create_task` | 백그라운드 작업 시작 | 하트비트 송신 루프 |
| `asyncio.Queue` | 루프 안 생산자-소비자 | 이벤트 버스, 재생 큐 |
| `asyncio.wait_for` / `loop.call_later` | 타임아웃 | **무음 10초**, 응답 대기 |
| `asyncio.to_thread` | 블로킹 함수를 스레드로 | 짧은 파일 I/O |
| `TimerHandle.cancel()` | 예약 취소 | 말소리가 들리면 10초 타이머 리셋 |

**금지:** 루프 안에서 `time.sleep()`이나 모델 추론처럼 오래 걸리는 동기 호출을 하는 것. 그 순간 MQTT 처리, UI 갱신, 타이머가 전부 멈춘다.

## 5. 상태 머신 — 순수 함수로 짜고 테스트로 고정

I/O 없이 "현재 상태 + 이벤트 → 다음 상태 + 해야 할 일"만 계산하는 함수로 만든다. 이렇게 하면 MQTT·GPIO 없이 pytest만으로 모든 전이를 검증할 수 있다.

```python
from enum import StrEnum, auto

class S(StrEnum):
    IDLE = auto()        # LED 소등
    REQUESTING = auto()  # 주황 점멸
    SPEAKING = auto()    # 초록 점등, 마이크 개방

class E(StrEnum):
    BUTTON = auto()
    GRANTED = auto()
    REVOKED = auto()
    SILENCE_TIMEOUT = auto()

# (현재 상태, 이벤트) → (다음 상태, 부수효과 목록)
TABLE: dict[tuple[S, E], tuple[S, list[str]]] = {
    (S.IDLE, E.BUTTON):             (S.REQUESTING, ["publish_request"]),
    (S.REQUESTING, E.BUTTON):       (S.IDLE,       ["publish_cancel"]),
    (S.REQUESTING, E.GRANTED):      (S.SPEAKING,   ["open_mic"]),
    (S.SPEAKING, E.BUTTON):         (S.IDLE,       ["close_mic", "publish_release"]),
    (S.SPEAKING, E.REVOKED):        (S.IDLE,       ["close_mic"]),
    (S.SPEAKING, E.SILENCE_TIMEOUT):(S.IDLE,       ["close_mic", "publish_release"]),
}

def step(state: S, event: E) -> tuple[S, list[str]]:
    return TABLE.get((state, event), (state, []))   # 정의되지 않은 조합은 무시

def test_request_then_cancel():
    s, fx = step(S.IDLE, E.BUTTON)
    assert s is S.REQUESTING and fx == ["publish_request"]
    s, fx = step(s, E.BUTTON)
    assert s is S.IDLE and fx == ["publish_cancel"]
```

> 위 표는 명세서의 LED 흐름을 옮긴 예시다. 진행자 쪽 상태, 끊김, 순번(epoch) 처리는 설계 문서에서 확정한다.

## 6. 모델 추론은 별도 프로세스로

Python은 GIL 때문에 **한 프로세스 안에서는 파이썬 코드가 한 번에 한 스레드만** 실행된다. 네이티브 라이브러리가 GIL을 풀어 주기도 하지만, 그것에 기대지 말고 ASR·MT·TTS는 **각각 별도 프로세스**로 띄우는 것을 기본안으로 한다. → ADR-004 후보

```python
import asyncio
from concurrent.futures import ProcessPoolExecutor

_model = None

def _init() -> None:                 # 워커 프로세스에서 1번만 실행 (모델 로드)
    global _model
    _model = "load gemma here"

def _translate(text: str, tgt: str) -> str:   # 워커 프로세스에서 실행
    return f"[{tgt}] {text}"

async def main() -> None:
    loop = asyncio.get_running_loop()
    mt = ProcessPoolExecutor(max_workers=1, initializer=_init)
    out = await loop.run_in_executor(mt, _translate, "안전모 착용", "en")
    print(out)

if __name__ == "__main__":            # 멀티프로세싱에서는 필수
    asyncio.run(main())
```

- 위 방식은 결과를 한 번에 받는다. **번역을 토큰·문장 단위로 스트리밍**하려면 `multiprocessing.Queue`로 조각을 계속 보내는 전용 워커 프로세스가 필요하다. 지연 목표(첫 음성 2초)를 맞추려면 결국 이 구조가 필요하다.
- 동시 발화는 1명이라 단말당 번역은 항상 1건이다. 워커는 1개면 충분하다.

## 7. 재생 큐 — 적체 시 오래된 것 폐기

`collections.deque(maxlen=N)`은 가득 찬 상태에서 새 항목을 넣으면 **가장 오래된 항목을 자동으로 버린다.** 명세서 F-06과 정확히 같은 동작이다.

```python
from collections import deque
q: deque[str] = deque(maxlen=3)
for s in ["a", "b", "c", "d"]:
    q.append(s)
assert list(q) == ["b", "c", "d"]   # "a" 폐기
```

asyncio에서 쓰려면 deque에 `asyncio.Event`를 붙여서 소비자를 깨우는 형태로 감싼다 (실습 10).

## 8. 테스트 도구

| 도구 | 용도 |
|---|---|
| `pytest` | 단위 테스트 |
| `pytest-asyncio` | `async def test_...` |
| gpiozero `MockFactory` | Pi 없이 버튼·LED 테스트 (`Device.pin_factory = MockFactory(pin_class=MockPWMPin)` — RGBLED는 PWM 핀 필요) |
| mosquitto (노트북) | 통합 테스트용 실제 브로커 |

## 실습 체크리스트 (1시간)
- [ ] `uv` 또는 `venv`로 가상환경을 만들고 `paho-mqtt`, `pydantic`, `pytest`, `pytest-asyncio` 설치
- [ ] §3 코드를 실행하고, 다른 터미널에서 `mosquitto_pub -t demo/x -m hi` 로 메시지 보내기
- [ ] §3 `on_message` 안에 `time.sleep(2)`를 넣어 보고 무엇이 느려지는지 관찰한 뒤 원상 복구
- [ ] §5 테스트를 `pytest`로 실행하고, 전이 하나를 일부러 틀리게 바꿔 실패하는 것 확인
