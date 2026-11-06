> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
발언 18 · 보냄 18 · 받음 18 · 잃음 0 · 겹침 0 · 버림 0 · 재생 18 · 실패 0 · 나뉜 발언 0 · STT 결과 없는 발언 0 · Wi-Fi 끊김에 걸친 발화 0 · ping 2

| 구간 | 설명 | 중앙값 | 범위 | n | 끊김 뺀 중앙값 | n |
|---|---|---:|---:|---:|---:|---:|
| stt | 말 끝 → STT 결과 (VAD 0.5초 무음 대기 포함) | 761 ms | 720 ~ 847 | 18 | 761 ms | 18 |
| pub | STT 결과 → publish | 0 ms | 0 ~ 1 | 18 | 0 ms | 18 |
| net_ntp | publish → 받음 (NTP 시계) | 3 ms | -3 ~ 23 | 18 | 3 ms | 18 |
| net_rtt | publish → 받음 (RTT/2, 브로커 Nagle 이 섞일 수 있음) | 17 ms | 7 ~ 25 | 18 | 17 ms | 18 |
| wait | 받음 → MT 시작 (앞 발화 대기) | 0 ms | 0 ~ 0 | 18 | 0 ms | 18 |
| mt_first | MT 시작 → 첫 조각 | 1265 ms | 1247 ~ 2055 | 18 | 1265 ms | 18 |
| mt_clause | MT 시작 → 첫 구를 TTS 에 | 2347 ms | 1751 ~ 3962 | 18 | 2347 ms | 18 |
| tts_first | 첫 구 → TTS 첫 소리 | 3072 ms | 2266 ~ 4648 | 18 | 3072 ms | 18 |
| listen | 받음 → TTS 첫 소리 | 5402 ms | 4286 ~ 7288 | 18 | 5402 ms | 18 |
| total_ntp | 말 끝 → TTS 첫 소리 (NTP) | 6184 ms | 5047 ~ 8123 | 18 | 6184 ms | 18 |
| total_rtt | 말 끝 → TTS 첫 소리 (net 을 RTT/2 로) | 6190 ms | 5056 ~ 8133 | 18 | 6190 ms | 18 |
| mt_all | MT 시작 → 번역 끝 | 8393 ms | 5503 ~ 9996 | 18 | 8393 ms | 18 |
| out_start | TTS 첫 소리 → pw-cat 띄움 (그 뒤 앞 무음 0.2초) | 5 ms | 1 ~ 12 | 18 | 5 ms | 18 |
| out_extra | pw-cat 스트림 열기 + 장치 지연 + 끊김 (위 한계) | 1191 ms | 50 ~ 3813 | 18 | 1191 ms | 18 |
| offset | 듣는 쪽 시계 − 말하는 쪽 시계 (NTP − RTT/2) | -10 ms | -23 ~ -0 | 18 | -10 ms | 18 |
| audio_s | TTS 소리 길이 (s) | 6.18 s | 5.05 ~ 8.24 | 18 | 6.18 s | 18 |
| voiced_s | 그중 말소리 길이 (s) | 4.00 s | 3.52 ~ 6.04 | 18 | 4.00 s | 18 |

| ping (QoS 0) | 중앙값 | 범위 | n |
|---|---:|---:|---:|
| RTT (ms) | 25.6 | 10.1 ~ 4072.0 | 65 |
| 시계 차 (ms, 듣는 쪽 − 말하는 쪽) | -8.6 | -147.2 ~ 2018.0 | 65 |
| RTT (ms), RTT ≤ 중앙값×2 만 | 23.9 | 10.1 ~ 45.4 | 52 |
| 시계 차 (ms), RTT ≤ 중앙값×2 만 | -9.4 | -20.7 ~ 1.6 | 52 |

