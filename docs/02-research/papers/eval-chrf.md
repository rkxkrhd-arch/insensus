# chrF: character n-gram F-score for automatic MT evaluation
- 저자/연도/게재처: Maja Popović (Humboldt University of Berlin) / 2015 / Proceedings of the Tenth Workshop on Statistical Machine Translation (WMT 2015), pp.392–395
- 링크: (verified) https://aclanthology.org/W15-3049/ , 구현(sacreBLEU): https://github.com/mjpost/sacrebleu
- 우선순위: 필독
- 관련 트랙: 평가 / MT

## 한 줄 요약
단어가 아니라 **문자 n-gram(기본 6-gram)의 F-score**로 번역을 평가한다. 토크나이저가 필요 없고 형태 변화에 관대하다. 한국어처럼 조사와 어미가 붙는 언어에 BLEU보다 적합한 문자열 지표다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: BLEU 같은 단어 n-gram 지표는 형태가 풍부한 언어에서 부분 일치를 0점 처리한다. 형태소나 품사 기반 지표는 외부 도구가 필요하다.
- **방법**: `chrFβ = (1+β²)·chrP·chrR / (β²·chrP + chrR)`. 문자 n-gram 정밀도(chrP)와 재현율(chrR)을 n=1..6에 대해 평균한다. β는 재현율 가중치다(논문에서는 β=1인 chrF와 β=3인 chrF3을 비교).
- **결과**: WMT12~14 시스템 수준에서 사람 순위와 높은 상관을 보였다. WMT14 세그먼트 수준에서는 **영어→타언어 방향에서 chrF3이 그 해 최고 지표들보다 높은 상관**을 기록했다(초록).
- 참고: 현재 널리 쓰이는 sacreBLEU 구현의 chrF 기본값은 β=2(chrF2)다. 논문의 β=1/3과 다르므로 보고 시 signature를 함께 적는다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **기본 문자열 지표로 채택**: 영→한 평가에서 BLEU는 띄어쓰기와 조사 때문에 불리하다. chrF를 1차 문자열 지표로 쓰고, BLEU는 참고용으로만 보고한다(eval-kocmi2021-to-ship.md의 권고와도 일치).
2. **Pi에서 바로 계산 가능**: 신경망이 필요 없어 Pi 5에서 회귀 테스트로 매 커밋마다 돌릴 수 있다(예: 200문장 테스트셋 → chrF 하락 시 경고). COMET은 PC에서 주간 단위로 돌린다.
3. **용어집 실험과의 궁합**: WMT23 용어 과제에서도 "정확한 n-gram 일치"를 보려고 chrF를 COMET과 함께 썼다. 고유명사가 정확히 들어갔는지는 chrF에 더 민감하게 반영된다.
4. **보고 규칙**: `sacrebleu --metrics chrf`의 signature(β, n-gram 차수, 공백 처리)를 결과표에 같이 적는다.

## 같이 볼 것
- eval-comet.md, eval-sacrebleu-post2018.md, eval-kocmi2021-to-ship.md, mt-wmt23-terminology-findings.md
