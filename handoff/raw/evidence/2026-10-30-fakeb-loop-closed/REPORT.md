> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 가짜 B `_read` 와 닫힌 루프: 정범님 보고서 확인 (2026-10-30)

develop 83158b0 · 노트북 WSL2 16코어 · Python 3.13.13 · pytest 9.1.1 · paho 2.1.0 · mosquitto 2.0.18.
저장소는 읽기만 했다. 사본은 `git archive origin/develop backend infra` 로 만들었다. 커밋·push·MR·Jira 는 없다.

## 결론

정범님 보고서는 맞습니다. 시험이 끝나 루프가 닫힌 뒤 `fake_b.py:122` 가 그 루프에 줄을 넘겨 RuntimeError 가 나고, 경고는 다음 시험 이름에 붙습니다. 보고서의 고치는 안을 넣으면 test_fake_b.py 만 돌렸을 때 경고가 300판 중 28판에서 0판으로 줄어듭니다.

어제 실패한 브로커 시험 둘은 이 문제와 원인이 다릅니다. presence 실패는 `presence.py` 의 정상 종료 경합입니다(상해님 control 코드). 정상 종료가 가끔 DISCONNECT 를 브로커에 전하지 못하고, 그러면 Will 이 나갑니다. No_Local 실패는 공유 브로커(localhost:1883)에서 다른 실행의 발화가 섞인 것입니다.

추천: 보고서 안으로 고치되, 예외를 버리는 범위를 한 줄로 좁힙니다(`if not loop.is_closed(): raise`, 3절).

## 1. 보고서 주장별 확인

**맞음: 줄 번호와 인용.** `fake_b.py:16~19`, `117~122`, `tests/test_fake_b.py:84~99`, `97`, `99` 모두 develop 과 글자까지 같습니다.[^1][^2] 저장소 기준 경로는 `backend/control/…` 입니다.

**맞음: 122행에서 터진다.** 경고가 난 28판 모두 역추적이 `fake_b.py", line 122` 입니다.

**맞음: `test_마이크를_닫으면_무음을_재지_않는다` 에 붙고, 그 시험에는 잘못이 없다.** 28판 모두 이 이름에 붙었습니다. 이 시험은 표준 입력을 안 씁니다(`FakeB("ko")`, test:107).

**맞음: 기본은 경고이고, `-W error` 를 쓰면 빨개진다.** `-W error::pytest.PytestUnhandledThreadExceptionWarning` 으로 100판 중 9판이 빨개졌습니다. 그 시험의 FAILED 가 6판, setup ERROR 가 3판입니다. CI(`.gitlab-ci.yml` test-backend)는 `-W error` 를 쓰지 않아서 경고로만 남습니다.

**맞음: 방아쇠는 test:97.** 이 시험의 command 는 `lambda line: None` 입니다(test:89). 그래서 None 이 처리됐는지 기다릴 방법이 없습니다. 같은 파일의 다른 두 시험은 기다립니다(test:61, test:193).

**맞음: 121행(`_typed`)도 같은 식으로 터진다.** 루프가 닫힌 뒤 글 줄을 넣으면 121행에서 터집니다(확정 재현 B·C, 10판 중 10판). 실제 시험 300판에서는 121행으로 터진 판이 없습니다. 루프가 닫힌 뒤에 글 줄을 넣는 시험이 없기 때문입니다. 고치는 안은 121행도 막습니다.

**일부 맞음: "단말에서는 표준 입력이 닫히는 때가 프로세스가 끝나는 때".** node.py 는 입력이 끝나도(Ctrl+D) 끝나지 않고 받기를 계속합니다(node.py:110, 511~512). 단말은 Ctrl+C·SIGTERM 으로 끝납니다. 그때 표준 입력은 보통 열려 있습니다. 그래서 스레드는 readline 에서 막혀 있다가 프로세스와 같이 죽습니다. 이유는 다르지만 "단말은 안 망가진다"는 결론은 같습니다.

**맞음: "최악이라도 끝날 때 stderr 에 역추적 한 번".** 노트북에서 node.py 의 표준 입력에 줄을 쉬지 않고 넣으면서 SIGTERM 으로 끝냈습니다. 60판 중 1판에 `Exception in thread Thread-1 (_read):` 머리 한 줄만 찍혔습니다. 본문은 인터프리터가 끝나면서 잘렸습니다. 고친 사본은 40판 중 0판입니다. 줄을 1 ms 간격으로 넣으면 20판 중 0판입니다. 사람이 치는 속도에서는 사실상 일어나지 않습니다. Pi 에서는 보지 않았습니다.

