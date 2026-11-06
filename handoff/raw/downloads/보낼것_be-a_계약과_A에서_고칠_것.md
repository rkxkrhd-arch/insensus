> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 계약과 A 에서 고칠 것 — 참여자 버튼 사건 하나

```
쓴 사람   이정범 (be-b)        받는 사람  김상해 (be-a)
쓴 날     2026-11-05
무엇      contract/events.py:44~46 의 「남은 둘」 중 **버튼 Event** 하나입니다
어떻게 확인했나  제 워크트리에서만 넣어 보고 단말 둘로 한 바퀴 돌렸습니다.  저장소에는 안 올렸습니다
```

## 0. 한눈에

**사건 하나와 분기 하나입니다. 판정 규칙은 새로 안 만듭니다.**

| 어디 | 무엇 | 양 |
| --- | --- | --- |
| `contract/events.py` | 사건 하나 (`ScreenButton`) | 클래스 하나 |
| `contract/events.py` | `ToControl` 묶음에 더하기 | 한 줄 |
| `contract/events.py` | 주석 두 자리 (`not_moderator`) | 문장 둘 |
| `control/node.py` | `SCREEN` 묶음에 더하기 | 한 줄 |
| `control/node.py` | `on_screen` 에 참여자 가지 + 함수 하나 | 20줄쯤 |
| `contract/tests/test_events.py` | `SAMPLES` 표에 견본 하나 | 한 줄 |

**정해 주셔야 하는 것은 둘입니다** (3절). 나머지는 모양만 따릅니다.

---

## 1. 왜 필요한가

참여자 화면에 발언 신청 버튼이 올라왔는데(fe, 11/05) **눌러도 진행자 대기열에 안 뜹니다.**
제 서버가 한 줄 적고 돌아서기 때문입니다 — A 로 넘길 사건이 없습니다.

**물리 버튼도 같은 자리에서 막혀 있습니다.** 지금은 `--gpio` 로 켜면 누름이 `fake_b` 의
`/btn` 과 같은 길로 들어갑니다. 진짜 B 로 띄우면 붙을 곳이 없습니다.

그리고 계약이 지금은 **막는 쪽**으로 적혀 있습니다.

```
RejectReason.NOT_MODERATOR   「참여자 단말에 왔다」
CommandResult 설명           「참여자 단말에 온 화면 조작도 not_moderator 로 돌려준다」
```

## 2. 넣어 본 것

### `contract/events.py` — 사건 하나

`ScreenToggle` 바로 뒤에 두었습니다. 이름은 제가 임시로 붙인 것이고,
앞서 드린 글에서는 `ButtonPressed` 로 적었습니다 — **이름은 정해 주시는 대로 따릅니다.**

```python
@dataclass(frozen=True)
class ScreenButton:
    """참여자가 화면에서 발언 버튼을 한 번 눌렀다. B → A.

    물리 버튼(아케이드 버튼)과 **같은 뜻**이다. 누름 한 번이 요청인지 취소인지 반납인지는
    A 가 지금 상태로 정한다 (floor_link.button() 이 이미 그렇게 가른다).
    진행자의 ScreenToggle 과 짝이다 - 진행자는 토글, 참여자는 이것.
    """

    # 화면이 누를 때 본 FloorView.turn. **없이 와도 받는다** (지금 화면 앱이 안 싣는다).
    # 실으면 A 가 늦게 온 누름을 stale_turn 으로 거른다.
    turn: int | None = None
```

```diff
 ToControl = (  # B → A
     …
     | ScreenToggle
+    | ScreenButton
 )
```

### `control/node.py` — 묶음과 분기

```diff
-SCREEN = (ScreenGrant, ScreenRevoke, ScreenSessionStart, ScreenSessionEnd, ScreenToggle)
+SCREEN = (ScreenGrant, ScreenRevoke, ScreenSessionStart, ScreenSessionEnd, ScreenToggle,
+          ScreenButton)
```

```diff
 def on_screen(node, client, link, event):
     mod = node.moderator
     if mod is None:
-        err(f"버림: 참여자 단말의 화면 조작 {event!r}")
-        reason = RejectReason.NOT_MODERATOR
+        # 참여자 단말도 **발언 버튼 하나는** 받는다. 나머지는 전과 같이 not_moderator 다
+        if isinstance(event, ScreenButton):
+            reason = press_from_screen(node, client, event)
+        else:
+            err(f"버림: 참여자 단말의 화면 조작 {event!r}")
+            reason = RejectReason.NOT_MODERATOR
     else:
         …
```

