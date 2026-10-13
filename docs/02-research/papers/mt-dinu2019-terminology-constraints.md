# Training Neural Machine Translation to Apply Terminology Constraints
- 저자/연도/게재처: Georgiana Dinu, Prashant Mathur, Marcello Federico, Yaser Al-Onaizan (Amazon) / 2019 / ACL 2019 (short paper)
- 링크: (verified) https://aclanthology.org/P19-1294/ , arXiv: https://arxiv.org/abs/1906.01105
- 우선순위: 필독
- 관련 트랙: MT / 용어집

## 한 줄 요약
디코딩 알고리즘을 바꾸는(constrained decoding) 대신, 용어 번역을 **입력에 인라인으로 붙여** 학습시키면 디코딩 속도는 그대로 두고 용어 사용률을 76%에서 90~94%로 올릴 수 있다. 굴절형도 자연스럽게 처리한다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 고객 용어집을 런타임에 강제하는 constrained decoding(DBA, Post & Vilar 2018)은 느리고(약 3배) 조건이 실제와 다르면 깨지기 쉽다.
- **방법**: 원문 안의 용어 옆에 목표어 용어를 **append**하거나 원문 용어를 목표어로 **replace**한다. 그리고 factor 스트림(0=일반 단어, 1=원문 용어, 2=목표 용어)으로 표시해 일반 Transformer를 학습한다. 예: `All0 alternates1 Stellvertreter2 shall0 be0 elected0 ...`
- **결과** (WMT En→De, Wiktionary/IATE 용어, zero-shot 미등장 용어, Table 2):

| 시스템 | Wikt Term% | Wikt BLEU | IATE Term% | IATE BLEU | P99 지연 |
|---|---|---|---|---|---|
| Baseline | 76.9 | 26.0 | 76.3 | 25.8 | 0.19s |
| Constrained dec. | 99.5 | 25.8 | 82.0 | 25.3 | 0.68s |
| Train-by-append | 90.7 | 26.9 | 92.9 | 26.0 | 0.19s |
| Train-by-replace | 93.4 | 26.3 | 94.5 | 26.0 | 0.19–0.20s |

  - 목표어 굴절형이 필요한 근사 매칭 테스트(Table 4)에서 constrained decoding은 BLEU가 0.9~1.3 하락했다. Train-by-append는 baseline 이상을 유지했다(예: 용어 "Festnahme"를 강제하다가 "festzunehmen Festnahme" 같은 중복이 생김).
  - 저자들은 3배의 지연 증가가 "latency-critical 응용"에서 용어 사용을 막을 수 있다고 강조한다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **"프롬프트 주입 vs 디코딩 강제" 결정의 근거**: 멘토가 선호하는 프롬프트 주입은 Dinu의 "입력에 용어를 붙이는" 아이디어를 LLM 프롬프트로 옮긴 것이다. 이 논문은 constrained decoding이 (a) 3배 느리고 (b) 굴절을 못 다룬다는 점을 수치로 보여준다. 한국어는 조사와 어미가 붙는 교착어라 (b)가 특히 치명적이다(예: "삼성전자" + "는/를/의"). 디코딩 강제를 쓰지 않는 근거로 삼는다.
2. **인라인 표기 방식 실험**: LLM에서는 factor 스트림 대신 텍스트 마커를 쓴다. 다음 세 가지를 비교한다.
   - (A) 별도 용어 블록: `용어: 홍길동=Hong Gil-dong`
   - (B) 원문 인라인 append: `홍길동[Hong Gil-dong]이 발표했다`
   - (C) 원문 replace: `Hong Gil-dong이 발표했다`
   (B)와 (C)는 프롬프트 토큰이 적어 TTFT에 유리할 수 있다.
3. **평가 지표**: "Term%"(출력에 지정 용어가 나온 비율)를 그대로 Term Success Rate로 채택한다(mt-wmt23-terminology-findings.md의 fuzzy 90% 매칭 방식과 함께 사용).
4. **baseline도 이미 76%를 맞춘다**는 관찰은 중요하다. 용어집 효과는 baseline이 틀리는 문장 위주로 따로 집계해야 보인다. 테스트셋을 "용어 포함 문장"과 "baseline 오역 문장"으로 나눠 보고한다.
5. Fine-tuning 방식(train-by-append)은 6주 범위와 .litertlm 변환 부담 때문에 **채택하지 않는다**. 대신 프롬프트로 같은 효과를 내는지 검증한다.

## 같이 볼 것
- mt-moslem2023-adaptive-mt-llm.md, mt-dipmt-dictionary-prompting.md, mt-wmt23-terminology-findings.md
