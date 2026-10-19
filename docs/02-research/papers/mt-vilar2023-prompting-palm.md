# Prompting PaLM for Translation: Assessing Strategies and Performance
- 저자/연도/게재처: David Vilar, Markus Freitag, Colin Cherry, Jiaming Luo, Viresh Ratnakar, George Foster (Google) / 2023 / ACL 2023
- 링크: (verified) https://arxiv.org/abs/2211.09102 , ACL Anthology: https://aclanthology.org/2023.acl-long.859/
- 우선순위: 권장
- 관련 트랙: MT / 프롬프트 / 평가

## 한 줄 요약
LLM 번역 프롬프팅을 처음 체계적으로 연구한 논문이다. 결론은 **few-shot 예문은 "가까운 것"보다 "품질 좋은 것"이 중요하고**, LLM 번역의 유창성은 SOTA급이지만 **누락(omission) 같은 정확성 오류가 많다**는 것이다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: PaLM(540B)의 번역 능력이 과연 어느 정도인지, 그리고 예문 선택을 어떻게 해야 하는지 알고 싶다.
- **방법**: Fr/De/Zh↔En에서 예문 풀(WMT-full, WMT-dev, 고품질 풀)과 선택 전략(random, kNN)을 비교한다. 최신 WMT 테스트셋, BLEU 대신 BLEURT, 전문가 MQM 평가를 사용한다.
- **결과**
  - 같은 5-shot이어도 무작위 예문 세트가 다르면 1000문장 중 516문장에서 BLEURT가 1점 넘게 달라진다. **프롬프트 선택이 품질에 큰 영향**을 준다.
  - 예문 **품질**이 도메인 일치나 어휘 근접성보다 중요하다.
  - 특화 SOTA 시스템이 최고 PaLM보다 BLEURT 1~3점 앞선다. Google Translate와의 차이는 Zh→En(1.8)을 빼면 1점 미만이고, Fr→En은 동등하다.
  - 영어로 번역할 때 상대 성능이 더 좋다. SOTA 대비 하락은 De/Zh/Fr→En이 1.0/2.3/0.0, 역방향이 2.1/2.5/0.6이다.
  - MQM 기준으로 유창성은 SOTA와 비슷하지만 정확성이 낮다. 그 격차의 대부분이 **Major Accuracy/Omission(누락)** 오류다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **오류 분석 항목에 "누락"을 1순위로 둔다**: 소형 LLM은 문장 일부를 빠뜨리는 경향이 더 클 수 있다. 사람 평가 체크리스트에 누락/추가/고유명사 오역/문법 4항목을 둔다.
2. **프롬프트 고정과 재현성**: 프롬프트나 예문이 조금만 바뀌어도 결과가 크게 흔들린다. 따라서 실험마다 프롬프트 문자열 전체를 버전 관리하고, 결과표에 프롬프트 ID를 붙인다.
3. **방향별 품질 차이 예상**: 한→영(영어로 번역)이 영→한보다 쉬울 가능성이 높다. 평가를 방향별로 분리해 보고한다.
4. 예문(few-shot)을 넣는다면 "가까운 예문"보다 **검증된 고품질 1~2개**를 고정해서 쓴다. 다만 지연 예산상 기본은 zero-shot으로 둔다(mt-moslem2023 참고).

## 같이 볼 것
- mt-translategemma.md, mt-moslem2023-adaptive-mt-llm.md, eval-kocmi2021-to-ship.md
