# WER/CER 측정과 텍스트 정규화 — Whisper 논문의 평가 방법론 (Robust Speech Recognition via Large-Scale Weak Supervision)
- 저자/연도/게재처: Alec Radford, Jong Wook Kim, Tao Xu, Greg Brockman, Christine McLeavey, Ilya Sutskever (OpenAI) / 2022 (arXiv 2022-12), ICML 2023
- 링크: (verified) https://arxiv.org/abs/2212.04356 , 정규화 코드: https://github.com/openai/whisper (whisper/normalizers)
- 우선순위: 권장 (ASR 모델 자체보다 **평가 방법론** 관점에서 읽기)
- 관련 트랙: 평가 / ASR

## 한 줄 요약
WER은 사람이 보기에 맞는 전사도 **표기 형식 차이** 때문에 크게 벌점을 준다. Whisper 팀은 WER 계산 전에 공격적인 텍스트 정규화를 적용했고, 일부 데이터셋에서 이것만으로 WER이 최대 50% 줄었다. 또 한국어는 학습량 대비 성능이 기대보다 낮은 이상치 언어였다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: WER = (S + D + I) / N(대체+삭제+삽입 / 참조 단어 수). 이 식은 "you're"와 "you are", 숫자 표기, 구두점, 대소문자 같은 무해한 차이까지 오류로 센다. 데이터셋 고유 전사 규칙을 본 적 없는 zero-shot 모델에서 특히 심하다.
- **방법**: 반복적인 수동 검토로 만든 텍스트 정규화기를 WER 계산 전에 적용한다(부록 C). 자기 모델에 과적합되었는지 확인하려고 독립 정규화기(FairSpeech)와도 비교했다.
- **결과**
  - 여러 데이터셋에서 정규화만으로 **WER이 최대 50% 감소**했다(참조 전사의 특이 표기 때문).
  - 두 정규화기는 대부분 비슷했지만, WSJ/CallHome/Switchboard에서는 Whisper 정규화기가 WER을 더 많이 낮췄다(축약형과 숫자 표기 처리 차이).
  - 언어별 학습 데이터량과 WER은 log-log 상관 0.83이고, 데이터가 16배 늘 때 WER이 절반이 된다. **한국어(KO)는 히브리어, 텔루구어, 중국어와 함께 추세보다 성능이 나쁜 이상치**였다. 저자들은 언어적 거리, byte-level BPE 부적합, 데이터 품질을 원인 후보로 든다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **한국어는 CER, 영어는 WER**로 보고한다. 한국어는 띄어쓰기 변이가 많아 어절 단위 WER이 과대평가된다. Gemma 4 보고서도 FLEURS에서 ko/ja/zh는 CER을 썼다(E2B 한국어 CER 0.066). 우리 수치를 이 값과 나란히 놓을 수 있다.
2. **정규화 규칙을 문서로 고정**한다. 영어는 Whisper `EnglishTextNormalizer`를 그대로 쓴다. 한국어는 직접 규칙을 정한다: 구두점 제거, 공백 제거 후 CER, 숫자 표기 통일(아라비아 숫자 vs 한글 수사) 여부. 이 규칙을 `eval/normalize_ko.py`로 고정해 팀 전원이 같은 스크립트를 쓴다(eval-sacrebleu-post2018.md와 같은 교훈).
3. **ASR 오류의 하류 영향**: ASR 오류가 MT 품질에 어떻게 전파되는지 보려면 같은 테스트셋에서 (a) 정답 전사→MT, (b) ASR 전사→MT의 COMET 차이를 측정한다. 이 차이가 "캐스케이드 손실"이다.
4. **고유명사 인식률 별도 측정**: 용어집이 MT 단계에서만 작동하면 ASR이 고유명사를 틀릴 때 소용이 없다. 테스트셋의 용어집 항목 위치만 따로 떼어 **용어 인식률(ASR 단계)** 을 계산한다. 낮으면 ASR 쪽 hotword/prompt 기능을 검토한다.
5. 도구: `jiwer`로 WER/CER을 계산한다. 정규화는 jiwer transform 대신 우리 스크립트로 명시적으로 처리한다.

## 같이 볼 것
- asr-whisper.md (모델 자체 노트), eval-sacrebleu-post2018.md, llm-gemma4-technical-report.md (FLEURS 한국어 CER), eval-simuleval-average-lagging.md
