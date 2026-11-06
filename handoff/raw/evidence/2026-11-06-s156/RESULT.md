> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-156 발언권 시나리오 노트북 baseline 결과 (2026-11-06)

## 결론

노트북(브로커 1 + 단말 3)에서 S1~S11 이 PASS 94 · FAIL 0 · 관찰 4 로 돌았다. 커밋 `67b3750` (develop `6cc7930` 위).
MR !88 을 열었다(`e9fecfa`). 이 MR 로 스토리는 끝나지 않는다. Pi 3대와 핫스팟 실행이 남았다.
도구를 고치기 전 같은 develop 코드에서는 PASS 88 · FAIL 0 · 관찰 6 으로, 11/03 값과 같았다.
지금 develop 에서 기대와 다른 제품 동작은 없다. 판정 도구의 경계 버그 하나를 찾아 고쳤다.

리베이스 충돌은 없었다. 전체 테스트는 1154 passed · skipped 0 이다. `check.sh` 는 실패 0 이다.

## 근거

명령과 출력:

```
cd backend && ../.venv/bin/python -m tools.floor_scenario.local --out <폴더>
결과: PASS 94 · FAIL 0 · 관찰 4        (run4-final/verdict.md:9, 종료 코드 0)

.venv/bin/python -m pytest backend -q -rs
1154 passed, 4 warnings in 85.18s      (pytest.txt, e9fecfa, SKIPPED 줄 0개, mosquitto 2.0.18 이 1883 에 떠 있음)

bash .claude/skills/e111-workflow/scripts/check.sh
통과 5 · 주의 0 · 실패 0               (check.txt, e9fecfa)

MR !88 파이프라인 274226: success (test-backend 1164 passed, 17 skipped, 4 warnings)
```

실행 네 번의 원본 로그가 이 폴더에 있다. 각 폴더에 단말 로그 3개, meta 3개, `broker.log`, `verdict.md` 가 있다.

| 폴더 | 무엇 | PASS · FAIL · 관찰 |
|---|---|---|
| `run1-tool-as-is` | 리베이스 뒤 도구를 고치지 않고 돌림 (develop d8e1fb5). 11/03 과 비교용 | 88 · 0 · 6 |
| `run2-final` | 도구를 고친 뒤 첫 실행. S2 FAIL 1 = 판정 경계 버그 | 93 · 1 · 4 |
| `run2-rejudged` | run2 로그 사본을 고친 판정으로 다시 판정 | 94 · 0 · 4 |
| `run3-limit20-copy` | 저장소 밖 사본에서 코드·상수를 모두 20초로 바꿔 돌림 | 94 · 0 · 4 |
| `run4-final` | **최종 결과.** 커밋 `67b3750` 트리 (`run4-final.commit`) | 94 · 0 · 4 |

run1 과 run4 의 코드 해시는 `db1799f6f1e4` 로 같다. 단말 코드(control·contract)는 그대로라는 뜻이다.

88·0·6 에서 94·0·4 로 바뀐 내역은 아래가 전부다. 값이 나빠지거나 좋아진 칸은 없다.

| S | 바뀐 것 | PASS | 관찰 |
|---|---|---|---|
| S8 | 참여자 상태 줄 관찰을 뺌 (경고만 확인) | | −1 |
| S9 | 도착 순서를 관찰에서 판정으로 | +1 | −1 |
| S10 | 「감지 뒤 mic 닫힘」 판정 5줄 추가 | +5 | |
| S11 | 「10초 이상」 합격선을 뺌 | −1 | |
| 공통 | 무음 한도 상수 = 코드 값 판정 1줄 | +1 | |

판정 경계 버그의 원인: `4.108 - 2.108` 은 `1.9999999999999996` 이다. 그래서 T+2 와 같은 ms 에 찍힌 줄이 칸 `t >= 2` 밖으로 밀렸다. 제품 줄은 로그에 제때 있었다(`run2-final/ssafy-02.log:18`). 11/03 코드부터 있던 버그이고 T0 값에 따라 가끔 난다[^round].

무음 한도는 상수 한 곳으로 모았다[^limit]. -168 머지 뒤 `plan.py:30` 을 20.0 으로 바꾸면 S4 뒤 시각표와 판정이 따라온다. run3 에서 확인했다: 무음 반납 20.030초, PASS 94. 상수를 안 고치면 공통 판정 줄이 FAIL 해 원인을 바로 보인다.

그 말을 도구 테스트로도 확인하니 처음에는 틀렸다. S9 테스트가 T=45 를 박아 두어 한도 20에서 3개가 fail 했다. T 를 시각표에서 읽게 고쳤다(`e9fecfa`). 지금은 한도 10, 코드·상수 20, 코드 20·상수 10 세 조합에서 20 passed 다. 67b3750 뒤로 바뀐 것은 이 테스트 파일뿐이라 `run4-final` 값은 그대로 유효하다.

