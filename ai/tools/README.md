# tools — 확인 도구

| 도구 | 내용 |
|---|---|
| `check_e2e.py` | 세 래퍼를 백엔드가 부르는 순서대로 이어 돌린다 (wav 또는 글자 → ASR → MT → TTS → wav 저장). 백엔드가 구로 끊어 TTS 에 넘기는 부분의 참고 구현이기도 하다 |

평가(정확도·지연·자원 측정)는 `../speech_pipeline/tools/` 에 있다 (`run_check.py`, `run_device.py`).
결과 보고서는 `../speech_pipeline/reports/` 에 쌓이고, 팀 저장소로 옮길 때 `eval/`·`reports/` 로 가져온다.