**일부 맞음: 그림의 "뒤늦게 None 이 도착".** None 은 루프가 닫히기 **전**에 들어갑니다(test:97 은 scenario 안에 있습니다). 늦는 것은 스레드가 깨어나 122행에 닿는 순간입니다. 원인 설명은 그대로 맞습니다.

**맞음(조건만 다름): "645 passed, 16 skipped".** 이 노트북에는 mosquitto 가 있습니다. 그래서 16개를 건너뛰지 않고 661 passed 가 나옵니다(645 + 16). CI 이미지(python:3.13-slim)에는 mosquitto 가 없어서 보고서와 같은 조건입니다.

**확인 못 함: Python 3.13.17.** 이 노트북은 3.13.13 입니다.

**빈도는 크기만 같음.** 보고서는 test_fake_b.py 만 돌려서 10판 중 3판, 20판 중 2판이었습니다. 여기서는 300판 중 28판(9.3%)입니다. 전체 시험은 보고서가 6판 중 3판, 여기서는 10판 중 0판, 어제 기록(review-53-54/flaky-*.log)은 12판 중 2판입니다. 숫자는 기계에 따라 다릅니다.

## 2. 재현 수치

방법: 사본을 둘 만들었습니다. before 는 develop 그대로이고, after 는 보고서 안을 넣은 것입니다. 한 판은 새 pytest 프로세스 하나입니다(`-q -p no:cacheprovider`). before 와 after 를 한 판씩 번갈아 돌렸습니다. 출력에 `PytestUnhandledThreadExceptionWarning: Exception in thread` 가 있으면 경고 판으로 셌습니다. 전체 시험의 브로커 시험은 공유 1883 에 retained 가 더 쌓이지 않게 내 mosquitto(빈 포트)에 붙였습니다.

```
                                         고치기 전              고친 뒤
test_fake_b.py 만                        28/300  (모두 122행)    0/300
test_fake_b.py, -W error                 9/100   빨강           0/100
전체 backend                              0/10                  0/10
전체 backend, -W error                    fake_b 0/3            0/3   (presence 실패 3판은 4-1)
확정 재현 (루프를 닫은 뒤 줄을 넣는다)       15/15                 0/15
node.py 표준 입력을 쉬지 않고 넣으며 SIGTERM  1/60  머리 한 줄만        0/40
```

고치는 안이 아무 효과가 없다면, 300판이 모두 조용할 확률은 0.907^300 ≈ 2×10⁻¹³ 입니다.

확정 재현(`scripts/repro.py`)은 `asyncio.run` 이 돌아온 뒤, 즉 루프가 닫힌 뒤에 줄을 넣습니다. 경우마다 5판씩 돌렸고 매번 같았습니다.

```
A 닫힌 뒤 None            before: RuntimeError at _read:122    after: 없음
B 닫힌 뒤 글 줄 + None     before: RuntimeError at _read:121    after: 없음
C 닫힌 뒤 글 줄만          before: RuntimeError at _read:121    after: 없음 (스레드가 다음 줄을 기다린다)
```

## 3. 고치는 안 평가와 추천

보고서 안은 맞게 동작합니다. 걱정되는 점 셋을 확인했습니다.

**진짜 버그까지 삼키는가: 아닙니다.** `try` 는 넘기는 호출 하나만 감쌉니다. `_typed` 와 `_command` 는 나중에 루프 스레드에서 돌기 때문에, 그 안의 오류는 `try` 밖에서 납니다. command 가 ZeroDivisionError 를 내게 해서 확인했습니다. 고친 뒤에도 그 오류는 루프의 예외 처리기에 그대로 닿습니다. before 와 after 가 같습니다(`scripts/swallow.py`).

**`call_soon_threadsafe` 가 RuntimeError 말고 다른 것을 내는가: 3.13 소스로는 아닙니다.** RuntimeError 를 내는 곳은 `_check_closed` 하나뿐입니다.[^3] debug 모드에서는 TypeError 를 낼 수 있지만(인자가 코루틴이거나 호출할 수 없는 것일 때), 이것은 RuntimeError 가 아니어서 안 삼킵니다. 또 asyncio 자신도 닫히는 도중에 온 콜백은 조용히 버립니다. 셀렉터 루프는 self-pipe 를 먼저 닫고 그다음에 `_closed = True` 로 바꿉니다. 그 사이에 온 호출은 예외 없이 `_ready` 에 들어갔다가 `_ready.clear()` 로 사라집니다.[^4] 그러니 "받을 쪽이 없으면 버린다"는 asyncio 가 원래 하는 일과 맞습니다.