## S1~S11 표

- 줄 번호는 커밋 `67b3750` 의 `backend/control/` 기준이다. -168 이 머지되면 `floor_link.py` 등의 줄이 움직인다.
- 이번 결과는 `run4-final`. 조작 T 는 `plan.py`, 판정은 `judge.py` 에서 옮겼다. T 는 세션 시작 알림(T0)부터 잰 초다.
- 진행 순서는 S 번호와 다르다: S1·S2·S3·S4·S5·S9·S6·S7·S11·S10·S8 (`plan.py:19`).
- 「11/05」 칸의 `:줄` 은 `2026-11-05-오프라인-실기기-시험.md` 의 줄이다. 그 시험의 코드는 develop `d936e3f` 다. 겹치는 곳만 메모했다.

| S | 조작 순서 | 기대 결과 (지금 develop) | 판정 기준 | 근거 코드 줄 | 이번 결과 | 11/05 메모 |
|---|---|---|---|---|---|---|
| S1 세션 시작 | 진행자가 참여자 둘의 online 을 봄 → 2초 → `/screen start` = T0 | 세 단말에 `session_start`, 세션 ID 같음 | 각 단말 T0 ±0.01초에 줄. ID 일치 | `node.py:370-371` `floor.py:178-180` `node.py:270-277` | PASS 4. T0 벽시계 차 1ms | 세션 시작은 가짜 B 진행자가 넣음 (:17) |
| S2 요청·승인 | T+2 ko 말 → T+3 ko 버튼 → T+5 `/screen grant ko` | 발언권 없는 말은 안 나감. 버튼 → 바로 요청 중. 대기열에 들어감. 승인 → 발언 중 | 칸마다 상태 줄 하나 | `fake_b.py:142-143` `floor_link.py:283-285` `node.py:316-324` `floor.py:212-213` `floor.py:230-232` `floor_link.py:274-275` | PASS 5 | 요청은 MQTT 를 직접 넣어 버튼 길은 안 겹침 (:23). 승인 → 마이크 열림 11회 (:73) |
| S3 정확히 한 번 | T+7·T+8 ko 말 | 다른 단말 1번, 자기 단말 0번. 언어가 다르면 번역 표시 | 재생 줄 수. `mqtt_pub` 2 = 받은 단말의 같은 utt `mqtt_recv` 1 | `receive_filter.py:256-260` `mqtt_log.py:35-48` `fake_b.py:53-55` | PASS 4 | 번역 표시 세 회차 (:53). 재생 횟수 판정은 없음 |
| S4 반납·무음 | T+10 ko 버튼 → T+12 en 버튼 → T+14 승인 → T+16 en 말 → T+29 en 말 | 버튼 = 본인 반납. 마지막 말 뒤 **10.0초**에 `floor_release timeout`. 반납 뒤 말은 안 나감 | 같은 로그 안 간격 9.5~11.0초 (`plan.py:30-31`) | `floor_link.py:289-291` `floor.py:224-227` `fake_b.py:166-174` `device_link.py:24` `node.py:437-440` | PASS 8. **10.008초** | 10초 무음 반납 세 회차 (:53), 11회 (:73). 말하는 중 반납 위험 (:96). 반납 뒤 **도착한** 문장 전송(:54, `device_link.py:26`)은 이 칸이 재지 않음 |
| S5 끼어들기 | T+31 ko 버튼 → T+33 승인 → T+35 ko 말 → T+37 진행자 버튼 → T+39 ko 말 → T+40 진행자 말 → T+42 `/screen toggle` | ko 즉시 회수(barge_in), 진행자 발언. 회수된 단말 말고 재생 멈춤. 회수 뒤 ko 말 안 나감. toggle = 반납 | 상태 줄과 재생 횟수 | `floor.py:287-289` `device_link.py:90-92` `device_link.py:26` `floor.py:238-239` `floor.py:284-286` | PASS 11 | 진행자 글 전달만 겹침 (:47-51). 끼어들기는 안 함 |
| S6 강제 종료 회수 | T+54 `/screen grant ko` → T+56 ko SIGKILL | Will Delay 5초 뒤 offline, 회수(disconnect) | 죽인 뒤 offline 4.0~8.0초 (`plan.py:32`, T0 기준) | `presence.py:17` `presence.py:46` `floor.py:187-193` | PASS 6. 약 **5.1초** | 없음 |
| S7 재접속 | T+64 en 버튼 → T+66 승인 → T+68 en 말 → T+70 반납 → T+73 ko 다시 켬 → T+77 버튼 → T+79 승인 → T+81 ko 말 → T+83 반납 | 꺼진 동안 말은 ko 에 안 옴. 켜면 구독·resync. 버린 발화 없음. 다시 요청·승인됨 | 상태 줄과 재생 횟수 | `node.py:541` `floor.py:199-201` | PASS 8 | 4호기 핫스팟에서 발언 중 presence 재접속 (:83) |
| S8 진행자 둘 경고 | T+146 en 쪽에서 `ssafy-99` 진행자 켬 → T+152 끔 → T+155 `/screen end` | 진행자 1명 고정 결정. **경고만 확인** | 두 진행자에 경고 줄. 끄면 풀림 | `device_info.py:154-160` | PASS 3. 경고 T+146.09 · 풀림 T+152.00 | 가짜 진행자 이름이 `ssafy-04` 였고 실제 4호기와 겹침 (:17, :53). 이번에 `ssafy-99` 로 바꿈 |
| S9 동시 요청 | T+45 ko·en 버튼 동시 → T+48 `/screen grant en` → T+50 en 말 → T+52 en 버튼 | **도착 순서 대기.** 자동 승인 없음. 승인 대상은 진행자가 고름. 남은 쪽은 요청 중 유지 | 대기열 맨 앞 = 먼저 온 쪽. 깜빡임은 관찰 | `floor.py:62` `floor.py:212` `floor.py:263` `floor_link.py:247` | PASS 11 · 관찰 2. 대기열 ssafy-03,ssafy-02 (0ms 차). 깜빡임: 늦은 ssafy-02 `요청 중 → 대기 → 요청 중`, ssafy-03 `요청 중` | 없음 |
| S10 진행자 끊김 | T+124 ko 버튼 → T+126 승인 → T+128 진행자 SIGKILL → T+130 ko 말 → T+136 ko 말 → T+137 ko 버튼 → T+139 진행자 다시 켬 → T+143 `/screen start` | **감지 뒤 mic 닫힘.** 감지 전 말은 en 에 나감. 끊긴 동안 버튼 무시. 다시 켜면 세션 대기 → 새 세션 ID | ko 의 `나: 연결 끊김` 줄 앞 말은 `보냄`, 뒤 말은 `못 보냄`. offline 4.0~8.0초 | `floor_link.py:259-262` `floor_link.py:268-269` `node.py:517` `device_link.py:95-97` `node.py:316-319` `node.py:501-503` | PASS 18. T+130 보냄 → T+133.10 연결 끊김 → T+136 못 보냄. offline 약 5.1초 | 없음 |
| S11 멈춤 감지 | T+86 en 버튼 → T+88 승인 → T+90 en 말 → T+91 SIGSTOP → T+122 SIGCONT | 브로커가 끊고 Will 뒤 offline, 회수. 다시 움직이면 재접속 | **시간은 합격선 없음, 관찰만.** 멈춘 동안 offline·회수, 뒤에 재접속·online 만 판정 | `presence.py:18` `settings.py:20` | PASS 4 · 관찰 2. **19.1초.** 버린 줄 없음 | 1호기 브로커 `max_keepalive 10` (:84). `local.py` 와 같은 값 |

