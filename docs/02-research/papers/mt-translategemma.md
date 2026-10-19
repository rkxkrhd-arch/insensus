# TranslateGemma Technical Report
- 저자/연도/게재처: Mara Finkelstein, Isaac Caswell, Tobias Domhan, Jan-Thorsten Peter, Juraj Juraska, Parker Riley, Daniel Deutsch, Geza Kovacs, Cole Dilanni, Colin Cherry, Eleftheria Briakou, Elizabeth Nielsen, Jiaming Luo, Kat Black, Ryan Mullins, Sweta Agrawal, Wenda Xu, Erin Kats, Stephane Jaskiewicz, Markus Freitag, David Vilar / 2026 (v1 2026-01-13, v3 2026-01-19) / arXiv:2601.09012
- 링크: (verified) https://arxiv.org/abs/2601.09012
- 우선순위: 필독
- 관련 트랙: MT / 프롬프트 설계 / 평가

## 한 줄 요약
Gemma 3(4B/12B/27B)를 SFT와 RL(MetricX-QE·AutoMQM 보상)로 번역 특화한 공개 모델이다. 55개 언어쌍 전부에서 개선되었고, **영→한 사람 평가 결과와 권장 번역 프롬프트**가 들어 있다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 범용 Gemma 3의 다국어 번역 능력을 번역 전용으로 끌어올리되, 작은 모델로도 큰 모델 수준을 내고자 한다.
- **방법**: 2단계 fine-tuning을 거친다. ① 최신 모델로 만든 합성 병렬 데이터와 사람 번역 병렬 데이터로 SFT, ② MetricX-24-QE와 AutoMQM 등 보상 모델 앙상블로 RL(문장 수준과 토큰 수준 보상을 합산).
- **결과**
  - WMT24++ 55개 언어쌍 평균(Table 1, MetricX↓ / COMET22↑):

| 크기 | Gemma 3 | TranslateGemma |
|---|---|---|
| 27B | 4.04 / 83.1 | 3.09 / 84.4 |
| 12B | 4.86 / 81.6 | 3.60 / 83.5 |
| 4B | 6.97 / 77.2 | 5.32 / 80.1 |

  - 12B TranslateGemma가 27B Gemma 3를 넘고, 4B TranslateGemma가 12B Gemma 3와 비슷하다.
  - **en→ko_KR MetricX**(부록 Table 4): TranslateGemma 27B/12B/4B = 2.81 / 2.97 / 3.93, Gemma 3 27B/12B/4B = 3.43 / 3.79 / 4.72
  - **영→한 사람 평가 MQM**(Table 3, 낮을수록 좋음): TranslateGemma 27B 3.1, 12B 4.6, Gemma 3 27B 3.8
  - 일→영에서는 TranslateGemma가 오히려 나빠졌다. 원인은 **고유명사(named entity) 오역**이다.
  - 권장 프롬프트(Figure 3, 학습과 평가에 사용):
    ```
    You are a professional {source_lang} ({src_lang_code}) to {target_lang} ({tgt_lang_code}) translator. Your goal is to accurately convey the meaning and nuances of the original {source_lang} text while adhering to {target_lang} grammar, vocabulary, and cultural sensitivities. Produce only the {target_lang} translation, without any additional explanations or commentary. Please translate the following {source_lang} text into {target_lang}:\n\n\n{text}
    ```
- 주의: TranslateGemma는 **Gemma 3 기반이고 최소 4B**다. E2B급 TranslateGemma나 Gemma 4 기반 TranslateGemma는 보고서에 없다(2026-10-12 기준 존재 여부 ❓ 확인불가).

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **기본 프롬프트 템플릿**: Figure 3 문구를 Gemma 4 E2B 번역 프롬프트의 출발점으로 쓴다. "Produce only the translation"은 불필요한 출력 토큰을 줄여 decode 지연을 직접 줄인다. 다만 이 문구 자체가 약 70 토큰이므로, 축약형과 비교하는 실험을 한다(품질 대비 TTFT).
2. **용어집 블록 삽입 위치**: 학습 템플릿과 다르면 성능이 바뀔 수 있다. "템플릿 + 용어 블록" 위치를 (a) 지시문 뒤, (b) 원문 앞 두 가지로 A/B 비교한다.
3. **고유명사 위험의 근거**: 일→영 회귀 원인이 named entity 오역이었다는 점은 멘토가 용어집을 요구한 이유를 뒷받침한다. 발표 자료에 근거로 인용할 수 있다.
4. **평가 기준선**: en→ko MetricX 수치는 4B 이상 모델의 값이다. 우리 E2B의 성능은 직접 측정해야 한다. 같은 WMT24++ en-ko 서브셋으로 E2B를 돌려 비교하면 "E2B가 4B TranslateGemma 대비 어느 정도인지" 위치를 잡을 수 있다(MetricX 모델이 무거우므로 PC에서 평가).
5. **대안 모델 후보**: 지연 예산에 여유가 생기면 TranslateGemma 4B를 .litertlm으로 변환할 수 있는지 조사한다(변환 가능 여부 ❓ 확인불가). 실제로는 decode 속도 때문에 어려울 가능성이 높다.

## 같이 볼 것
- mt-vilar2023-prompting-palm.md (같은 Google 번역팀의 LLM 프롬프팅 연구)
- eval-comet.md, mt-wmt23-terminology-findings.md