**남는 위험은 하나입니다.** `except RuntimeError: pass` 는 앞으로 파이썬이 이 자리에 다른 RuntimeError 를 더하면 그것까지 삼킵니다. 한 줄로 막을 수 있습니다.

```python
    try:
        loop.call_soon_threadsafe(fn, arg)
    except RuntimeError:
        if not loop.is_closed():  # 닫혀서 난 것만 버린다. 한 번 닫힌 루프는 다시 열리지 않는다
            raise
```

`_closed` 는 True 로만 바뀝니다(base_events.py:749). 그래서 예외가 난 뒤에 보면 경합이 없습니다. 보고서가 버린 ②는 부르기 전에 보는 방식이었고, 이것은 부른 뒤에 봅니다. 가짜 루프로 확인했습니다. 닫히지 않은 루프가 RuntimeError 를 내면, 보고서 안은 삼키고 좁힌 안은 다시 냅니다. 좁힌 안도 확정 재현 15판 모두 조용했고, 콜백 오류는 그대로 보입니다(`patches/fake_b-after2.diff`).

**보고서가 버린 길 ①②③에는 모두 동의합니다.**
- ① 시험마다 끝까지 기다리기: test_친_줄이… 는 commands 를 모으도록 바꾸면 기다릴 수 있습니다. 하지만 다음에 쓰는 시험이 또 잊을 수 있습니다. 고치는 안을 넣으면 이것까지 할 필요는 없습니다.
- ② `is_closed()` 를 먼저 보기: 보는 것과 부르는 것 사이에 잠금이 없습니다(base_events.py:876~885).
- ③ 스레드를 멈추고 기다리기: `for line in sys.stdin` 의 readline 은 다른 스레드에서 깨울 수 없습니다. `asyncio.to_thread` 로 바꾸면 `asyncio.run` 이 끝날 때 기본 실행기를 최대 300초 기다립니다(runners.py:72~73, constants.py:34). fake_b.py 16~19행 주석이 말한 그대로입니다.

**지시서가 물은 다른 길(루프가 닫히기 전에 스레드를 끝내기)도 권하지 않습니다.**
- FakeB.close() 에 잠금과 "닫힘" 표시를 두는 방법이 있습니다. `_read` 는 잠금 안에서 표시를 보고 넘깁니다. node.run 은 루프를 닫기 전에 close 를 부르므로(node.py:554~555 → device_link.py:68~69) 단말에서는 맞게 동작합니다. 하지만 close 를 부르지 않는 시험이 셋 있습니다(test:71, 84, 103). 그래서 시험의 함정이 그대로 남고, 잠금과 "close 를 꼭 부른다"는 약속만 늘어납니다.
- 스레드 없이 읽는 방법도 있습니다(`loop.add_reader`, `connect_read_pipe`). 하지만 유닉스 전용이고, `connect_read_pipe` 는 일반 파일을 받지 못합니다(`node < 파일` 이 깨집니다, unix_events.py:510~516). 시험의 queue 반복자도 모두 바꿔야 합니다. 경고 하나를 없애기에는 너무 큰 일입니다.

**추천: 보고서 안 + 한 줄로 좁히기.** 덧붙일 것 셋입니다.
- 84행(버튼 콜백)도 같은 모양으로 넘깁니다. 하지만 node.run 과 시험 모두 루프를 닫기 전에 buttons.close() 를 불러서, 지금은 문제가 나지 않습니다. 같은 함수로 바꿀지는 선택입니다.
- 진짜 B(device/)의 ASR·마이크 스레드도 call_soon_threadsafe 로 넘기도록 되어 있습니다(contract/events.py:55, 401, 445). 같은 함정이 생길 수 있습니다. 그때 `_to_loop` 를 함께 쓸 자리로 옮기면 됩니다.
- 고친 뒤 달라지는 점이 하나 있습니다. 지금은 늦게 온 줄에서 스레드가 죽습니다. 고친 뒤에는 그 줄만 버리고 다음 줄을 기다립니다(재현 C). 단말에서는 곧 프로세스가 끝나므로 차이가 없습니다.

