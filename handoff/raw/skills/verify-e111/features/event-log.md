> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# MQTT 사건 로그 (!50 이후)

단말을 `--log` 로 띄우면 표준 출력에 계측 로그가 JSON 한 줄씩 섞여 나온다. 보낸 발화마다 보낸 단말에 `mqtt_pub` 한 줄, 받은 발화마다 받은 단말에 `mqtt_recv`(재생) 또는 `mqtt_drop`(버림) 한 줄. 같은 발화는 `utt`(세션/발언/발신/발화 번호)와 `extra.msg_id` 로 이어진다.

## Sub-features

- `el-pub` 보낸 단말에 `"stage":"mqtt_pub"` (`extra.rc` 0 = 보냄).
- `el-recv` 받은 단말마다 `"stage":"mqtt_recv"`, 보낸 줄과 `utt` 가 같다.
- `el-none-without-flag` `--log` 가 없으면 JSON 줄이 없다.
- `el-count-unaffected` JSON 줄이 섞여도 `count` 숫자는 같다.

## How to get to it (user POV)

- 단말 프로그램을 `--log` 로 켠다(단말에서는 systemd → journald → 로그 운반기 → EC2 Loki 로 간다).

## Driving it with rig.py

Preconditions:

- !50(-55) 판. `RUN=$($R up --repo <-55 체크아웃> --node-args=--log | tail -1)` (`=` 로 붙인다. 값이 `--` 로 시작해서 띄어 쓰면 rig 가 거부한다).

- **발화 하나.** `floor-and-delivery.md` 를 그대로 돈다.
- **보낸 줄.** `$R wait --run $RUN ssafy-02 '"stage": ?"mqtt_pub"' --since 2000`.
- **받은 줄.** `$R wait --run $RUN ssafy-01 '"stage": ?"mqtt_recv"' --since 2000`, ssafy-03 도 같다.
- **증거.** 로그의 `out| {` 줄을 JSON 으로 읽어 단말·stage 별로 센다. 보낸 발화 수 = 다른 단말들의 `mqtt_recv` 수의 합(그 시각에 살아 있던 단말만). JSON 으로 안 읽히는 `{` 줄이 0.

10/29 확인(RUN 20261029-102913): 전체 순서 35단계 통과, `mqtt_pub` 3 · `mqtt_recv` 5 · JSON 아닌 줄 0, `count` 그대로.

## Gotchas

- 다른 판(develop, !47·!48·!49)에 `--log` 를 주면 단말이 `unrecognized arguments: --log` 로 바로 끝난다(종료 코드 2). `up` 이 실패하고 스스로 정리한다.
- 사용자 길로는 `mqtt_drop` 이 나오지 않는다(모양 틀림·중복·자기 발화가 생기지 않음). 단위 시험 몫.
