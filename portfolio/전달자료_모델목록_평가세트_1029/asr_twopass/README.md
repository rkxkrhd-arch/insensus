# asr_twopass — ASR 래퍼 (VAD + SenseVoice)

`ai/`와 독립된 실험 모듈. 검증이 끝나면 `ai/`의 ASR 엔진으로 옮긴다.

```
마이크 PCM(int16, 30ms) ─feed()─▶ 큐 ─▶ 작업 스레드
                                        └─ Silero VAD가 구간 끝 감지 → 앞뒤 여유 0.2초 → SenseVoice 인식
                                              → 걸러내기 통과 → (한국어) Kiwi 띄어쓰기 → on_utterance(Utterance)
```

처음에는 1차 스트리밍 Zipformer(말하는 동안 실시간 자막) + 2차 SenseVoice의 "2단계 인식"이었다.
2026-10-22에 1차를 기본으로 껐다. 한국어 Zipformer는 우리 녹음에서 빈 결과만 냈고, 영어는 부정확해 최종 결과에 쓰이지 않았다
(평가: `../stt_eval/STT_테스트_결과.md` 2-3절, 3절). 실시간 자막이 필요해지면 `streaming_model_dirs`에 모델을 넣어 다시 켤 수 있다.
예: `TwoPassConfig(streaming_model_dirs={"en": STREAMING_MODELS["en"]})` → 영어만 `on_partial`

## 형식: 백엔드 계약 v1 (S15P31E111-29, `model-wrapper.md` 3절)
| 계약 | 이 모듈 |
|---|---|
| `start(lang, on_utterance)` · `feed(pcm: bytes)` · `stop()` · `is_ready` | `TwoPassTranscriber` (+ 부팅 때 부르는 `load(lang)`) |
| 16kHz · 모노 · int16 리틀엔디언, feed는 블록하지 않음 | 큐에 넣고 바로 반환, 인식은 작업 스레드 |
| 분절·걸러내기는 래퍼가 | VAD 분절 + `filters.py` (빈 결과·길이·에너지·충격음·글자 속도·반복·금지 문구) |
| stop은 진행 중 발화를 확정해 내고 끝 | VAD flush → 남은 구간 인식 → 반환 |
| `NotReady` / `WrapperError` | `contract.py` |
| 목 | `MockTranscriber` (모델 없이 같은 형식) |

## 실행
```bash
cd asr_twopass
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[models,dev]"
pytest                                   # 모델 없이 계약·걸러내기 테스트
python models/download.py                # SenseVoice + Silero VAD (int8)
python models/download.py --streaming    # 실시간 자막용 스트리밍 Zipformer도 받기 (선택)
python tools/run_file.py ../stt_eval/data/ko/spkA/ko05.wav --verbose
python tools/run_file.py rec.wav --realtime     # 실제 속도: "입력 끝 → 결과 확정" 시간 측정
```

## Pi에서 꼭 볼 것
- **RTF** (`run_file.py` 기본 모드): Gemma와 CPU를 나눠 쓸 여유가 있어야 한다. 목표 0.5 이하
- **입력 끝 → 결과 확정** (`--realtime`): 버튼을 뗀 뒤 기다리는 시간. 지연 목표 1~2초의 ASR 몫
- **메모리**: Kiwi 띄어쓰기가 약 310MB를 더 쓴다. kiwipiepy가 aarch64에 설치되는지도 확인
- **스레드 수** `--threads`: 기본 2 (4코어 중 나머지는 번역용)

## 모델
| 역할 | 모델 | 비고 |
|---|---|---|
| 구간 분할 | Silero VAD (`silero_vad.onnx`) | 기준 0.35, 0.5초 조용하면 끝, 최대 8초 |
| 인식 (ko·en) | SenseVoice (`sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17`, int8) | 한국어·영어를 모델 하나로 |
| 한국어 띄어쓰기 | Kiwi (`kiwipiepy`) | 후처리. 오타·복합어 사전 제외 |
| (선택) 실시간 자막 | 스트리밍 Zipformer (`STREAMING_MODELS`) | 기본으로 쓰지 않음 |

단말은 자기 언어 하나만 `load()`하면 된다. 걸러내기의 글자 속도 상한은 언어별로 다르다 (한국어 20, 영어 30글자/초).

## 아직 안 된 것
- 걸러내기 기준값을 팀 문서 `audio-frontend.md` 4절과 맞추기
- 모델 라이선스 확인 (SenseVoice, Silero VAD, Kiwi)
- Kiwi 안전장치, 문장 첫머리 잘림, 현장 용어 보정 (Jira S15P31E111-74~76)