공통 판정 12줄(시각표 끝까지, Traceback 없음, JSON 줄, 화면 명령 거부 없음, 코드 해시, 무음 한도)도 모두 PASS 다.

S11 관찰값 (문서 10.7~16.7초 `settings.py:20`, 지시문의 11/03 노트북 19~20초, 식 15.5초):

| 실행 | stop → offline | stop → 브로커 `exceeded timeout` |
|---|---|---|
| run1 | 19.8초 | 약 14초 |
| run2 | 20.1초 | 약 14초 |
| run3 | 16.0초 | 약 10초 |
| run4 | 19.1초 | 약 13초 |

브로커 시각은 초 단위라 오른쪽 칸은 1초 오차가 있다. offline 은 어느 실행이든 브로커 timeout 약 5초 뒤에 왔다. 흔들림은 브로커가 timeout 을 판정하는 때에서 온다.

## 지시와 다르게 한 것

- `scripts/check.sh` 는 저장소에 없다. `.claude/skills/e111-workflow/scripts/check.sh` 를 썼다.
- S10: 지시는 「적는다」였다. 기존 시각표는 진행자가 죽을 때 발언자가 없어서 그 문장의 근거 로그가 없었다. 그래서 시각표에 4줄, 판정에 5줄을 넣었다. 결정 기록: `decisions/2026-11-06-floor-scenario-s10-speaker.md`.
- 지시에 없던 수정 둘: 판정 경계 버그 고침, 무음 한도 상수와 코드 값을 비교하는 판정 1줄. 결정 기록: `decisions/2026-11-06-floor-scenario-silence-constant.md`.
- 실행을 네 번 했다. 지시는 한 번이다. 최종 값은 `run4-final` 이다.
- 도구 주석의 옛 코드 줄 번호를 지금 코드에 맞췄다. 인용 줄을 스크립트로 뽑아 하나씩 대조했다.
- MR 지시(`MR.md`)가 중간에 와서 커밋 뒤 develop `6cc7930`(프론트엔드 -180 만 추가) 위로 한 번 더 리베이스했다. `backend/` 변경은 없었다.
- MR 제목: `MR.md` 명령에 없던 `--title` 을 붙였다. 기본값인 Jira 제목은 「Pi 3대에서」라서 이 MR 내용과 다르다. 제목은 「발언권 시나리오 S1~S11 무인 실행·판정 도구 (노트북 baseline)」다.

