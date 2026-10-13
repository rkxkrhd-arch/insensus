# To Ship or Not to Ship: An Extensive Evaluation of Automatic Metrics for Machine Translation
- 저자/연도/게재처: Tom Kocmi, Christian Federmann, Roman Grundkiewicz, Marcin Junczys-Dowmunt, Hitokazu Matsushita, Arul Menezes (Microsoft) / 2021 / Proceedings of WMT 2021 (Sixth Conference on Machine Translation), pp.478–494
- 링크: (verified) https://aclanthology.org/2021.wmt-1.57/ , arXiv: https://arxiv.org/abs/2107.10821
- 우선순위: 필독
- 관련 트랙: 평가

## 한 줄 요약
사람 판단 230만 건, 4380개 시스템으로 "두 시스템 중 어느 쪽이 나은가"를 맞히는 정확도를 지표별로 쟀다. 결론은 **COMET을 주 지표로, chrF를 보조 지표로 쓰고, BLEU는 쓰지 말라**는 것이다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 연구와 배포의 의사결정이 BLEU 하나에 의존한다. 그런데 BLEU가 사람 판단을 얼마나 잘 맞히는지는 소규모로만 검증되었다.
- **방법**: Microsoft 내부 대규모 사람 평가로 시스템 쌍 3,344개를 만들고, 각 지표가 사람과 같은 쪽을 고르는 비율(pairwise accuracy)을 측정한다.
- **결과** (Table 2, 전체 시스템 쌍 정확도 %)
  - COMET 83.4, COMET-src(참조 없음) 83.2, Prism 80.6, BLEURT 80.0, BERTScore 78.3, **chrF 75.6**, TER 75.6, **BLEU 74.6**
  - 권고: ① 사전학습 지표(COMET)를 주 지표로, chrF는 보조 지표 및 미지원 언어용으로 쓰고 BLEU는 쓰지 않는다. ② paired significance test를 돌린다. ③ 시스템 출력을 공개한다.
  - 참조 없는 COMET-src의 정확도가 높게 나온 점이 의외의 결과로, 참조 없이 도메인 특화 평가를 할 수 있는 가능성을 보였다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **평가 지표 결정의 1차 근거**: "COMET(주) + chrF(보조) + 용어 성공률(용어집 전용)"으로 고정한다. BLEU는 과거 연구와 비교할 때만 부록에 넣는다. 멘토나 심사위원이 "왜 BLEU를 안 쓰나"라고 물으면 이 논문의 Table 2를 근거로 답한다.
2. **유의성 검정 필수**: 프롬프트 A/B나 MTP on/off 비교에서 paired bootstrap(sacreBLEU 내장, COMET `--t_test` 류)을 돌려 p<0.05일 때만 "개선"이라 쓴다.
3. **참조 없는 평가 경로**: 데모 녹음처럼 참조가 없는 데이터에는 COMET-src 계열(QE)을 보조로 쓸 수 있다는 근거다.

## 같이 볼 것
- eval-comet.md, eval-chrf.md, eval-sacrebleu-post2018.md