| 문장 | 정답 | STT (처음) | 번역 (처음) | 말 끝 → 첫 소리 중앙값 (NTP) | n |
|---|---|---|---|---:|---:|
| fleurs-ko01.wav | 오늘날 날개를 접을 수 없는 곤충은 잠자리와 파리밖에 없습니다 | 어느 날 날개를 접을 수 없는 곤충은 잠자리 리 아 파리밖에 없. | One day, the only insect that cannot fold its wings is a dragonfly or a fly. | 5374 ms | 3 |
| fleurs-ko02.wav | 하지만 여전히 새에는 공룡처럼 보이게 하는 것들이 많습니다 | 하지만 여전히 새해에는 공룡처럼 보이게하는 것들이 많습니다. | However, there are still many things that make people look like dinosaurs in the New Year. | 5167 ms | 3 |
| fleurs-ko03.wav | 교전이 발발한 직후 영국은 독일에 대한 해상 봉쇄를 시작한다 | 교전이 발한 직후 영국은 독일에 대한 해상 봉쇄 시작한다. | Immediately after the skirmish, Britain begins a naval blockade against Germany. | 6419 ms | 3 |
| fleurs-ko04.wav | 그래도 관계자의 조언을 듣고 모든 표지판을 지키고 안전 경고에 세심한 주의를 기울여야 합니다 | 그래도 관계자의 조언을 듣고 모든 표지판을 지키고 안전 경고에 세심한 주의를 기울여야합니다. | However, you must listen to the advice of the officials and follow all signs and pay close attention to safety warnings. | 5095 ms | 3 |
| fleurs-ko05.wav | 파리 사람들은 자기중심적이고 무례하고 오만하다는 평판이 있습니다 | 파리 사람들은 자기 중심 심적이고 무례하고 오만하다는 평판이 있습니다. | Parisians have a reputation for being self-centered, rude, and arrogant. | 7567 ms | 3 |
| ko42.wav | 콘크리트 타설이 끝나면 양생 기간 동안 그 구역에는 아무도 들어가지 않도록 표지판을 세워 주세요. | 홈크리트 타설이 끝나면 양생 기간 동안 그 구에 함 무로 들어가지 않도록 회 지 판을 해 주세요. | After the home concrete pouring is finished, please make sure that no one enters the mold during the curing period. | 7877 ms | 3 |

| 발언 | 문장 | stt | net_ntp | mt_clause | tts_first | total_ntp | out_extra | Wi-Fi 끊김 |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 1-1 | fleurs-ko01.wav | 770 | 0 | 2746 | 2266 | 5783 | 3015 | - |
| 2-1 | fleurs-ko02.wav | 721 | 5 | 2374 | 2926 | 6027 | 2195 | - |
| 3-1 | fleurs-ko03.wav | 830 | 23 | 2756 | 3245 | 6855 | 188 | - |
| 4-1 | fleurs-ko04.wav | 761 | 18 | 2321 | 2362 | 5462 | 3813 | - |
| 5-1 | fleurs-ko05.wav | 829 | 7 | 3962 | 3325 | 8123 | 108 | - |
| 6-1 | ko42.wav | 751 | 3 | 2988 | 4134 | 7877 | 50 | - |
| 7-1 | fleurs-ko01.wav | 725 | 3 | 1934 | 2385 | 5048 | 2744 | - |
| 8-1 | fleurs-ko02.wav | 720 | -3 | 1762 | 2614 | 5093 | 2564 | - |
| 9-1 | fleurs-ko03.wav | 834 | -2 | 2271 | 3317 | 6419 | 153 | - |
| 10-1 | fleurs-ko04.wav | 776 | 13 | 1767 | 2537 | 5095 | 3776 | - |
| 11-1 | fleurs-ko05.wav | 836 | 3 | 3444 | 3245 | 7529 | 72 | - |
| 12-1 | ko42.wav | 755 | 2 | 2602 | 4648 | 8009 | 50 | - |
| 13-1 | fleurs-ko01.wav | 725 | 2 | 1965 | 2683 | 5374 | 2620 | - |
| 14-1 | fleurs-ko02.wav | 743 | 3 | 1751 | 2668 | 5167 | 2324 | - |
| 15-1 | fleurs-ko03.wav | 833 | 6 | 2285 | 3218 | 6342 | 111 | - |
| 16-1 | fleurs-ko04.wav | 762 | -3 | 1761 | 2525 | 5047 | 3633 | - |
| 17-1 | fleurs-ko05.wav | 847 | 9 | 3464 | 3246 | 7567 | 64 | - |
| 18-1 | ko42.wav | 755 | 8 | 2614 | 4385 | 7762 | 108 | - |

Wi-Fi 끊김에 걸친 ping: #18 RTT 4072.0ms (ssafy-03 10:00:16.2~10:00:19.1), #19 RTT 1880.4ms (ssafy-03 10:00:16.2~10:00:19.1)
