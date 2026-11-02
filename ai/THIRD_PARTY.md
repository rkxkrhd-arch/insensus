# 사용 오픈소스·모델 라이선스

채택 전에 "확인 필요" 항목을 반드시 원문으로 확인한다. 기업 연계 프로젝트라 상업적 사용 가능 여부가 중요하다.

| 구성 요소 | 용도 | 라이선스 | 비고 |
|---|---|---|---|
| sherpa-onnx (≥2.0) | ASR·VAD·TTS 실행 도구 | Apache-2.0 | |
| SenseVoice Small (sherpa-onnx int8 변환본) | ASR (한·영) | **확인 필요** | 모델 폴더 LICENSE. FunAudioLLM 모델 라이선스 |
| Silero VAD | 말소리 구간 감지 | MIT | |
| kiwipiepy 0.24 (Kiwi) | 한국어 띄어쓰기 | **LGPL-3.0** | pip 로 설치해 동적으로 쓴다. 수정하지 않으면 공개 의무 없음 — 확인 필요 |
| LiteRT-LM (`litert-lm` 0.13.1) | 번역 모델 실행 도구 | Apache-2.0 | |
| Gemma 4 E2B (.litertlm) | 번역 모델 | Gemma 이용 약관 | **확인 필요** |
| Supertonic 3 (sherpa-onnx int8 배포본) | TTS (한·영) | **확인 필요** | 모델 폴더 LICENSE (Supertone Inc.) |
| CTranslate2 (≥4.5) · SentencePiece | quickmt 번역기 실행 도구 | MIT · Apache-2.0 | |
| quickmt-ko-en · quickmt-en-ko (기반 모델) | 번역 (미세조정 전) | CC-BY-4.0 | 출처 표기 필요. eole(MIT)로 학습 |
| quickmt-e111-v3 (미세조정본) | 번역 모델 | 기반 CC-BY-4.0 + 학습 데이터 조건 | AI-Hub 말뭉치(이용 약관 **확인 필요**: 상업 이용·재배포 조건) + Gemma 생성 문장(Gemma 이용 약관) |
| numpy · soundfile · PyYAML | 공통 | BSD / BSD / MIT | |

빠진 것 (2026-10-27, 채택하지 않음): Moonshine 한국어 모델(비상업), Kokoro(한국어 없음), Piper, Zipformer 한국어(결과 비어 제외).