## 4. 어제 브로커 실패와의 관계

셋 다 fake_b 와 원인이 다릅니다. "끝낼 때의 순서" 문제라는 모양만 닮았습니다.

오늘 다시 돌린 결과입니다. 브로커 시험 두 파일(16개)을 돌렸습니다.
- 내 mosquitto(빈 포트, retained 없음) 20판: 실패 0
- 공유 1883 20판: presence 0, No_Local 0. 다른 시험 하나가 1판 실패했습니다(4-3).

### 4-1. presence: 정상 종료했는데 Will 이 나간다 (presence.py 의 진짜 경합)

어제 실패는 test_presence_broker.py:195 의 `obs.collect(...) == []` 자리에서 `['offline']` 가 나온 것입니다. 정상 종료한 뒤 offline 이 하나 더 왔다는 뜻입니다.

이 시험의 순서를 흉내 내는 스크립트(`scripts/probe_presence.py`)를 만들었습니다. 그 단말에서 온 presence 를 시각과 페이로드까지 모두 적습니다. Will 페이로드는 접속하기 전에 만들어 둡니다(presence.py:79~90). 그래서 sent_at 이 online 보다 이르면 그 메시지는 Will 입니다.

```
브로커 상태                                      판    offline 이 더 온 판
빈 브로커                                         60    0
retained presence 95개를 넣은 브로커                30    2   (+5.1초, +6.1초 · 페이로드 = Will)
retained 300개                                    25    1
다른 단말 presence 를 계속 흘린 브로커               25    3
  └ 같은 조건, 끝내기 전에 구독부터 끊은 진단 사본     25    0
  └ retained 300, 끝내기 전에 0.5초 쉰 진단 사본      25    0
전체 시험 26판을 한 브로커에서 이어 돌림
  (retained 가 판마다 쌓인다)                       26    3   (마지막 6판 안에서만)
```

Will 이 나간 판은 브로커 로그에 `Received DISCONNECT` 가 없고 `closed its connection` 만 남습니다. 앞의 6판이 모두 그렇고, 전체 시험 3판도 그렇습니다. Will 이 안 나간 판은 모두 `Received DISCONNECT … disconnected` 입니다. 로그를 자세히 본 2판에서는, 그 순간 브로커가 그 단말에 retained 를 보내는 중이었습니다. 단말은 44개 중 24개, 97개 중 79개에만 PUBACK 을 보냈습니다(`runs/probe-presence-seeded/broker-3clients.log`).

```
단말(presence)                              브로커
 PRESENCE_ALL 구독 ─────────────────────────▶ retained 를 몰아 보낸다 (공유 1883 에는 100개 넘게 있다)
 online 보냄                                  …아직 보내는 중
 ◀── SIGTERM (시험은 online 을 보자마자 보낸다)
 offline 보냄 → PUBACK 받음 ("끝: offline 보냄")
 DISCONNECT 보냄 → 소켓 닫음
   아직 안 읽은 PUBLISH 가 있다
   → 리눅스는 FIN 대신 RST 를 보낸다
                                             다음 PUBLISH 를 쓰다가 ECONNRESET
                                             → DISCONNECT 를 읽기 전에 "끊김"으로 처리한다
                                             → Will Delay 5초 뒤 Will(offline)
```

RST 부분은 소켓만으로 따로 확인했습니다(`scripts/rst.py`). 한쪽이 안 읽은 데이터를 둔 채 닫으면, 상대가 바로 읽을 때는 마지막 바이트("BYE")를 받습니다. 상대가 쓰기부터 하면 ConnectionResetError 가 납니다. mosquitto 가 쓰기를 먼저 하다가 끊는다는 것은 로그 순서로만 봤고, mosquitto 소스는 읽지 않았습니다.