```python
def press_from_screen(node, client, event):
    """참여자 화면의 발언 버튼 한 번. 물리 버튼(/btn)과 **같은 길**로 보낸다.

    판정 규칙을 새로 만들지 않는다 - run_command 의 참여자 가지와 같은 세 줄이다.
    """
    view = node.view
    if node.link_down or view.status == DeviceStatus.DISCONNECTED:
        return RejectReason.DISCONNECTED
    if view.session_id is None:
        return RejectReason.NO_SESSION
    if event.turn is not None and event.turn != view.turn:
        return RejectReason.STALE_TURN  # 늦게 온 누름. 손가락 밑에서 판이 바뀌었다
    cmd = view.button()          # ← IDLE→요청 · REQUESTING→취소 · SPEAKING→반납
    if cmd is None:
        err(f"버튼 무시 (나: {STATUS_KO[view.status]})")
        return RejectReason.NO_SESSION
    type_, turn, reason = cmd
    msg = cmd_message(node.name, type_, turn, reason)
    client.publish(CMD_FMT.format(node.name), json.dumps(msg, ensure_ascii=False), qos=1)
    err(f"보냄: {type_} (화면 버튼)")
    return None
```

**`LocalFloor.button()` 은 한 글자도 안 건드렸습니다.** 가르는 일은 전부 거기서 합니다.

### 계약 문구 둘

위 1절의 두 문장이 「참여자 단말의 화면 조작은 전부 거부」로 읽힙니다.
**이 사건만 예외로 적을지, 문장 자체를 고칠지** 정해 주시면 그대로 따릅니다.

## 3. 정해 주셔야 하는 것 둘

```
① 사건 이름          ScreenButton 인가 ButtonPressed 인가.
                   물리 버튼도 같이 쓸 사건이면 ScreenButton 은 좁은 이름입니다

② turn 을 싣는가      앞서 드린 제안은 필드 없는 사건이었습니다.
                   돌려 보니 **늦게 온 누름을 가릴 값**이 있으면 좋겠다고 봅니다
                   (ScreenToggle 이 turn 을 싣는 것과 같은 이유).
                   지금 화면 앱이 안 실어서 제 판은 선택(None 허용)으로 두었습니다.
                   필수로 하면 화면 쪽에 한 줄 더 부탁드려야 합니다
```

## 4. 돌려 본 결과

단말 둘(`ssafy-01` 진행자 · `ssafy-02` 참여자)을 띄우고 **화면에 그려진 버튼만** 눌렀습니다.

```
참여자 신청    대기열 [{ssafy-02, waitingSec 0}]  · 참여자 requesting · 거부 없음
진행자 승인    발언자 {ssafy-02, participant}     · 참여자 speaking
참여자 종료    발언자 null                         · 참여자 idle
```

### 화면 앱은 안 고쳐도 됩니다

화면은 제 상태에 맞는 이름 하나만 보냅니다(요청 중이면 `floor.cancel`). 그래서 **셋을 한
사건으로 받아도 뜻이 안 섞입니다** — 지금 빌드 그대로 한 바퀴가 돌았습니다.
이름을 하나로 줄이는 것은 그다음 정리입니다.

### 막혔던 자리 둘 — 둘 다 바로 보였습니다

사건 하나를 더하면 **지나야 하는 문이 셋**입니다. 둘만 넣고 돌렸더니 차례로 멈췄습니다.

```
TypeError: B → A 사건이 아님: ScreenButton(turn=None)     ← ToControl 에 없을 때
아직 안 받는 사건: ScreenButton                            ← SCREEN 묶음에 없을 때
```

**조용히 안 틀리고 바로 보이는 자리라** 찾는 데 오래 안 걸렸습니다.

## 5. 시험

```
contract/tests/test_events.py   2건   SAMPLES 표에 견본이 없습니다  → 상해님 자리
device/tests/test_screen_ws.py  3건   「못 옮기는 명령」 목록       → 제가 고칩니다
```

나머지 **1127건은 그대로 통과했습니다.**

⚠️ 한 번은 `control/tests/test_node_broker.py` 가 넷 깨졌는데, **제 시험 단말이 같은
브로커에 떠 있어서**였습니다. 내리고 다시 돌리니 13건 전부 통과했습니다 — 이 변경과
무관합니다.

## 6. 제가 확인하지 않은 것

```
⚠️ 물리 버튼으로 같은 사건을 올릴 때    화면 쪽만 돌려 봤습니다.  기기에 꽂아서는 안 봤습니다
⚠️ 물리 버튼과 화면 버튼이 거의 같은 때 눌리는 경우
⚠️ 참여자에게 거부를 돌려주는 길        앞서 드린 글의 1절 그대로입니다.
                                  지금 판은 CommandResult 를 **그 단말 제 화면에만** 돌려줍니다
⚠️ 여러 참여자가 동시에 신청하는 회차    단말 둘로만 봤습니다
```
