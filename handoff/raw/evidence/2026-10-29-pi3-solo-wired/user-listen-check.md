> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 사용자 청취 확인 (조율 세션 기록, 2026-10-29)

- 17:34:24 조율 세션이 한 발언을 돌림: 말하는 쪽 ssafy-04(ssafy-03 위 프로세스) `/btn`, ssafy-01 진행자 `/grant ssafy-04`
- 입력 `web_wavs/ko/fleurs-ko02.wav` (정답: 하지만 여전히 새에는 공룡처럼 보이게 하는 것들이 많습니다)
- STT 17:34:29.887 (4.79s): "하지만 여전히 새해에는 공룡처럼 보이게하는 것들이 많습니다." — "새에는"을 "새해에는"으로 들음
- 받음 17:34:29.902 (MQTT 15ms) → MT 17:34:38.149 (8.24s): "However, there are still many things that make people look like dinosaurs in the New Year."
- TTS 첫 소리 준비 4.74s(받은 뒤) → 약 17:34:34.6 재생 시작, 길이 6.17s
- 출력: USB 사운드카드(USB Audio Device Analog Stereo, vol 1.00) → 유선 이어폰
- **사용자 확인: 유선 이어폰으로 "잘 들었다"** (17:3x, 조율 세션 대화)
- 같은 날 AirPods(A3036, A2DP SBC 비트풀 53)로는 잘 안 들렸다. Pi 출력까지 소리는 온전했다(상관 0.996, 빠진 10ms 칸 0). 차이는 무선 구간·코덱 쪽으로 본다
