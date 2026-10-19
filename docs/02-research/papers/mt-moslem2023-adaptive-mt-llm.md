# Adaptive Machine Translation with Large Language Models
- 저자/연도/게재처: Yasmin Moslem, Rejwanul Haque, John D. Kelleher, Andy Way / 2023 / EAMT 2023 (research track)
- 링크: (verified) https://arxiv.org/abs/2301.13294 , ACL Anthology: https://aclanthology.org/2023.eamt-1.22/
- 우선순위: 필독
- 관련 트랙: MT / 용어집 / 프롬프트

## 한 줄 요약
fine-tuning 없이 프롬프트만으로 LLM 번역을 실시간 도메인 적응시킨다. 유사 번역 예문(fuzzy match)과 **용어집 항목(최대 5개)** 을 넣으면 품질과 용어 준수율이 모두 오른다. 용어 주입 프롬프트 형식이 부록에 그대로 나와 있다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 번역 현장에서는 승인된 용어와 문체를 지켜야 한다. 기존 MT는 이에 맞추려면 재학습이 필요하다.
- **방법**: GPT-3.5(text-davinci-003)에 in-context learning을 적용한다. 언어쌍은 EN→AR/ES/FR/ZH/RW 5개다.
  1. 임베딩 검색으로 찾은 fuzzy match를 few-shot 예문으로 넣는다.
  2. 용어 추출 프롬프트로 이중어 용어집을 자동 구축한다.
  3. **용어 제약 MT**: 원문 1~5-gram에 매칭되는 용어만 골라 프롬프트에 넣는다. 긴 n-gram을 우선하고, 최대 5개와 10개의 차이는 크지 않았다.
  - 용어 주입 프롬프트(부록 A.5):
    ```
    Terms: <src term1> = <tgt term1> - <src term2> = <tgt term2> ... <src term5> = <tgt term5>
    English: <source segment>
    Spanish:
    ```
- **결과**
  - Fuzzy match 수가 늘수록 품질이 오른다. EN-AR spBLEU는 zero-shot 27.6, fuzzy 1-shot 36.38, 7-shot 41.81이고, COMET은 41.28에서 64.01로 오른다(Table 1).
  - 용어 제약 MT 사람 평가(Table 7, 품질 1~4점 / 용어 사용률 0~1):

| 언어 | Zero-shot | Zero-shot + 용어 | Fuzzy 2-shot | 2-shot + 용어 |
|---|---|---|---|---|
| EN-AR | 2.80 / 0.67 | 3.19 / 0.94 | 2.89 / 0.80 | 3.03 / 0.94 |
| EN-ES | 3.76 / 0.87 | 3.93 / 0.96 | 3.77 / 0.89 | 3.84 / 0.97 |
| EN-FR | 3.55 / 0.89 | 3.64 / 0.97 | 3.50 / 0.91 | 3.55 / 0.92 |

  - 한계: 용어 강제가 때로 **문법 정확도를 해친다**. **서로 모순되는 용어**는 품질을 떨어뜨린다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **용어집 프롬프트 v0 = 이 논문의 zero-shot + glossary 형식**이다. 가장 짧은 형식이라 TTFT에 유리하다. 우리 버전은 다음과 같다.
   ```
   Terms: 홍길동 = Hong Gil-dong - 싸피 = SSAFY
   Korean: <ASR 결과>
   English:
   ```
2. **매칭 규칙**: 원문 n-gram(1~5)에 매칭된 용어만 넣고, 긴 것을 우선하고, 최대 5개로 제한한다. 이 세 가지를 그대로 채택한다. 한국어 원문은 조사 때문에 정확일치가 깨진다. 따라서 "용어 + 조사" 접두 매칭이나 형태소 분석(예: Kiwi) 후 매칭을 쓴다.
3. **모순 용어 방지**: 용어집에 같은 원문으로 서로 다른 번역이 들어가지 않게 등록 단계에서 검증한다(UI 요구사항).
4. **Fuzzy match few-shot은 보류**: 예문을 넣으면 프롬프트가 수백 토큰 늘어난다. Pi 5 prefill 133 tok/s(Gemma 4 페이지) 기준으로 1~2초 예산을 넘기므로 **기본 off**로 둔다. 품질 개선 폭은 실험 부록으로만 남긴다.
5. **평가**: "Terms" 열(용어 사용률)을 자동 지표로 재현하고(mt-wmt23 Term Success Rate), 사람 평가 1~4점 척도는 팀 내부 소규모 평가(50문장)에 그대로 차용한다.

## 같이 볼 것
- mt-dipmt-dictionary-prompting.md, mt-dinu2019-terminology-constraints.md, mt-wmt23-terminology-findings.md, mt-vilar2023-prompting-palm.md
