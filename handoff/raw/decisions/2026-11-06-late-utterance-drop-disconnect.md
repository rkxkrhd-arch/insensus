> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 끊김으로 회수된 발언의 늦은 문장 → 버린다 (끼어들기와 같이)

| 스토리·커밋·MR | S15P31E111-168 · `24c83a1` · [!87](https://lab.ssafy.com/s15-final/S15P31E111/-/merge_requests/87) |
| 누가 정했나 | 상해 (Jira -168 표, 지시문 evidence/2026-11-06-s168/DIRECTIVE.md) |

## 상황
끊긴 단말이 QoS 1 로 들고 있던 문장이 재접속 뒤에 왔다. 받는 단말은 지난 말을 재생했다.
이 결정은 [10/28](2026-10-28-late-utterance-barge-in-only.md)·[10/29](2026-10-29-늦은-발화는-끼어들기-barge-in-로-끝난-발언만-버린다-본인-반납.md) 결정(끼어들기만 버린다)을 끊김 회수에 한해 뒤집는다.

## 고른 것
`known[1] == DISCONNECT` 면 DROP. 로그 사유는 `disconnect`. 본인 반납·시간 초과·진행자 회수는 그대로 재생한다.

## 버린 것
- 그대로 재생: 지난 말이 재접속 때 나온다. 대조 판에서 두 단말이 1번씩 재생했다.
- 사유를 `barge_in` 으로 합침: 로그에서 못 가른다.

## 근거
- 고친 판: `evidence/verify-e111/20261106-105958/` ssafy-02.log `연결 없음 #2` → ssafy-03.log 11:01:35.147 `버림: disconnect`. 재생 0번.
- 대조 판(이 항목만 끔): `evidence/verify-e111/20261106-110210/` ssafy-03.log 11:02:53.183 `[ssafy-02] 늦은 문장 2`. 재생 ssafy-01 1번, ssafy-03 1번.
- 옛 SRS 표 "끼어들기 회수면 버리고, 다른 종료면 재생 (F-07-R13)" (`ee2224e:docs/01-requirements/srs.md:993`). 지금 문구는 확인하지 않았다.

## 다시 볼 조건
- 받는 단말도 같이 끊겨 회수 알림을 못 받으면 아직 재생된다 (`evidence/2026-11-06-s168/edge-cases.txt` [B]). 현장에서 보이면 resync 에 끝난 이유를 싣는 안을 본다.
- 끊김 직전 문장이 꼭 들려야 한다는 피드백이 오면.
- 멘토 질문 2번(재접속 뒤 온 QoS 1 문장, `reports/2026-11-06/src/mentoring.tex:132`)의 답이 다르면.
