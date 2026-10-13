# STACL: Simultaneous Translation with Implicit Anticipation and Controllable Latency using Prefix-to-Prefix Framework
- 저자/연도/게재처: Mingbo Ma, Liang Huang, Hao Xiong, Renjie Zheng, Kaibo Liu, Baigong Zheng, Chuanqiang Zhang, Zhongjun He, Hairong Liu, Xing Li, Hua Wu, Haifeng Wang (Baidu) / 2019 / ACL 2019
- 링크: (verified) https://aclanthology.org/P19-1289/ , arXiv: https://arxiv.org/abs/1810.08398
- 우선순위: 권장
- 관련 트랙: MT / 동시통역 / 지연

## 한 줄 요약
원문을 k 단어 읽은 뒤부터 "한 단어 읽고 한 단어 쓰는" **wait-k** 정책이다. 이렇게 지연을 직접 조절하는 동시통역을 만들었고, 지연 지표 **Average Lagging(AL)** 을 제안했다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 문장이 끝나야 번역하는 방식은 문장 길이만큼 지연된다. 특히 SOV 언어(독일어, 중국어 일부 구문)는 동사가 늦게 나와 기다려야 한다.
- **방법**
  - prefix-to-prefix 학습: 원문 접두부만 보고 목표 접두부를 생성하도록 학습한다. 그 결과 아직 안 나온 동사를 **암묵적으로 예측(anticipation)** 하는 능력이 생긴다.
  - wait-k: 항상 원문보다 k 단어 뒤처져 생성한다.
  - test-time wait-k: 전체 문장으로 학습한 모델을 wait-k로 디코딩만 하는 방식이다. 예측을 못 해 품질이 크게 떨어진다.
  - **AL**: 이상적 정책(wait-0) 대비 몇 단어 뒤처지는지를 평균한다. 길이에 불변하며 직관적이다.
- **결과** (zh→en dev, 4-ref BLEU, Table 1)
  - wait-k 학습·추론(대각선): k=1 34.1, k=3 36.7, k=5 37.8, k=7 40.0, k=9 41.0. 전체 문장 모델은 43.2
  - 전체 문장 모델을 test-time wait-k로 쓸 때: k=1 21.8, k=3 30.2, k=5 36.0, k=7 38.9, k=9 39.9
  - k가 커질수록 BLEU는 오르고 지연은 늘어난다. 전용 학습이 test-time 방식보다 낮은 k에서 훨씬 낫다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **wait-k를 그대로 쓰지 않는 이유를 문서화한다**: 우리 Gemma 4 E2B는 전체 문장으로 학습된 모델이다. 즉 "test-time wait-k" 상황이므로, 낮은 k에서 품질 손실이 크다(k=3에서 43.2→30.2). 게다가 LLM은 접두부가 바뀔 때마다 재번역해야 해서 decode 8 tok/s(Pi 5)로는 감당이 안 된다. 결론: **단어 단위 동시통역 대신 "문장/절 단위 청킹"** 을 채택한다.
2. **청킹 = 가변 k의 극단값**: VAD 무음 구간이나 ASR 문장부호에서 끊어 번역하는 방식은 "k = 문장 길이"인 정책이다. 지연을 줄이려면 청크를 짧게(쉼표·접속어 기준 절 단위) 자르는 실험을 한다. 실험 축은 **청크 최대 길이(무제한/15어절/8어절) × chrF/COMET × 체감 지연**이다.
3. **한국어는 SOV**다. 한→영에서 동사가 문장 끝에 오므로 절 단위로 자르면 영어 동사를 예측해야 하는 문제가 생긴다. 이 논문의 anticipation 예시(중국어 문장 끝 동사)가 같은 현상이다. 한→영은 청크를 길게, 영→한은 짧게 하는 **방향별 비대칭 청킹**을 가설로 세워 검증한다.
4. 지연 지표는 AL 개념을 빌리되, 우리는 시간(초) 기반 지표를 쓴다(eval-simuleval-average-lagging.md 참고).

## 같이 볼 것
- eval-simuleval-average-lagging.md, eval-laal.md, llm-gemma4-technical-report.md