**공유 브로커에서 잘 나는 이유:** 공유 1883 에 retained offline 이 쌓여 있습니다. 10:20 에 95개, 10:30 에 107개였고, 가장 오래된 것은 10/28 15:03 입니다. 대부분 `ssafy-a…` 입니다. `test_같은_번호로_두_단말이_붙으면_진행자가_경고한다` 는 끝에 두 단말을 SIGKILL 하고(test_node_broker.py:365~366) 바로 끝납니다. 그 Will 은 5초 뒤에 오는데, 그때는 retained 정리(fixture, :160~165)가 이미 끝났습니다. 그래서 Will 이 retained 로 다시 남습니다. 빈 브로커에서 이 시험을 한 판 돌리고 7초 뒤에 보니 `ssafy-a… offline` 이 1개 남았습니다. 다른 두 시험은 남기지 않았습니다(`runs/leak`). 결국 같은 브로커로 돌릴수록 retained 가 늘고, 구독하자마자 받는 양도 늘어서 이 경합이 잘 납니다. 전체 시험 26판을 한 브로커에서 이어 돌렸을 때 마지막에만 실패가 나온 것도 이 때문입니다.

**단말에 미치는 영향:** node.py 도 같은 순서로 끝냅니다(node.py:557~559: say_offline → disconnect → loop_stop).[^5] 메시지를 받는 중에 Ctrl+C 로 끝내면, 가끔 5초 뒤 offline 이 한 번 더 갑니다. 상태는 이미 offline 이라 틀어지지 않습니다. 하지만 D-17("정상 종료는 Will 없이")을 어기는 경우입니다. 고치는 방향은 진단 사본과 같습니다. 구독을 먼저 끊고, UNSUBACK 을 받은 뒤에 offline 과 DISCONNECT 를 보냅니다(`patches/presence-unsub-diag.diff`, 25판 0). 이 세션에서는 고치지 않았습니다. 판 수가 작아서 "고쳐진다"고 말하려면 다시 재야 합니다.

### 4-2. No_Local: 공유 브로커에서 다른 발화가 섞임 (시험 쪽 문제)

어제 실패에서는 대조군 `ssafy-92` 가 발화를 2개 받았습니다(`assert 2 == 1`). 남는 하나의 글은 "출구는 어디에 있나요?" 입니다. 이 시험이 보낸 글은 "돌아오면 안 됨" 입니다(test_node_broker.py:399).

- make_client 는 발화 토픽 전체(`e111/v1/utterance/+`)를 구독합니다(node.py:201, sub.py:22). 그래서 시험이 기다리는 1초(:401) 동안 같은 브로커에서 누가 발화를 보내면, 그것도 셉니다.
- "출구는 어디에 있나요?" 는 같은 파일 앞쪽 시험(:202, :232)의 문장입니다. 하지만 같은 판의 앞 시험은 프로세스를 모두 끝낸 뒤라, 그 판에서 온 것이 아닙니다. 다른 실행(다른 워크트리의 pytest 등)이 같은 1883 을 쓴 것으로 봅니다.
- 재현했습니다. 빈 브로커에서 이 시험만 돌리면 pass 입니다. 다른 참여자가 0.2초마다 같은 문장을 보내게 하면 `assert 6 == 1` 로 같은 모양의 실패가 납니다(`runs/nolocal-stray`).
- 파일 머리 주석(:9)도 floor/state 에 대해 같은 섞임을 경고합니다. 이 시험은 단말 번호도 고정(ssafy-91·92)이라, 두 실행이 겹치면 서로를 끊을 수도 있습니다.

### 4-3. 오늘 새로 본 실패: test_진행자가_둘이면… (공유 1883, 20판 중 1판)

단말 하나가 SIGTERM 을 받고 -15 로 죽었습니다(test_node_broker.py:380 → :139). 신호 처리기를 달기 전에 SIGTERM 이 오면 이렇게 됩니다. node.py 는 시작하고 73~108 ms 뒤에 처리기를 답니다(30판, 중앙값 85 ms). 시작 0.05초 뒤에 SIGTERM 을 보내면 5판 모두 -15, 0.2초 뒤면 5판 모두 정상입니다. 이 시험은 참여자 `normal` 이 준비됐는지 기다리지 않고 끝냅니다(:374~380). 그래서 기계가 잠깐 느려지면 깨질 수 있습니다. 어느 단말이 죽었는지는 로그에 이름이 없어 확인하지 못했습니다. CPU 를 16개 바쁜 루프로 채우고 20판 돌렸지만 다시 나지 않았습니다. `normal` 이 죽었다는 것은 추정입니다. 이것도 fake_b 와는 관계없습니다.

## 5. 확인하지 않은 것

