> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-28 LangGraph·DSPy → 도입 안 함

| 스토리·커밋·MR | S15P31E111-119 (Done, 코드 없음) · 증거 `evidence/2026-10-28-langgraph-dspy/` |
| 누가 정했나 | 상해 (조사 결과 보고 뒤) |

## 상황
파이프라인 오케스트레이션(LangGraph)과 프롬프트 자동 최적화(DSPy)를 단말이나 개발에 쓸지.

## 고른 것
둘 다 지금은 쓰지 않는다.

## 버린 것
- LangGraph 단말 도입: 순서가 고정된 파이프라인이고 발언권은 이미 순수 함수 상태 머신이다. 새 패키지 26개, 52MB.
- DSPy 단말 도입: 235MB, 새 패키지 48개, 기본 프롬프트가 v2 의 8.6배라 Gemma 128토큰 한도를 넘는다(첫 조각 1.3초 → 10.5초).
- DSPy 개발용: 붙는 것은 확인했지만, 검수된 평가 문장이 없다(임시 20개).

## 근거
`evidence/2026-10-28-langgraph-dspy/E111_LangGraph_DSPy_검토_1028.md`, 원형 `spike/out/*.out`

## 다시 볼 조건
사람이 검수한 평가 문장 50개 + 지시문 쓸 모델 결정 + "예시 없이 지시문만"으로 범위를 좁힐 때 DSPy 개발용만 다시.
