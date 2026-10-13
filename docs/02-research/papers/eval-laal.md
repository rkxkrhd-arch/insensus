# Over-Generation Cannot Be Rewarded: Length-Adaptive Average Lagging for Simultaneous Speech Translation
- 저자/연도/게재처: Sara Papi, Marco Gaido, Matteo Negri, Marco Turchi (FBK) / 2022 / AutoSimTrans 2022 Workshop (NAACL 2022 병설)
- 링크: (verified) https://aclanthology.org/2022.autosimtrans-1.2/ , arXiv: https://arxiv.org/abs/2206.05807
- 우선순위: 참고
- 관련 트랙: 평가 / 지연

## 한 줄 요약
AL은 **참조보다 긴 출력을 내는(과생성) 시스템의 지연을 실제보다 낮게** 평가한다. 이를 고치려고 참조 길이와 출력 길이 중 긴 쪽을 기준으로 삼는 **LAAL**을 제안했다. 이후 IWSLT 동시통역 평가에서 AL과 함께 보고되는 지표가 되었다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: SimulEval의 음성 AL은 조기 종료(과소생성) 문제를 고치려고 이상적 정책을 참조 길이로 정의했다. 그런데 그 결과 **과생성 시스템이 오히려 유리**해졌다. 최근 시스템들이 과생성 경향을 보여 실제로 문제가 된다.
- **방법**: 이상적 정책의 길이 항을 max(|Y|, |Y*|)로 바꾼 LAAL을 정의해, 과생성과 과소생성 모두에 공정하게 만든다.
- **결과**: 과생성 정도를 AWLD(평균 단어 길이 차, |Y|−|Y*|)로 측정했다(MuST-C en-es tst-COMMON, Table 1).
  - wait-k 모델: k=3 −5.57 → k=11 −0.74 (과소생성)
  - 전체 문장 모델 + test-time wait-k: 0.48~0.80 (과생성, k와 무관하게 일정)
  - CAAT: k=3 1.57 → k=11 0.18 (과생성, k가 커지면 감소)
  - 과생성이 소수 사례에 그치지 않는 현상임을 보였다. LAAL은 분모에 max(|Y*|, |Y|)를 쓴다.
- IWSLT 2024 Findings 표에 LAAL, AL, AP, DAL, ATD가 함께 보고된 것을 검색 결과로 확인했다(https://arxiv.org/abs/2411.05088).

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
- **LLM 번역기는 과생성 위험이 크다**("Here is the translation:" 같은 군더더기, 설명 추가). 이런 출력은 지연과 품질을 동시에 왜곡한다. 이 논문은 "길이가 다르면 지연 지표가 속는다"는 경고로 읽는다.
- 실무 조치
  1. 출력 길이 비율(|hyp| / |ref|, 문자 기준)을 모든 실험에서 함께 기록한다. 1.2를 넘으면 과생성 의심으로 표시한다.
  2. 프롬프트에 "Produce only the translation"(TranslateGemma 템플릿)을 넣고, 후처리로 접두 군더더기를 제거한다.
  3. 우리 주 KPI(발화 종료 → 번역 완료, 초 단위)는 실제 시간이라 이 편향에서 자유롭다. 다만 논문 지표와 비교할 일이 생기면 AL 대신 LAAL을 쓴다.

## 같이 볼 것
- eval-simuleval-average-lagging.md, mt-stacl-wait-k.md, mt-translategemma.md