- Pi 에서는 아무것도 돌리지 않았습니다. 단말에서 `_read` 역추적이 찍히는지도 노트북에서만 봤습니다.
- 정범님 PC 조건(Python 3.13.17, 브로커 없음)으로는 돌리지 않았습니다.
- mosquitto 가 RST 를 받을 때 쓰기를 먼저 하는지는 소스로 보지 않았습니다. 로그 순서와 소켓 실험으로만 봤습니다. tcpdump 는 권한이 없어 쓰지 못했습니다.
- 어제 17:32 에 1883 을 쓴 다른 실행이 있었는지는 모릅니다. 공유 브로커 로그(/var/log/mosquitto)는 권한이 600 이라 읽지 못했습니다.
- 어제 !54 트리에서 실패한 test_요청_승인_발화_반납 은 남은 로그에 요약 한 줄밖에 없어서 원인을 가르지 못했습니다.
- SIGTERM 1.0초 실험에서 한 판이 -15 로 죽었습니다. 15판씩 두 번 다시 돌렸지만 다시 나지 않았고, 원인은 모릅니다.
- 84행 버튼 경로는 진짜 gpiozero 로 확인하지 않았습니다.
- node.py 종료 역추적 1/60 의 그 판 로그는 다시 돌리면서 덮어써서 남아 있지 않습니다. 그 내용(머리 한 줄, 그 뒤 "끝")은 이 세션에서 본 출력입니다.
- 공유 1883 에 남은 retained offline(100개 넘음, 내 공유 20판이 약 20개를 더함)은 지우지 않았습니다. 공용 자원이라 사용자가 정할 일입니다.
- 실수 기록: 나중에 정리하려고 `pkill -f` 를 두 번 썼는데, 둘 다 내 셸의 명령줄과 맞아서 그 셸이 죽었습니다. 다른 프로세스는 다치지 않았고(돌던 루프가 끝까지 끝남), 남은 mosquitto 1개와 임시 시험 파일은 pid 로 지웠습니다.

## 증거

이 폴더 기준:
- `scripts/`: loop.sh, broker_loop.sh, repro.py, swallow.py, node_exit.sh, probe_presence.py, seed_retained.py, seeded_ab.sh, noise.py, noisy_ab.sh, stray.py, count_retained.py, rst.py
- `runs/<이름>/summary.txt` · `out.txt`: 판마다 한 줄씩. 실패 로그는 일부만 옮겼습니다(broker-shared/run-4.log, full-werr/after-2.log 등).
- `patches/`: fake_b-after.diff(보고서 안), fake_b-after2.diff(좁힌 안), presence-unsub-diag.diff · presence-drain-diag.diff(진단용, 제안 아님)
- 원본 사본과 전체 로그: `/tmp/claude-1000/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10/scratchpad/fakeb-loop/` (before, after, after2, drain, unsub, runs/)

[^1]: `backend/control/fake_b.py:117-122` (develop 83158b0)
    ```python
    def _read(self, loop):
        for line in self._stdin:
            text = line.strip()
            if text:  # 빈 줄은 보내지 않는다 (F-01: 빈 결과는 넘기지 않는다)
                loop.call_soon_threadsafe(self._typed, text)
        loop.call_soon_threadsafe(self._command, None)
    ```
[^2]: `backend/control/tests/test_fake_b.py:89, 96-99`
    ```python
        b = FakeB("ko", iter(lines.get, None), lambda line: None)
        ...
        await asyncio.sleep(0.3)
        lines.put(None)

    asyncio.run(scenario())
    ```
[^3]: `asyncio/base_events.py:554-556, 876-878` (Python 3.13.13)
    ```python
    def _check_closed(self):
        if self._closed:
            raise RuntimeError('Event loop is closed')
    ...
    def call_soon_threadsafe(self, callback, *args, context=None):
        """Like call_soon(), but thread-safe."""
        self._check_closed()
    ```
[^4]: `asyncio/selector_events.py:104-105`, `asyncio/base_events.py:749-750`, `selector_events.py:147-149`
    ```python
        self._close_self_pipe()      # self._csock = None
        super().close()              # → self._closed = True; self._ready.clear()
    ...
        csock = self._csock          # _write_to_self: 닫히는 중이면 조용히 돌아간다
        if csock is None:
            return
    ```
[^5]: `backend/control/presence.py:210-214`, `backend/control/node.py:557-559`
    ```python
    client.loop_start()
    stop.wait()
    acked = say_offline(client, args.name)
    client.disconnect()
    client.loop_stop()
    ```

DONE
