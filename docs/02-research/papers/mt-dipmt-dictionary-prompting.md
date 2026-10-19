# Dictionary-based Phrase-level Prompting of Large Language Models for Machine Translation (DiPMT)
- 저자/연도/게재처: Marjan Ghazvininejad, Hila Gonen, Luke Zettlemoyer (Meta AI) / 2023 / arXiv:2302.07856 (arXiv 페이지에 학회 게재 정보 없음. 정식 게재처 ❓ 확인불가)
- 링크: (verified) https://arxiv.org/abs/2302.07856
- 우선순위: 권장
- 관련 트랙: MT / 용어집 / 프롬프트

## 한 줄 요약
LLM 번역 프롬프트에 "이 문맥에서 단어 X는 A를 뜻한다"라는 **이중언어 사전 힌트 한 줄**을 추가한다. 이것만으로 희귀어와 도메인 밖 번역이 좋아지며, 도메인 밖 De→En에서 평균 +9.4 BLEU다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: LLM은 희귀어(저자원 언어, 도메인 전이)에서 약하다.
- **방법**: 프롬프트를 3부분으로 구성한다.
  1. `Translate the following sentence to English: <src>`
  2. 사전 힌트: `In this context, the word X means A; the word Y means B, C, D.`
  3. `The full translation to English is:`
  사전 힌트는 입력 단어 일부(희귀어 위주)에만 준다. 후보 번역은 여러 개 허용한다.
- **모델**: OPT-175B(영어 위주), BLOOM-176B(다국어)
- **결과**
  - FLORES-101 저자원 10개 언어: 평균 +0.9 BLEU(OPT), +1.1 BLEU(BLOOM). 최대 Tgl→Eng +3.22, Eng→Dan +3.03(BLOOM)
  - 도메인 밖 De→En(BLOOM): Medical 37.33→50.38(+13.05), Law 35.30→45.92(+10.62), IT 23.14→33.58(+10.44), Koran 16.89→20.34(+3.45), 평균 28.16→37.56(+9.40)
  - 저자들은 통제 가능성(controllability)과 한계에 대한 정성 분석도 제공한다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **용어 블록 문장 형식 후보**: "In this context, the word X means A" 형식은 자연어라 지시 따르기 모델(Gemma IT)에 잘 맞을 가능성이 있다. Moslem의 `Terms: a = b - c = d` 형식(토큰이 더 적음)과 비교한다. 실험 축은 **형식 × 용어 수(1/3/5) → Term%, chrF, COMET, TTFT**다.
2. **"부분 힌트" 원칙**: 문장 전체 단어가 아니라 희귀어/고유명사에만 힌트를 준다. 우리 용어집 매칭기(문자열/형태소 매칭)는 입력 문장에서 **용어집 항목만** 뽑아 넣는다.
3. **다중 후보 허용**: 한국어 고유명사 로마자 표기 변형(예: 이름 표기)이 여러 개면 하나로 고정해야 일관성이 생긴다. 우리 목적은 "일관성"이므로 **후보는 1개만** 주는 쪽을 기본값으로 삼는다(DiPMT와 다른 선택이라는 점을 명시).
4. 실험 모델이 175B급이다. 2.3B E2B에서도 힌트를 잘 따르는지는 미지수이므로 1주차 스모크 테스트 항목으로 둔다.

## 같이 볼 것
- mt-moslem2023-adaptive-mt-llm.md, mt-dinu2019-terminology-constraints.md, mt-wmt23-terminology-findings.md
