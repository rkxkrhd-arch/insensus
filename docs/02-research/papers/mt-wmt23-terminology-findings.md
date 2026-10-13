# Findings of the WMT 2023 Shared Task on Machine Translation with Terminologies
- 저자/연도/게재처: Kirill Semenov, Vilém Zouhar, Tom Kocmi, Dongdong Zhang, Wangchunshu Zhou, Yuchen Eleanor Jiang / 2023 / Proceedings of WMT 2023 (Eighth Conference on Machine Translation), pp.663–671
- 링크: (verified) https://aclanthology.org/2023.wmt-1.54/ , 데이터: https://github.com/wmt-terminology-task/data-2023
- 우선순위: 필독
- 관련 트랙: MT / 용어집 / 평가

## 한 줄 요약
문장 단위 용어 사전을 주는 번역 공유과제다. **Base / Proper(진짜 용어) / Random(아무 구절)** 3모드로 "용어집 효과인가, 정답 누출 효과인가"를 분리했다. 용어 성공률과 **용어 일관성** 지표 정의를 그대로 가져다 쓸 수 있다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 용어를 주면 번역이 좋아지는데, 그것이 용어 덕분인지 정답(reference) 일부가 새어 들어간 덕분인지 구분되지 않는다.
- **방법**
  - 언어쌍: Zh→En(웹소설, 고유명사 위주), En→Cs(NLP 논문 초록), De→En(의학 초록). 문장당 용어 수는 약 1.1 / 3.8 / 3.6이다.
  - 용어 정렬 구축: GPT-4 few-shot으로 추출한 뒤 언어학자가 검수했다(Cs-En에서 약 8% 수정).
  - 3모드: Base(사전 없음), Proper(진짜 용어), Random(정렬은 맞지만 용어가 아닌 무작위 구절)
  - 지표
    - 일반 품질: chrF(sacreBLEU 기본값), COMET(wmt22-comet-da)
    - **Term Success Rate**: 출력에서 사전의 목표 용어를 **fuzzy 90% 임계값**으로 찾은 비율(0~1). 정규식 정확일치는 표기 변이에 민감해서 쓰지 않았다.
    - **Term Consistency**: 원문-출력 단어 정렬로 각 용어의 번역을 뽑는다. 그 용어가 문서에서 처음 번역된 형태를 pseudo-reference로 삼아 F1(0~1)을 계산한다(Semenov & Bojar 2022 방식).
- **결과**
  - 7개 팀, 21개 제출. 접근법은 추론 시 주입(LLM 프롬프트, 2-shot 힌트 + 정렬 기반 패널티)과 약지도 학습(인라인 주석)으로 나뉜다.
  - chrF와 COMET이 1위를 다르게 뽑았다. COMET은 3개 방향 모두에서 UEDIN의 LLM 시스템을 1위로 뽑았다(De→En 0.813, En→Cs 0.869, Zh→En 0.757).
  - 대부분 시스템의 용어 정답률은 **60~70%** 수준이다.
  - Base→Proper 개선 폭은 시스템별로 **0~10 chrF**다.
  - 핵심 결론: 용어를 주면 품질이 오르지만, **같은 양의 무작위 정답 구절을 줘도 비슷하게 오른다**. 저자들은 용어 중심이 아닌 지표의 한계일 수 있다고 해석한다.
  - 같은 문서 안에서 같은 용어가 다르게 번역되는 사례(Krankheit→disease/condition)를 예로 들어 일관성 지표의 필요성을 보였다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **용어집 평가 지표를 이 논문 정의로 고정한다**: Term Success Rate(fuzzy 90%, Python `rapidfuzz`로 구현)와 Term Consistency(세션 단위 같은 고유명사 번역 일치율). 한국어 목표어는 조사가 붙으므로 매칭 전에 **조사 제거 또는 부분 문자열 fuzzy 매칭**이 필요하다.
2. **3모드 실험 설계를 차용한다**: 우리도 (a) 용어집 없음, (b) 실제 용어집, (c) 무작위 구절 주입 3조건을 돌린다. 그래야 "용어집 프롬프트가 효과 있다"는 주장이 정답 누출이 아님을 보일 수 있다. 발표에서 멘토 질문에 대비하는 근거가 된다.
3. **chrF와 COMET을 함께 보고한다**: 둘의 순위가 갈릴 수 있으므로 지표 하나로 결론 내리지 않는다.
4. **세션 일관성 테스트셋**: 실시간 통역은 같은 인명/회사명이 반복되는 "문서"에 가깝다. 같은 고유명사가 5회 이상 등장하는 다문장 스크립트를 만들어 Consistency를 측정한다.

## 같이 볼 것
- mt-dinu2019-terminology-constraints.md, mt-moslem2023-adaptive-mt-llm.md, eval-chrf.md, eval-comet.md
