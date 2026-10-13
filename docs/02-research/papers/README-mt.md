# MT·LLM·평가 논문 노트 — 읽는 순서

> 작성일 2026-10-12. 모든 서지 정보와 링크는 원문(arXiv/ACL Anthology/공식 문서)에서 확인했다. 확인하지 못한 항목은 각 노트에 ❓ 확인불가로 표시했다.

## 읽기 순서

| # | 논문/자료 (파일) | 우선순위 | 트랙 | 왜 읽나 (1줄) |
|---|---|---|---|---|
| 1 | Gemma 4 Technical Report + LiteRT-LM Gemma 4 페이지 ([llm-gemma4-technical-report.md](llm-gemma4-technical-report.md)) | 필독 | LLM/온디바이스 | 우리 모델의 실제 사양과 **Pi 5 실측(decode 8 tok/s, prefill 133 tok/s)**. 지연 예산 계산의 출발점 |
| 2 | TranslateGemma Technical Report ([mt-translategemma.md](mt-translategemma.md)) | 필독 | MT | Gemma 계열 **권장 번역 프롬프트**, 영→한 MQM·MetricX, 고유명사 오역 사례 |
| 3 | Moslem et al. 2023, Adaptive MT with LLMs ([mt-moslem2023-adaptive-mt-llm.md](mt-moslem2023-adaptive-mt-llm.md)) | 필독 | MT/용어집 | **용어집 프롬프트 형식 원형**(`Terms: a = b`), 용어 사용률 0.67→0.94 |
| 4 | Dinu et al. 2019, Terminology Constraints ([mt-dinu2019-terminology-constraints.md](mt-dinu2019-terminology-constraints.md)) | 필독 | MT/용어집 | 디코딩 강제는 3배 느리고 굴절에 약함 → **프롬프트 주입을 택하는 근거** |
| 5 | WMT23 Terminology Shared Task Findings ([mt-wmt23-terminology-findings.md](mt-wmt23-terminology-findings.md)) | 필독 | MT/평가 | **용어 성공률·일관성 지표 정의**, Base/Proper/Random 3모드 실험 설계 |
| 6 | Kocmi et al. 2021, To Ship or Not to Ship ([eval-kocmi2021-to-ship.md](eval-kocmi2021-to-ship.md)) | 필독 | 평가 | COMET 주 지표 + chrF 보조, BLEU 비권장의 근거 |
| 7 | COMET (Rei et al. 2020) ([eval-comet.md](eval-comet.md)) | 필독 | 평가 | 주 품질 지표. PC에서 배치 평가 |
| 8 | chrF (Popović 2015) ([eval-chrf.md](eval-chrf.md)) | 필독 | 평가 | 한국어에 맞는 문자열 지표. Pi에서 회귀 테스트로 사용 |
| 9 | SimulEval (Ma et al. 2020) ([eval-simuleval-average-lagging.md](eval-simuleval-average-lagging.md)) | 필독 | 평가/지연 | AL/AP/DAL과 음성 확장. **우리 E2E 지연 KPI 정의** 포함 |
| 10 | Speculative Decoding (Leviathan et al. 2023) + Gemma 4 MTP ([llm-speculative-decoding.md](llm-speculative-decoding.md)) | 권장 | 온디바이스 | MTP on/off 실험 배경. 품질 손실 없는 decode 가속(모바일 CPU 최대 1.5배) |
| 11 | STACL wait-k (Ma et al. 2019) ([mt-stacl-wait-k.md](mt-stacl-wait-k.md)) | 권장 | MT/동시통역 | 단어 단위 동시통역 대신 **문장/절 청킹을 택하는 근거**, SOV 예측 문제 |
| 12 | Prompting PaLM for Translation (Vilar et al. 2023) ([mt-vilar2023-prompting-palm.md](mt-vilar2023-prompting-palm.md)) | 권장 | MT | LLM 번역의 주 오류는 **누락**. 프롬프트 민감도와 재현성 |
| 13 | DiPMT (Ghazvininejad et al. 2023) ([mt-dipmt-dictionary-prompting.md](mt-dipmt-dictionary-prompting.md)) | 권장 | MT/용어집 | 자연어형 사전 힌트("In this context, X means A") 비교 후보 |
| 14 | AWQ (Lin et al. 2024) ([llm-awq.md](llm-awq.md)) | 권장 | 양자화 | 4bit 가중치 양자화가 생성 품질을 유지한다는 근거, HAT 정밀도 체크 |
| 15 | Gemma 3n 개발자 가이드 (PLE 출처) ([llm-gemma3n-ple.md](llm-gemma3n-ple.md)) | 권장 | LLM/온디바이스 | effective vs total 파라미터, PLE·KV 공유의 원 설명 |
| 16 | Whisper 논문의 WER 정규화 ([eval-wer-cer-normalization.md](eval-wer-cer-normalization.md)) | 권장 | 평가/ASR | 한국어 CER, 정규화 고정, 캐스케이드 손실 측정 |
| 17 | sacreBLEU (Post 2018) ([eval-sacrebleu-post2018.md](eval-sacrebleu-post2018.md)) | 권장 | 평가 | 설정 차이만으로 BLEU 최대 1.8점 차이. 평가 스크립트 단일화 |
| 18 | MatFormer (Devvrit et al. 2024) ([llm-matformer.md](llm-matformer.md)) | 참고 | LLM 구조 | E2B⊂E4B 중첩 구조의 원리(배경 지식) |
| 19 | GPTQ (Frantar et al. 2023) ([llm-gptq.md](llm-gptq.md)) | 참고 | 양자화 | int3/4 PTQ의 표준 기준선(배경 지식) |
| 20 | LAAL (Papi et al. 2022) ([eval-laal.md](eval-laal.md)) | 참고 | 평가/지연 | LLM 과생성이 AL을 속인다는 경고 → 출력 길이 비율 기록 |

