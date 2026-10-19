# A Call for Clarity in Reporting BLEU Scores (sacreBLEU)
- 저자/연도/게재처: Matt Post (Amazon Research) / 2018 / Proceedings of WMT 2018 (Third Conference on Machine Translation), Vol.1 Research Papers, pp.186–191
- 링크: (verified) https://aclanthology.org/W18-6319/ , 도구: https://github.com/mjpost/sacrebleu
- 우선순위: 권장
- 관련 트랙: 평가

## 한 줄 요약
"BLEU"는 실제로는 토큰화와 정규화 설정에 따라 값이 크게 바뀌는 **파라미터화된 지표**다. 설정만 바꿔도 최대 1.8점 차이가 난다. 그래서 참조 전처리를 고정한 sacreBLEU와 signature 보고를 제안했다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 논문마다 BLEU 계산 방식(참조 토큰화, 소문자화, 복합어 분리 등)이 다르고 보고도 안 되어 수치를 비교할 수 없다.
- **방법**: 흔히 쓰이는 설정들로 같은 출력의 BLEU를 계산해 차이를 정량화한다. WMT 방식(사용자가 참조를 전처리하지 않고 지표 내부 토큰화만 사용)을 표준으로 제안하고, 이를 구현한 SACREBLEU를 공개했다.
- **결과**: 흔한 설정 간 BLEU 차이가 **최대 1.8점**이었고, 주원인은 **참조에 적용한 사용자 토큰화**였다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **BLEU를 보고한다면 sacreBLEU로만, signature와 함께** 보고한다. 영→한 목표어는 기본 `13a` 토크나이저가 한국어에 맞지 않을 수 있다. `--tokenize` 옵션 중 한국어에 적합한 것(예: `ko-mecab`이 제공되는지)은 설치 버전에서 확인해야 한다(❓ 확인불가). 기본은 chrF와 COMET을 쓴다.
2. **"1.8점 이하 차이는 설정 차이일 수 있다"**: 팀원 간 실험 결과를 비교할 때 평가 스크립트를 하나(`eval/mt_eval.py`)로 고정한다. 우리 시스템과 남의 논문 수치를 직접 비교하지 않는다.
3. ASR WER에도 같은 교훈이 적용된다. 정규화 방식을 고정하고 문서화한다(eval-wer-cer-normalization.md).

## 같이 볼 것
- eval-kocmi2021-to-ship.md, eval-chrf.md, eval-wer-cer-normalization.md
