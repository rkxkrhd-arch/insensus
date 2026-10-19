# COMET: A Neural Framework for MT Evaluation
- 저자/연도/게재처: Ricardo Rei, Craig Stewart, Ana C. Farinha, Alon Lavie (Unbabel AI) / 2020 / EMNLP 2020
- 링크: (verified) https://aclanthology.org/2020.emnlp-main.213/ , arXiv: https://arxiv.org/abs/2009.09025 , 코드: https://github.com/Unbabel/COMET
- 우선순위: 필독
- 관련 트랙: 평가 / MT

## 한 줄 요약
다국어 사전학습 인코더(XLM-RoBERTa)에 **원문·번역·참조번역**을 함께 넣고, 사람 평가 점수(DA/HTER/MQM)를 예측하도록 학습한 신경망 지표다. 출시 당시 WMT19 Metrics에서 SOTA였고, 지금은 MT 평가의 사실상 기본 지표다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: BLEU와 METEOR 같은 어휘 일치 지표는 신경망 MT의 고품질 번역을 세그먼트 수준에서 구별하지 못하고, 사람 평가와의 상관도 약하다.
- **방법**
  - XLM-R 인코더로 원문(s), 번역(h), 참조(r)를 임베딩한 뒤 결합 특징을 만든다.
  - 두 구조: **Estimator**(품질 점수 회귀)와 **Translation Ranking**(좋은 번역과 나쁜 번역의 거리 학습)
  - 세 종류의 사람 판단(DA, HTER, MQM)으로 각각 학습한 모델을 제시한다.
- **결과**: WMT 2019 Metrics 공유과제에서 새 SOTA 상관을 냈고, 상위권 시스템끼리의 비교에서도 견고했다(초록). 세부 상관 수치는 이 노트에서 다루지 않는다.
- 후속: 현재 많이 쓰는 체크포인트는 `Unbabel/wmt22-comet-da`(COMET-22)다. WMT23 용어 과제와 TranslateGemma 보고서도 이것을 썼다. 참조 없이 원문과 번역만 보는 QE 변종(COMET-src, CometKiwi 등)도 있다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **주 품질 지표로 채택**: 모든 MT 실험(프롬프트 형식, 용어집 on/off, MTP on/off, 청크 길이)의 품질을 `wmt22-comet-da`로 보고한다. chrF는 보조 지표로 둔다.
2. **실행 위치**: XLM-R large 기반이라 Pi 5에서 돌리는 것은 비현실적이다. 번역 결과를 로그로 남기고 **개발 PC(GPU)에서 배치 평가**한다. 평가 파이프라인은 `comet-score -s src.txt -t hyp.txt -r ref.txt`로 시작한다.
3. **한국어 지원**: XLM-R은 한국어를 포함하므로 한↔영 양방향에 적용할 수 있다. 다만 언어별 신뢰도는 다를 수 있으므로, 팀 내부 사람 평가(50문장)와 순위가 일치하는지 한 번은 확인한다.
4. **참조 없는 실사용 로그 평가**: 데모 중 실제 발화는 참조번역이 없다. QE 모드(참조 없이 원문+번역)로 "실사용 품질 추이"를 보조 모니터링할 수 있다.
5. **해석 주의**: COMET 점수는 모델 버전마다 스케일이 다르다. 0.01 차이를 개선이라 주장하지 말고, 유의성 검정(sacreBLEU/COMET의 paired bootstrap)을 붙인다.

## 같이 볼 것
- eval-kocmi2021-to-ship.md, eval-chrf.md, mt-translategemma.md