**1주차 최소 세트**는 1~9번이다(용어집 설계와 평가 체계 확정에 필요). 10~11번은 지연 최적화를 시작하기 전에 읽는다.

## 용어집 프롬프트 주입 설계에 주는 시사점

1. **프롬프트 주입이 옳은 선택인 이유**: constrained decoding은 지연이 3배이고(P99 0.19s→0.68s), 목표어 굴절이 필요하면 BLEU가 0.9~1.3 하락한다(Dinu 2019). 한국어는 조사와 어미가 붙어 굴절 문제가 상시 발생한다. 멘토가 선호하는 프롬프트 주입이 품질과 지연 모두에서 합리적이다.
2. **매칭된 항목만, 최대 5개, 긴 것 우선**: 원문 1~5-gram에 매칭된 용어만 넣는다(Moslem 2023). Pi 5 prefill이 133 tok/s(LiteRT-LM 공식 표)이므로 용어 1개(약 10토큰)마다 TTFT가 약 75ms 늘어난다. 이는 우리 추정치이므로 실측으로 확인한다. 용어집 전체를 넣는 방식은 금지한다.
3. **한국어 원문 매칭은 조사를 고려한다**: "삼성전자는"처럼 조사가 붙은 형태를 잡도록 접두 매칭이나 형태소 분석 후 매칭을 쓴다. ASR이 고유명사를 틀리면 매칭 자체가 실패하므로, ASR 단계의 용어 인식률을 따로 측정한다.
4. **형식은 실험으로 정한다**. 후보는 세 가지다.
   - (A) 블록형 `Terms: 홍길동 = Hong Gil-dong` (Moslem, 가장 짧음)
   - (B) 자연어형 `In this context, the word 홍길동 means Hong Gil-dong` (DiPMT)
   - (C) 인라인 `홍길동[Hong Gil-dong]` (Dinu의 append를 텍스트로 옮긴 것)
   기본 번역 지시문은 TranslateGemma 템플릿에서 출발한다. 비교 지표는 Term Success Rate, chrF, COMET, TTFT다.
5. **용어 후보는 1개로 고정한다**: 목적이 "일관성"이므로 다중 후보(DiPMT 방식)를 주지 않는다. 같은 원문에 서로 다른 번역이 등록되면 품질이 떨어지므로(Moslem 2023), 등록 단계에서 중복과 모순을 검증한다.
6. **효과 검증은 3모드로 한다**: 용어집 없음 / 실제 용어집 / 무작위 구절 주입(WMT23). 이렇게 해야 "정답 누출 효과"와 구분할 수 있다. baseline도 용어를 꽤 맞히므로(Dinu: 76%), **baseline이 틀리는 문장 부분집합**에서의 개선을 따로 보고한다.
7. **지표**: Term Success Rate(fuzzy 90%)와 세션 단위 Term Consistency(WMT23 정의)를 쓰고, 일반 품질은 COMET(주)과 chrF(보조)로 본다(Kocmi 2021). 과생성 감시를 위해 출력 길이 비율도 함께 기록한다(LAAL 논문의 교훈).
8. **위험**: 용어 강제가 문법을 해칠 수 있다(Moslem 2023). 소형 모델은 누락 오류가 주된 약점이다(Vilar 2023). 사람 평가 체크리스트에 "용어 반영 / 문법 / 누락 / 추가" 4항목을 둔다.
9. **열린 질문**: 2.3B E2B가 175B급(DiPMT, Moslem 실험)만큼 힌트를 잘 따르는지는 근거가 없다. 1주차 스모크 테스트(30문장, 형식 A/B/C)로 먼저 확인한다.