제 실수 하나: 대기 루프의 `pgrep -f` 가 자기 부모 셸에 걸려 끝나지 않았다. 그래서 최종 실행이 약 28분 늦었다. 결과에는 영향이 없다.

## 확인하지 않은 것

- Pi 실행. 지시대로 하지 않았다. Wi-Fi·핫스팟에서 S9 의 "동시"와 시각표 간격이 맞는지는 모른다.
- 진짜 B. 도구는 가짜 B 로 돈다. S10 의 mic 닫힘은 `fake_b.py:105-107` 기준이다. `device/` 의 MicClose 처리는 재지 않았다. 실물 버튼 길도 재지 않았다.
- -168 의 나머지 수정(반납 후 재개방, 접속 전 조작, 늦은 발화)과 함께 돌린 결과. run3 은 무음 한도 값만 바꿨다. -168 머지 뒤 다시 돌려야 한다.
- run3 은 판정 경계 수정 전 사본으로 돌았다. 그 실행에서는 경계 버그가 나지 않았다.
- 브로커 timeout 이 식(10.5초)보다 늦는 이유. `broker.log` 로 차이만 보았다. mosquitto 내부 주기는 보지 않았다.
- 11/03 값(88·0·6, 19~20초)은 지시문의 숫자다. 11/03 원본은 없어서 대조하지 않았다.
- 문서 10.7~16.7초와 D-xx 결정 원문. 저장소에 없다. 코드 주석(`settings.py:20`, `device_link.py:26`)에서 옮겼다.
- 전체 테스트의 경고 4개. `device/tests/test_gpio_led.py`, `test_screen_ws.py` 에서 나온 thread exception 경고다. 이 스토리 범위 밖이라 원인을 보지 않았다.
- 무음 한도 20초가 Pi 에서 충분한지. 측정하지 않았다.
- CI 의 skipped 17 의 이유. CI 는 `-q` 라 사유를 찍지 않는다. 그 잡의 로그에 mosquitto 가 나오지 않는다. 브로커 테스트는 로컬에서 skipped 0 으로 돌았다. 전체 수 차이(1181 vs 1154)는 CI 가 `eval/asr/test_metrics.py`, `infra/monitoring` 을 함께 돌리기 때문이다 (`.gitlab-ci.yml:41`).
- Jira: 쓰지 않았다. 상태는 이미 In Progress 다(읽기로 확인). merge 도 하지 않았다.

[^round]: `backend/tools/floor_scenario/judge.py:53-55` (`67b3750`). 로그 시각이 ms 까지라 T 도 ms 로 반올림한다.
    ```python
    # 로그 시각은 ms 까지다. 반올림하지 않으면 4.108 - 2.108 이 2 보다 작아져 T 와 같은 ms 의 줄이 칸 밖으로 밀린다
    self.lines = [Line(w, float(m), tag, text, round(float(m) - self.t0, 3) if self.t0 is not None else None)
                  for w, m, tag, text in raw]
    ```

[^limit]: `backend/tools/floor_scenario/plan.py:30`, `:134-136` (`67b3750`). 표는 10초 기준으로 적고 S4 뒤 줄을 민다.
    ```python
    SILENCE_LIMIT = 10.0  # 초. 지금 develop 의 무음 한도(device_link.py:24). -168 이 20 으로 바꾸면 여기만 고친다

    def schedule(limit):
        """무음 한도가 limit 일 때의 시각표. 무음 반납을 기다리는 동안 다음 조작이 오지 않게 S4 뒤 줄을 민다."""
        return tuple(replace(s, t=s.t + limit - TABLE_LIMIT) if s.t > QUIET_FROM else s for s in TABLE)
    ```

MR: https://lab.ssafy.com/s15-final/S15P31E111/-/merge_requests/88
DONE
