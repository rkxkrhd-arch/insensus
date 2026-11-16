# device_b.py: 단말 입출력 객체. A 가 부르는 B 쪽 입구다 (S15P31E111-160 · -161 · -162 · -163 · -178 · -191)
#
# 계약이 정한 셋만 밖으로 낸다 (contract/events.py "B 객체" 절, MR !47 합의).
#   start(to_control)  처음 한 번. to_control 이 B → A 입구다
#   handle(event)      A → B 사건 하나. **받아서 큐에 넣고 바로 돌아온다**
#   close()            끝낼 때 한 번
# 셋 다 A 의 이벤트 루프 스레드에서 불린다. 그래서 handle 안에서 오래 걸리는 일을 하면
# 그동안 단말끼리 주고받는 메시지를 못 받는다.
#
# 돌려 보기 (backend/ 에서)
#   cd backend && python -m main --name ssafy-02 --mic                    # 진짜 마이크 → **단말에서**
#   cd backend && python -m main --name ssafy-02 --mic --mic-wav ko.wav   # 파일로 대신 → 노트북 WSL
#   cd backend && INTERP_PROFILE=pi python -m main --name ssafy-02 --mic --play   # + 받은 발화를 이어폰으로
#   INTERP_PROFILE=mock 을 붙이면 모델 없이 대본 문장이 나온다 (ai/src/interp/asr/mock.py)
#
# ⚠️ **윈도에서는 이 명령이 안 돈다.** 마이크 때문이 아니라 단말이 뜨는 자리에서 막힌다.
#    node.run 이 loop.add_signal_handler 를 조건 없이 부르는데(control/node.py:531), 윈도
#    asyncio 는 그 메서드를 안 갖는다 — windows_events.py 가 안 덮어써서 AbstractEventLoop 의
#    NotImplementedError 가 그대로 올라온다 (asyncio/events.py:598, CPython 3.13 원본 확인).
#    ℹ️ 윈도에서 **직접 돌려 본 것은 아니다.** 표준 라이브러리를 읽고 적는다.
#
# ⚠️ 그래서 **진짜 마이크는 단말(파이)에서 본다.** WSL 에서는 USB 오디오가 안 잡히고
#    윈도에서는 단말이 안 뜨므로, 노트북에서 할 수 있는 것은 --mic-wav 까지다.
#    윈도에서 마이크만 따로 보려면 단말 전체가 아니라 어댑터를 띄운다:
#      ..\.venv\Scripts\python -X utf8 -m device.audio_in     (audio_in.py 머리 참고)
#
# ---- -160·-161 이 하는 것: 마이크와 받아 적기 ----
#
#   마이크 열기 지시를 받으면 열고, 블록을 받아 적는 쪽에 먹이고, 문장이 확정될 때마다
#   Spoken 을 A 에 올린다. 무음이 한도에 닿으면 SilenceReached 를 한 번 올린다.
#   마이크 닫기 지시를 받으면 닫는다.
#
#   받아 적는 쪽은 device/asr_in.py, 무음을 재는 자리는 device/silence.py 다.
#   무음 시계는 문장과 **말소리**(VAD + 1초 크기 문턱)로 다시 센다 (-197, _heard_voice_at).
#   크기는 device/mic_meter.py 가 1초 단위로 세고, 마이크를 닫을 때 「소리 요약」 한 줄을 남긴다.
#
# ---- -162 · -178 이 하는 것: 번역과 재생 ----
#
#   받은 발화(재생 지시)를 옮겨 **화면에 자막으로 내리고**, 이어폰이 있으면 합성해 소리로도 낸다.
#   번역기·합성기는 밖(main.py)에서 만들어 받고, 각자 제 스레드가 올린다 - 파이에서 합성 모델만
#   올리는 데 3.8초라(2026-11-04 실측) 루프에서 올리면 그동안 MQTT 를 못 받는다. 마이크 작업
#   스레드와도 따로 둔다: 재생 한 건이 6초쯤이라(같은 날 실측) 한 줄에 세우면 마이크 열기가 밀린다.
#   ⚠️ 모델을 못 올려도 단말은 뜬다. 오류로 적고, 그 발화는 버린다 - 조용히 버리지 않는다
#
#   ⚠️ **번역은 재생에 안 묶인다** (-178). -162 까지는 한 스레드가 「옮기고 바로 합성」을 되풀이해서,
#      번역기가 다음 구를 내놓는 일이 **합성이 끝나야** 일어났다. 그러면 자막이 소리를 따라 늦는다.
#      2026-11-06 파이 ssafy-03 실측(문장 다섯 × 세 바퀴 = 조건마다 15건), 한 발화의 번역이 다 끝나는
#      시각이 **중앙 0.208초 ↔ 1.282초 · 최악 0.772초 ↔ 5.710초** 였다 - 내보내는 알맹이는 똑같다.
#      7.4배를 가른 것은 번역기가 아니라 **꺼내 가는 손**이다. 그래서 둘로 뗐다.
#
#     재생 스레드    번역기를 돌려 구가 나올 때마다 ① 화면에 자막을 밀고 ② 이어폰 스레드에 넘긴다
#     이어폰 스레드   넘어온 구를 합성해 이어폰에 넣는다
#
#   ⚠️ **번역기는 한 번만 돈다.** 화면용과 이어폰용으로 따로 돌리면 안 된다 - quickmt 의 translate 가
#      락 하나를 쥐어서 둘이 서로 기다린다. 한 번 돌려 **둘에게 나눠 준다** (티켓 4-1 · 5절).
#   ⚠️ **이어폰이 없어도 번역은 돈다.** --play 를 안 준 단말에는 합성기와 이어폰 스레드가 아예 없고,
#      재생 스레드만 돈다 - 자막은 그대로 흐른다 (티켓 완료 조건).
#
#   이어폰은 **합성 모델을 올린 뒤에** 연다 (-162 티켓 3-2). 표본율을 합성 모델이 정하는데
#   (Supertonic 44100) 단말의 USB 카드는 44100·48000 만 받는다. 목 합성기(24000)는 노트북에서는
#   열리고 단말에서만 안 열린다 - 그때도 단말은 뜨고, 오류로 적는다.
#
#   재생 지시 하나는 이렇게 간다 (device/play.py. tools/e2e_demo/listener.py 가 돌려 본 모양이다):
#     옮겨야 하면   번역 조각을 모은다 → 구가 둘 이상 되면 **앞 구를 바로 낸다** → 마지막 구는 남긴다
#     아니면        원문을 구로 나눈다
#     구마다        화면에 자막 한 줄 + 이어폰 스레드에 한 개. **다 옮기기를 기다리지 않는다**
#   ⚠️ 옮길지 말지는 지시(Play.translate)에 적힌 대로다. 여기서 언어를 견주지 않는다 (계약).
#   ⚠️ 틈(-162 티켓 3-3): 첫 구가 짧으면(소리 1.3초 아래) 둘째 구를 만드는 동안 통이 비어 1.3초쯤 쉰다.
#      ②「쌓인 소리가 모자라면 하나 더 만들고 시작」과 ③「그냥 둔다」 중 사람이 정할 일로 남아 있다.
#      둘 다 play.py 의 Speaking 에 있고 fill_first 하나로 바꾼다. 지금 기본은 ② - 긴 첫 구에는 손해가
#      0 이고 짧을 때만 첫 소리 2.4초를 더 써서 1.3초 틈을 없앤다 (play.py 머리의 파이 실측). 정해지면 고친다
#   한 번에 하나씩이다. 재생 큐와 적체 버리기는 다음 스토리다.
#
#   ⚠️ **중단 지시(StopPlay)는 여기서 받는다** (-178). 끼어들기가 오면 소리만이 아니라 **번역도**
#      멈춰야 한다 - 소리가 멎었는데 자막이 계속 흐르면 화면과 귀가 어긋난다. 멈추는 자리가 둘이다:
#      옮기던 발화(재생 스레드)와 소리 내던 발화(이어폰 스레드). 이어폰이 한 발화쯤 뒤처져 있어서
#      **그 둘이 다른 발화일 수 있다.** 그래서 둘을 따로 보고, 대기 중인 것도 같이 버린다 (_stop_play).
#
# ---- -163 이 하는 것: 화면 앱 ----
#
#   화면 앱(Chromium 키오스크)이 WebSocket 으로 붙는 자리를 들고 있는다. 안은
#   device/screen_ws.py 이고, 이 파일이 하는 일은 **들고 있다가 넘겨 주는 것**뿐이다.
#
#     A 에게서 받은 사건    handle() 이 하나도 빼지 않고 화면 서버에 넘긴다
#     받아 적은 문장        _on_text 가 A 에 올리면서 화면에도 올린다 (자기 발화 · 받아 적힌 글)
#     화면이 누른 것        화면 서버가 _send 로 올린다 - 받아 적은 문장과 **같은 입구**다
#     끝낼 때              close() 가 **맨 먼저** 화면을 닫는다 (아래 close 주석)
#
#   ⚠️ 스레드가 늘지 않는다. 화면 서버는 A 의 asyncio 루프 위에서 돈다.
#   ⚠️ 라우트(/ws)를 거는 것은 이 파일이 아니다. 화면 앱을 내주는 HTTP 서버가 main.py 에서
#      서므로 거기서 `device.screen.attach(app)` 로 단다.
#
# ---- -183 이 하는 것: 계측 줄 ----
#
#   --log 일 때만 말 끝 · STT 결과 · 마이크 · 번역 · 재생 줄을 쓴다. 꺼져 있으면 스레드도 안 늘고 재생 경로도 원래 함수 그대로다.
#   줄을 쓰느라 동작을 바꾸지 않는다. 재생 줄은 device/play_trace.py, 줄 모양은 contract/eventlog.py 다.
#   ⚠️ 말 끝은 문장이 확정된 뒤에야 안다. VAD 구간 끝(넣은 소리 기준 초)을 마지막 블록 시각에 맞춰 제 시계로 옮긴다 (_trace_spoken).
#   ⚠️ 첫 소리 · 재생 끝은 장치 스레드에서 시각만 찍고 적는 일은 스레드 하나(device-b-heard)가 한다 - 거기서 I/O 를 하면 소리가 끊긴다.
#   ⚠️ 번역 줄(mt_*)은 재생 스레드가, 합성 · 소리 줄(tts_* · play_*)은 이어폰 스레드가 쓴다 (-178 이 둘을 갈랐다).
#   ⚠️ 소리까지 못 간 발화는 dropped 한 줄로 끝낸다. 사유는 not_ready · no_lang · no_mt · play_error · no_audio
#      · stale(늦어서 소리만 건너뜀, -193) · stopped(끼어들기, -178) · ear_dead(죽은 출력을 닫으며 쌓인 소리를 버림, -204) 다.
#      끝내기(close)로 건너뛴 발화는 안 적는다.
#   ⚠️ 사람용 줄에도 원문을 안 쓴다. --log-text 일 때만 쓴다 (_shown, 2026-11-06 결정).
#
# 여기서 안 하는 것 (각각 다른 스토리다)
#   재생 큐 · 적체 버리기         한 번에 하나씩이다. 밀린 발화를 오래됐다고 버리는 규칙이 아직 없다
#   번역문을 세션 로그에          SQLite 쪽 스토리다. 화면에 내리는 데까지가 여기다
#   빈 결과 거르기              받아 적는 쪽이 이미 한다 (asr_in.py 머리)
#   모델을 단말에 깔기           지금은 저장소의 ai/src 를 경로에 끼워 쓴다 (asr_in.py 머리)
#   장치가 빠진 것을 알아채기     -218 부터 한다 (아래 "-218"). 마이크는 조용히 죽어서(뽑아도 예외가 발생하지 않는다)
#                            그 전에는 「블록 0개」를 경고로 남기는 데까지였다
#   다이얼로 메뉴 움직이기       화면 앱이 한다. 여기서는 스텝 · 누름을 화면 서버에 넘기는 데까지다 (-206)
#   설정 화면 LED(Local.SETUP)   화면 앱이 「설정 화면을 띄웠다」를 알려 줄 메시지가 없다
#
# ---- 상태 LED (S15P31E111-174) ----
#
# A 가 보낸 DeviceState 를 handle() 이 그대로 StatusLed.show() 에 건다. 색은 표(led_pattern.py)가 정한다.
# 설정 파일이 깨졌으면 main.py 가 config_error 로 알려 주고, start() 가 빨강 **점등**으로 건다.
# ⚠️ **1초마다 LED 가 살아 있는지 본다** (_check_led). 점멸은 gpiozero 가 제 스레드에서 돌려서,
#    거기서 예외가 나면 그 스레드만 죽고 우리 쪽엔 안 온다 (gpio_led.py check()). 상태가 와야
#    부르는 구조면 끊겨서 상태가 안 오는 동안 죽은 것을 영영 못 본다 - 빨강 점멸이 그 칸이다.
#    전용 스레드를 안 두고 **루프에 call_later 로 건다.** check() 는 핀에 쓰고 핀을 해제하므로
#    show() 와 같은 스레드여야 하는데(gpio_led.py 머리 "스레드 계약") 이 길이면 저절로 맞는다.
#    루프가 1초 알람을 얼마나 늦추나 단말에서 쟀다 - 번역·합성을 돌리는 동안 최대 3.5 ms (2026-11-05).
# ⚠️ 끝낼 때 1초 확인이 남아 있으면 안 된다. 닫은 LED 에 check() 는 거짓이라 다음 확인이 open() 으로
#    **닫은 LED 를 다시 켠다** (gpio_led.py close()). 그래서 _stop_led 가 알람을 취소하고 _led 를 비우며,
#    _check_led 도 _led 가 비었으면 아무것도 안 한다 - 둘 중 하나만 있어도 막힌다.
#
# ---- ⚠️ 마이크는 **작업 스레드**에서 연다 ----
#
# 계약(contract/events.py "B 객체")이 「느린 일은 B 가 제 스레드에서 한다」로 정했다.
# 2026-11-04 교육장 파이 실측(USB 카드, n=5): 처음 147.1 ms, 그 뒤 중앙값 30.0 ms.
# 루프에서 열면 발화마다 30 ms, 첫 발화에 147 ms 동안 MQTT 를 못 받는다.
#
# ⚠️ MicInput 은 open() 과 close() 를 **한 스레드에서만** 부르기로 되어 있다(락이 없다).
#    여기서는 그 한 스레드가 **작업 스레드**다 — 루프가 아니다. 루프 스레드는 큐에 넣기만 한다.
#
# ---- 스레드 열이 이 객체를 만진다 ----
#
#   루프 스레드        start · handle · close. 큐에 넣고 바로 돌아온다
#                    ⚠️ **화면 서버도 여기서 돈다** (-163) - WebSocket 처리기 · 화면마다 쓰는
#                      작업 · 1초 주기 전송. 스레드가 아니라 같은 루프 위의 작업들이다
#   작업 스레드        device-b. 받아 적는 모델 올리기 · 마이크 여닫기 · 받아 적는 쪽 start/stop
#   재생 스레드        device-b-play. 번역 모델 올리기 · 받은 발화를 옮겨 자막과 구를 낸다 (-162 · -178)
#   이어폰 스레드       device-b-ear. 합성 모델 올리기 · 이어폰 · 넘어온 구를 합성해 넣는다 (-178) · 죽은 출력 다시 열기 (-204)
#   소스 스레드        _deliver - 블록 하나를 세고 크기를 재고(-197) 받아 적는 쪽에 먹인다
#   받아 적는 쪽 스레드   _on_text - 문장 하나. 여기서 A 를 바로 부르면 안 된다
#   무음 재는 스레드     _on_silence - 한도에 닿았다 (device/silence.py)
#   gpiozero 스레드     버튼 on_press - 물리 버튼이 눌렸다 (-205). 핀 여닫기와 state_changed 는 루프 스레드다
#                     다이얼 on_rotate · on_select - A 로 안 가고 화면 서버로 간다 (-206, screen_ws.py 머리 "다이얼")
#   (--log 일 때만)     device-b-heard. 장치 스레드가 찍은 첫 소리 · 재생 끝을 줄로 쓴다 (-183)
#   (cards 를 줄 때만)   device-b-card. 카드 감시 - 빠짐·돌아옴. 이어폰 닫기·다시 열기 · PortAudio 목록 다시 읽기 (-218)
#
# ⚠️ **셋을 갈라 둔 이유가 서로 다르다.** 작업 스레드는 마이크를 여닫는 한 스레드여야 해서
#    (MicInput 에 락이 없다), 재생 스레드는 재생 한 건이 6초라 마이크 열기를 밀지 않으려고,
#    이어폰 스레드는 **합성이 번역을 붙잡지 않게** 하려고다 (위 7.4배). 합치면 그 이유가 깨진다.
#
# 아래 셋(받아 적는 쪽 · 무음 재는 · gpiozero 의 버튼 누름)이 A 에 넘기는 길은 _send() 하나다. to_control 이 loop.call_soon_threadsafe 로
# 넘긴다 (contract/events.py "스레드", control/device_link.py entry).
# ⚠️ gpiozero 의 다이얼(회전 · 누름)은 _send() 를 안 탄다 - A 로 안 가고 화면 서버로 간다 (screen_ws.py dial · select)
# 작업 스레드도 같은 _send() 로 장치 실패(DeviceFault)를 넘긴다 - 마이크 열기 · 모델 올리기 실패 (-187).
# **화면 서버도 같은 _send() 를 쓴다** - 화면이 누른 것이 받아 적은 문장과 한 입구로 나간다.
# 그쪽은 이미 루프 스레드라 call_soon_threadsafe 가 한 바퀴 돌 뿐이다.
#
# ---- 모델은 **켤 때** 올린다 ----
#
# 올리는 데 파이에서 **3.6 ~ 8.9초**다 (2026-11-04 실측. 가상환경과 파일 캐시에 따라 갈린다 -
# asr_in.py 머리에 셋을 다 적었다). 처음 발언권을 받을 때 올리면 **첫 발언이 그만큼 늦는다.**
# 회의 중에 첫 발언만 먹통인 것보다 켜는 데 오래 걸리는 쪽이 낫다.
# start() 가 큐에 「모델 올리기」를 먼저 넣고, 작업 스레드가 그것부터 처리한다. 큐가 FIFO 라
# 그 9초 안에 들어온 마이크 열기 지시는 모델이 올라간 뒤에 선다.
#
# ---- 지시가 지시를 따라잡는 자리 (조합표) ----
#
# 발언권이 승인되자마자 회수되면 열기와 닫기가 붙어서 온다. 지시 하나마다 스레드를 띄우면
# 그때 순서가 뒤집힌다 — 닫기가 먼저 끝나고 열기가 나중에 끝나면 **마이크가 열린 채로 남는다.**
# 그래서 작업 스레드는 **하나**이고 지시는 **FIFO 큐**로 간다. 루프가 넣은 순서가 그대로 선다.
#
#   먼저 온 지시        따라온 지시        끝난 자리
#   열기(1)           열기(1)           열림 1회. 같은 지시 두 번은 한 번과 같다 (멱등)
#   열기(1)           닫기              닫힘
#   열기(1)           닫기 · 열기(2)     열림(발언 2)
#   열기(1)           열기(2)           ⚠️ 1 을 닫고 2 로 다시 연다. A 는 닫기를 먼저 보내지만,
#                                      빠지더라도 두 발언이 한 개방을 나눠 쓰지 않게 한다
#   닫기              닫기              닫힌 채. 예외가 발생하지 않는다
#   (안 연 상태)       닫기              아무 일도 없다
#   열기(1)           close()           5초 안에 끝나고 마이크는 닫힌다 (아래 "끝내기")
#
# ⚠️ **축이 하나 더 있다 — 「열다 실패했나」.** 여는 데 실패하면 마이크는 안 열렸는데 받아
#    적는 쪽은 이미 돌고 있다(그쪽을 먼저 시작한다). 이 두 줄이 그 칸이고, 처음에 비어
#    있었다 (리뷰 1회차에서 나왔다).
#
#   열기(1) 실패       열기(2)           ⚠️ 1 을 **닫고** 2 로 연다. 안 닫으면 1 의 늦은 문장에
#                                      2 번이 붙는다 - 번호를 쥐고 있는 이유가 거꾸로 된다
#   열기(1) 실패       열기(1)           다시 열어 본다. 멱등은 **열려 있을 때** 무시하는 것이지
#                                      실패를 기억하는 것이 아니다
#
# ---- 조합표 ② : 재생 지시가 섞이는 자리 (-162 가 들어오며 생겼다) ----
#
# 위 표는 축이 **마이크 지시 하나**다. 재생 스레드가 생긴 뒤로 축이 둘이 됐는데 표가 안 늘었다.
# 그래서 먼저 **마이크 쪽과 재생 쪽이 무엇을 나눠 쓰나**를 셌다 — 훑어 보니 둘뿐이다.
#
#   _stopping   Event. close() 만 쓰고 다른 스레드는 읽기만 한다
#   _lang       화면에서 바꿀 수 있다 (-203, set_lang). **루프 스레드만 읽고 쓴다.** 마이크 쪽은 받아 적을
#               말의 언어, 재생 쪽은 도착 언어인데, 둘 다 루프 스레드가 지시를 받을 때 읽어 지시에 붙인다
#               (MicOpen → _commands, Play → _Incoming.lang). 그래서 다른 스레드가 이 칸을 안 본다
#   _voice      루프(set_voice)만 쓰고 _flush(받아 적는 쪽·타이머·루프) · _speak(이어폰) 는 읽기만 한다.
#               참조 하나라 락이 없다 (-211)
#
# 큐도(_commands · _plays · _speeches) 스레드도 갈라져 있다. _turn · _mic · _silence 는 마이크
# 쪽만, _mt 는 재생 쪽만, _ear · _tts 는 이어폰 쪽만 만진다 (_interrupt · _stop_play 만 예외인데,
# 래퍼의 cancel 은 다른 스레드에서 불러도 되는 것이 계약이다).
# ⚠️ -178 이 **셋째 묶음**을 더했다 - 쥔 발화를 적어 두는 칸(_now_playing · _now_speaking)과
#    발화마다 붙는 표(_Incoming.cancel · _Incoming.clauses)다. 그것만 _play_lock 이 감싼다.
#    -193 이 마지막으로 소리를 건너뛴 발화의 단말 번호(_skipped_sender)를 더했다. 같은 락 밑에 있다.
#
# **그래서 마이크 쪽과 겹치는 것은 상태가 아니라 시간 하나다 — 끝내기 시한.**
#
#   마이크 쪽            재생 쪽              끝난 자리
#   열기(1)             재생 중              둘 다 돈다. 서로 안 기다린다
#   열기 지시            모델 올리는 중        마이크가 먼저 열린다 (재생 모델 3.8초를 안 기다린다)
#   모델 올리는 중        재생 지시            재생이 먼저 간다 (받아 적는 모델 3.6초를 안 기다린다)
#   열기(1) + 재생 중     close()             ⚠️ **넷이 한 시한을 나눠 쓴다** (close 주석)
#   끝내는 중            재생 지시            안 튼다. 재생 스레드가 _stopping 을 보고 건너뛴다
#   (번역기 없음)        재생 지시            버린다. 꺼내 갈 스레드가 없다 (handle)
#
# ⚠️ 마지막 칸은 -162 가 알고 안 고친 자리였다 - 꺼내는 쪽이 없는데 _plays 에 쌓였다.
#    -178 에서 닫았다. 번역기가 없으면 자막도 소리도 날 수 없으므로 **넣지 않고 한 줄 적는다.**
#
# ---- 조합표 ③ : 끼어들기가 오는 자리 (-178 이 들어오며 생겼다) ----
#
# 축이 하나 더 늘었다 — **한 발화가 두 단계를 지난다.** 재생 스레드가 옮기고, 이어폰 스레드가
# 소리를 낸다. 이어폰이 한 발화쯤 뒤처질 수 있어서 **두 단계가 서로 다른 발화를 쥐고 있을 수 있다.**
# StopPlay 는 단말 번호 하나만 들고 오므로(계약), 그 번호가 어느 단계에 걸렸는지를 따로 본다.
#
#   옮기는 중    소리 내는 중   들어온 것      끝난 자리
#   A           A            StopPlay(A)   둘 다 멈춘다. mt·tts 에 cancel, 이어폰 통을 비운다
#   B           A            StopPlay(A)   **소리만** 멈춘다. mt.cancel 을 부르면 B 의 번역이 끊긴다
#   A           B            StopPlay(A)   **번역만** 멈춘다. tts.cancel·이어폰 비우기는 B 를 끊는다
#   -           -            StopPlay(A)   대기 중인 A 를 큐에서 버린다. 둘 다 없으면 아무 일도 없다
#   A           -            StopPlay(A)   번역을 멈추고, 이어폰이 나중에 꺼내도 바로 끝낸다
#                                         (멈춤 표가 **발화에 붙어 있다** - _Incoming.cancel)
#   -           -            StopPlay(A)   그 뒤 A 가 다시 말하면 **안 막는다.** 새 발화는 새 표다
#   끝내는 중     끝내는 중      StopPlay(A)   _stopping 이 이미 서 있다. 두 스레드가 다 건너뛴다
#   *           (A 를 건너뛰고  StopPlay(A)   이어폰 버퍼만 비운다. 건너뛰지 않았다면 A 의 다음 발화를 소리
#                쉬는 중)                    내는 중이었을 자리다 - 첫 줄과 같게 둔다 (_skipped_sender, -193)
#                                         ⚠️ tts.cancel 은 안 부른다. 합성 중인 것이 없다
#
# ⚠️ **표를 발화마다 둔 까닭.** 「지금 멈춤 상태인가」를 객체에 하나 두면, 멈춘 뒤에 온 그 사람의
#    **다음 발화**까지 같이 막힌다. 끼어들기는 발언권이 옮겨간 것이지 그 사람을 끊은 것이 아니다.
#
# ---- -191 이 하는 것: 오인식 의심 단어 밑줄과 확인 후 전송 ----
#
#   받아 적은 문장마다 suggest() 를 부른다 (interp.asr.suggest, main.py 가 용어집으로 만들어 준다).
#   의심 단어가 없으면 지금처럼 바로 보낸다. 있으면 **Spoken 을 보류하고** 말한 사람 화면에 밑줄과
#   후보를 올린 뒤, 화면 명령이나 타이머를 기다린다 (screen_ws.py 머리 "오인식 의심 단어 밑줄").
#
#   suggest.pick    고른 후보로 고쳐 보내고, (들은 말, 고른 용어, 언어) 를 picked 콜백에 넘긴다
#   suggest.touch   타이머를 처음부터 다시 잰다. **한 문장에 한 번만** (아래 "-201")
#   suggest.keep    원래 문장을 보낸다
#   타이머 만료       hold_s 동안 명령이 없으면 원래 문장을 보낸다
#
# ---- -201 이 더한 것: 정해졌다는 알림 · 보류 시간 · touch 상한 ----
#
#   suggest.done    보류가 풀리는 순간(_release) 말한 사람 화면에 한 번 {localId, text, by}
#                   by 는 pick · keep · timeout · end. 넷이 _release 를 부르는 넷과 같다 (_BY)
#                   ⚠️ _flush(실제로 나감)가 아니다. 앞 문장이 보류 중이면 Spoken 은 더 늦게 나가는데,
#                      화면에 필요한 것은 「더는 못 고친다」이다
#   holdSec         밑줄 있는 utterance 에 hold_s 를 싣는다. 화면이 남은 시간 막대를 그릴 때 쓸 값이다
#                   (이승현님 제안). ⚠️ 지금 화면 앱은 이 칸을 안 읽는다 - 막대가 아직 없다
#                   touch 로 다시 잴 때는 새 값을 안 보낸다. 화면이 처음 누른 때 막대를 hold_s 로 되돌린다
#   붙은 화면 없음    보류하지 않는다 (_suspects). 고를 사람이 없는데 붙잡으면 그 문장과 뒤 문장이 hold_s 만큼 늦을 뿐이다
#   touch 상한       한 문장에 touch 는 1회만 받는다. 두 번째부터는 버리고 타이머는 그대로 간다.
#                   화면 덮개는 suggest.done 이 15초 안 오면 스스로 닫는다 (frontend sessionStore.tsx
#                   SUGGEST_GIVEUP_MS). 한 문장이 **정해지기까지**(suggest.done) 가장 긴 시간이 hold_s × 2 라 5초여도
#                   그 안에 든다. ⚠️ 실제로 나가는 것(Spoken)은 더 늦을 수 있다 - 앞 문장 보류에 막히면 그 보류만큼
#                   더 기다린다 (아래 "보류한 문장 뒤의 문장도 기다린다"). 덮개는 suggest.done 으로 닫히므로 상관없다
#                   화면도 처음 누를 때 한 번만 보내기로 했지만(이승현님 11/09) 여기서 그것에 기대지 않는다
#
#   ⚠️ 화면에 utterance 보다 suggest.done 이 먼저 닿으면 안 된다. 그래서 _on_text 가 screen.spoken 을
#      **_out_lock 안에서** 부른다 - 락 밖이면 그 사이에 끝내기 · 타이머가 _release 를 돌 수 있다
#
# ⚠️ **hold_s 가 0 이면 이 기능 전체가 꺼진다** - suggest() 도 안 부르고 화면에 밑줄도 안 싣는다.
#    단말 기본값은 5초다 (HOLD_S, S15P31E111-201 에서 켰다). 화면 앱이 밑줄을 못 그리는 판과 같이 켜면
#    밑줄 있는 문장만 아무 표시 없이 hold_s 만큼 늦게 나간다 - 화면 덮개는 S15P31E111-199 로 들어갔다.
#
# ⚠️ **보류한 문장 뒤의 문장도 기다린다.** 밑줄 없는 문장이 앞질러 나가면 상대는 순서가 뒤집힌 말을
#    듣는다. 그래서 보낼 문장을 받은 순서대로 _outbox 에 줄 세우고, **앞에서부터** 결정된 것만 보낸다.
#    밑줄 없는 문장도 앞에 보류 문장이 있으면 그만큼 늦는다.
#
# ⚠️ 보류해 둔 사이 발언이 끝나도 B 는 안 가린다. 늦게 보낸 문장을 보낼지는 지금처럼 A 가 정한다
#    (아래 "발언 번호", control/device_link.py KEPT) - 본인 반납이면 나가고, 진행자 회수면 버려진다.
#
# 조합표 ④ : 보류한 문장 하나에 오는 것 (스레드가 셋이다 - 받아 적는 쪽 · 타이머 · 루프)
#
#   먼저 온 것     뒤에 온 것      끝난 자리
#   pick          타이머 만료      pick 으로 한 번 나간다. 만료는 보류 목록에 없어 지나간다
#   타이머 만료     pick            원래 문장으로 한 번 나간다. pick 은 「이미 보냈다」로 적고 버린다
#   touch         옛 타이머 만료    옛 타이머가 cancel 전에 이미 떴어도, 지금 타이머가 아니라 지나간다
#   pick          pick            앞의 것만. 뒤의 것은 「이미 보냈다」
#   touch         touch           앞의 것만 타이머를 다시 건다. 뒤의 것은 버리고 적는다 (머리 "-201" touch 상한)
#   (틀린 pick)    -              버리고 적는다. 보류는 그대로고 타이머가 원래 문장을 보낸다
#   보류 중        close()         보류한 문장을 **그대로** 순서대로 보낸다. 이때 A 로 가는 길은 아직 산다
#   close() 뒤     새 문장          보류하지 않고 바로 보낸다 (받아 적는 쪽이 끝내며 내는 늦은 문장)
#
#   ⚠️ close() 때 보류 문장을 **버리면 안 된다.** 처음에 버렸는데, 그 뒤 asr.stop() 이 내는 늦은 문장은
#      그대로 나가서 **앞 말이 빠지고 뒷말만 가는** 회차가 생겼다 (리뷰에서 나왔다). 보낼지는 A 가 가린다
#
#   결정과 보내기를 **_out_lock 하나 밑에** 둔다. 둘을 가르면 두 스레드가 각자 꺼낸 문장을 순서를
#   바꿔 보낼 수 있다. _send 는 call_soon_threadsafe 로 넘기기만 하고 돌아오므로 락 안에서 불러도 된다.

# ---- -204 가 하는 것: 이어폰 출력이 죽으면 다시 연다 ----
#
# 이어폰은 띄울 때 한 번 열고 회의 내내 둔다 (F-03-R4). 2026-11-09 17:07~17:14 실기에서 그 사이 카드를
# 뺐다 꽂자 두 단말 다 소리가 안 났다. 스트림은 죽었는데(콜백이 멎었다) 우리는 몰랐고, 버퍼에 쌓기만 했다.
# 버퍼가 10.1초에서 안 줄자 -193 이 그 길이를 지연으로 읽어 그 뒤 소리를 전부 건너뛰었다 (20회).
#
#   죽음      PortAudio 가 콜백을 EAR_DEAD_S 넘게 안 불렀다 (DeviceSink.stalled_s). 살아 있으면 무음이라도
#             20ms 마다 달라고 한다 - 버퍼 길이는 쉬는 동안 0 이라 죽음을 못 가른다
#   언제 보나  이어폰 스레드가 재생할 발화를 꺼냈을 때 (_revive_ear). ⚠️ 그래서 한 발화 **중간에** 죽으면 그 발화 나머지는
#             버려지고 다음 발화부터 난다. -218 부터는 감시 스레드가 카드 빠짐·돌아옴에 맞춰 먼저 닫고 연다 (아래 "-218").
#             이 자리는 감시가 못 본 회차(카드는 그대로인데 콜백이 멎었다 · 감시가 없는 회차)를 받는 그물로 남는다
#   닫기      쌓인 소리를 버리고 abort 로, 시간 제한(EAR_ABORT_S) 안에서. 닫기는 이 스레드만 시작한다 -
#             PortAudio 호출만 따로 띄운 스레드(ear-abort)가 해서 C 안에서 막혀도 이 스레드는 시간이 차면 돌아온다
#   다시 열기  같은 출력 객체로 연다. 열기 전에 카드를 본다 (CardWatch, -200). 없으면 다음 재생 때 다시 본다.
#             다른 번호로 돌아왔으면 감시 스레드가 PortAudio 목록을 다시 읽는다 (-218). 그 전에 열면 CardWatch 가
#             「목록을 다시 읽어야 열린다」를 한 줄 적는다. 자막은 계속 간다
#   -193      죽은 출력의 버퍼는 지연으로 안 센다 (_too_late). 꺼낸 뒤 _revive_ear 가 그 버퍼를 버린다
#
# ---- -218 이 하는 것: 오디오 장치가 빠지고 돌아오는 것을 늘 본다 ----
#
# -200 · -204 는 **열 때 · 다음 재생 때** 알았다. 11/10 1회차(ssafy-01)에서 그 틈이 셋 보였다 (1회차 보고서 「부족했던 점」 5):
# 빠진 시각이 백엔드 로그에 없다 · 이어폰이 54.9 ~ 408.1초 죽은 채였다 · 카드가 없는 동안 한 코어 100%.
# 감시 스레드(device-b-card)가 alsa_card.CardMonitor 로 0.25초마다 보고 한 줄씩 적는다 (줄 모양은 alsa_card.py 머리 - -220 과의 약속).
#
#   빠짐     화면 device.info audio=missing (screen_ws.py 머리 "오디오 장치")
#            이어폰을 바로 닫는다 (_shut_ear, abort). 쌓인 소리는 버린다 - -204 의 죽은 출력 닫기와 같다
#            작업 스레드에 「빠짐」을 넣는다 → 마이크가 열려 있으면 A 에 DeviceFault(mic_lost) 를 알리고 닫는다 (_lose_mic).
#            A 는 device_fault 로 반납한다 - 열다 실패한 때(-187)와 같은 길이다. 화면 앱은 그 사유로 끝난 발언에
#            「마이크(USB 오디오) 연결을 확인하세요」를 띄운다 (-202, frontend sessionStore.tsx faultEnded - 코드로만 봤다)
#   돌아옴   화면 audio=ok
#            PortAudio 목록이 그 번호를 모르면(다른 번호로 돌아왔다) 다시 읽는다. 열린 스트림이 0개일 때만 (_reload_portaudio).
#            다시 읽은 뒤에도 목록이 모르면 열지 않고 다음 읽기에서 또 읽는다 - 그 목록으로 열면 HDMI 로 떨어진다 (!137 리뷰)
#            이어폰을 다시 연다 (_reopen_ear). 다음 재생을 안 기다린다. 기본 장치로 열렸으면 닫고 다시 해 본다
#            끝내는 중(_stopping)이면 둘 다 안 한다 - Pa_Terminate 가 sounddevice 의 atexit 와 겹치면 안 된다
#            둘 다 REOPEN_TRY_S 동안 읽을 때마다 다시 해 본다 (_card_tick) - 목록에 뜬 직후에는 장치 파일 권한이 아직 안
#            붙어 열기가 실패할 수 있다고 봤다 (udev. 파이에서 안 쟀다)
#   마이크   돌아와도 미리 안 연다. 발언마다 여는 것이라 다음 MicOpen 에서 연다
#            ⚠️ 그런데 마이크도 **같은 PortAudio 목록**에서 이름으로 찾는다. 그래서 목록을 「안다」고 칠 때 그 카드의 입력
#               쪽까지 떴는지 본다 (-241, _reload_portaudio). 재생 쪽만 뜬 목록으로 이어폰을 열면 못 다시 읽는다
#   ⚠️ 띄울 때 못 연 이어폰(self._ear 가 None)은 돌아와도 안 연다 - -204 와 같다 (_revive_ear 독스트링).
#      **USB 카드가 없어서** 못 연 것은 다르다 (-240, 아래)
#
# ---- -240 이 하는 것: 카드 없이 켠 단말도 나중에 꽂으면 소리가 난다 ----
#
# 11/13 ssafy-02: 14:54 카드 없이 켰다 → 이름으로 못 찾아 기본 장치(HDMI)로 열다 「Sample format not supported」.
# 15:07 카드를 꽂았다. 마이크는 다음 발언에서 열렸는데 이어폰은 _ear 가 None 이라 16:33 까지 「소리를 못 낸다」였다.
#   띄울 때   USB 카드가 없어서 못 열었으면(이름으로 못 찾아 기본 장치로 떨어졌다 · CardGoneError) 닫힌 EarOutput 을
#             _ear 에 둔다 (_ear_awaits_card). 카드를 보는 회차에만 그런다 - 안 보면 열어 줄 쪽이 없다
#   돌아옴    감시 스레드가 그것을 연다 (_reopen_ear). 재생 때는 안 열어 본다 (_revive_ear) - 카드가 없는 동안
#             재생마다 기본 장치를 열다 막히는 일을 되풀이하지 않게
#   기본 장치로 열려 있었으면(모니터가 소리를 받는 단말) 돌아온 때 닫는다 (_leave_default_output). 열린 스트림이 있으면
#             PortAudio 목록을 못 다시 읽고 소리도 HDMI 에 남는다. 닫은 뒤 위 길로 USB 카드에 다시 연다
#
# ⚠️ 한 코어 100% 는 **우리 파이썬 고리가 아니다.** 빠진 카드에 열린 스트림이 남으면 PortAudio 의 C 콜백 스레드가 쉬지 않고
#    돈다 (alsa_card.py 머리 「한 코어 100%」 - 근거 행과 시각). 카드가 돌아와도 안 멎고 스트림을 닫아야 멎는다. 그래서 빠지면
#    다음 재생을 안 기다리고 닫는다. 감시 스레드는 읽을 때마다 POLL_S 동안 잠들고, 카드가 없는 동안에는 열어 보지 않는다 -
#    다시 열기 · 다시 읽기는 돌아온 뒤 REOPEN_TRY_S 안에서만 한다.
#
# 잠금 순서 (감시 · 작업 · 재생 · 이어폰 · 받아 적는 쪽 · 장치 스레드)
#   _ear_lock → PortAudio.lock      이어폰 열기 · 목록 다시 읽기. _ear_lock 은 감시 · 이어폰 스레드만 쥔다
#   _ear_lock → EarOutput._lock     닫을 때 통을 비운다 (close_dead → stop)
#   _play_lock → EarOutput._lock    (-178 · -193 그대로) 재생 · 이어폰 · 루프 스레드
#   PortAudio.lock                  작업 스레드가 마이크를 열 때(DeviceSource.start) 쥔다. 쥔 채로 다른 락을 안 잡는다
#   ⚠️ 거꾸로 잡는 자리가 없어야 한다. _play_lock 을 쥔 채 _ear_lock · PortAudio.lock 을 잡지 않는다 (_too_late · _stop_play 는
#      EarOutput 만 본다). 감시 스레드는 _play_lock · _out_lock 을 안 잡는다. 받아 적는 쪽(_on_text)은 _out_lock 만 쥔다
#   ⚠️ 장치 콜백(PortAudio 의 C 스레드)에서는 I/O 를 안 하고 위 두 락(_ear_lock · PortAudio.lock)을 안 잡는다. 이어폰 콜백이
#      쥐는 것은 통 락(EarOutput._lock) 하나다. 줄을 쓰는 일은 다른 스레드가 한다 (-183 device-b-heard 와 같은 규칙)
#   ⚠️ self._ear 를 바꾸는 것은 여전히 이어폰 스레드뿐이다 (_open_ear · _close_ear). 감시 스레드는 같은 EarOutput 을 닫고 연다
#
# ---- 발언 번호는 A 가 준 것을 그대로 돌려준다 ----
#
# 마이크를 닫은 뒤에도 하던 문장 하나가 온다(D-32). asr.stop() 이 받아 적는 쪽의 작업
# 스레드를 기다리는 동안 A 가 다음 발언 상태를 받으면, **A 가 붙이는 번호가 다음 발언의
# 것이 된다.** MicOpen.turn 을 그대로 실어 보내면 이 일이 없다 (contract Spoken.turn).
# 그래서 _turn 은 asr.stop() 이 **돌아온 뒤에** 지운다 (_stop_mic).
#
# 그 늦은 문장을 보낼지 말지는 A 가 가린다 — 본인 반납·시간 초과면 보내고, 회수 넷(진행자
# 회수·끼어들기·끊김·세션 종료)이면 버린다 (D-32 · F-04-R4, control/device_link.py KEPT).
#
# ---- 끝내기 ----
#
# 단말은 끝내라는 신호를 받고 **5초 안에** 스스로 끝나야 한다. 아니면 강제로 종료된다.
# close() 는 작업 스레드에 끝내라고 넣고 _JOIN_S 만큼 기다린다. 그 안에 안 끝나면
# **조용히 지나가지 않고 오류로 남긴다** — 무엇을 하다 못 끝냈는지도 같이 적는다.
# 작업 스레드는 데몬이다. join 이 시간 초과해도 프로세스가 그 스레드 때문에 멈춰 있지 않게.
#
# ⚠️ 작업 스레드가 **모델을 올리는 중**이면 못 기다린다 (파이 3.6~8.9초 > _JOIN_S 2.0). 켠 직후
#    Ctrl+C 를 누르는 회차가 그것이다. 오류 한 줄을 남기고 나가고, 데몬이라 프로세스는 끝난다.

import asyncio
import collections
import logging
import queue
import threading
import time
import uuid

from contract.eventlog import EventLog, Stage, utt_key
from contract.events import (ButtonPress, DeviceFault, DeviceState, FaultKind, LangChanged, MicClose, MicOpen, Play,
                             SessionEnded, SessionStarted, SilenceReached, Spoken, StopPlay)
from device import alsa_card
from device.asr_in import AsrInput
from device.audio_in import BLOCK_BYTES, BLOCK_FRAMES, SAMPLE_RATE, DeviceSource, MicInput
from device.audio_out import CHANNELS, OUTPUT_NAME_HINTS, SAMPLE_WIDTH, CardGoneError, DeviceSink, EarOutput
from device.led_pattern import Local, Role
from device.log_gate import LogGate
from device.mic_meter import MicMeter
from device.play import Speaking, stream_clauses
from device.play_trace import PlayTrace, mt_pieces
from device.screen_ws import ScreenServer
from device.silence import SilenceWatch

_log = logging.getLogger(__name__)

# 작업 스레드가 끝나기를 기다리는 시간. 단말에 주어진 5초 안에 든다.
# 파이 실측 2026-11-04: 마이크를 연 채로 끝내도 0.06초다.
_JOIN_S = 2.0
# 재생·이어폰 두 스레드를 **합쳐** 기다리는 시한. 따로 주면 합이 단말에 주어진 5초에 닿는다.
# ⚠️ 이어폰 스레드: Supertonic 은 cancel() 을 받아도 **지금 만들던 구는 끝까지 만든다**
# (2026-11-04 2호기: 구 하나 1.0~1.4초. 래퍼의 콜백 중단이 안 먹는다 - ai 쪽에서 볼 일). 그래서 구 사이에서
# 멈추는데, 긴 구(60자, 소리 3초쯤)는 CPU 가 붐빌 때 2초를 넘길 수 있다.
# 끊을 때 PUBACK 을 기다리는 1초(node.run)를 더해도 5초 안이다.
_PLAY_JOIN_S = 3.5
# 재생 스레드 몫. ⚠️ **제 몫만** 준다 - 남은 전부를 주면 뒤의 이어폰 스레드가 굶는다
# (무음 재는 스레드에 _SILENCE_JOIN_S 를 따로 둔 것과 같은 까닭). 이쪽은 번역기에 cancel 을
# 걸고 구 사이에서 나오면 끝이라 짧다. 모델을 올리는 중이면 못 기다리고 오류 한 줄이 남는다
_MT_JOIN_S = 1.0
# 이어폰 스레드가 다음 구를 기다리며 한 번에 자는 시간. 자고 일어나 **끝내기·끼어들기 표**를 본다.
# ⚠️ 그냥 get() 으로 막으면 번역이 늦어지는 동안 둘 중 어느 표도 못 본다
_CLAUSE_WAIT_S = 0.2
# 받은 때부터 들리기 시작할 때까지의 지연이 이 값을 넘을 발화는 **소리만** 건너뛴다 (S15P31E111-193).
# 0 이하면 안 건너뛴다. 지연 = 받은 지 지난 시간 + 이어폰 버퍼에 남은 소리 길이. 큐 대기만 보면 안 된다 -
# write() 가 안 기다려서 백로그는 큐가 아니라 이어폰 버퍼에 쌓인다 (파이 실측 11/08: 큐 대기 48개 중 46개가 0초).
# 8초면 평소에는 안 건너뛴다 - 문장 사이 쉼 0초로 16개를 보낸 파이 실측(이 판정 식으로 다섯 번)에서
# 들린 발화의 지연 최대가 4.95 ~ 5.55초였다. 가장 큰 5.55초에서 2.45초 남는다.
# ⚠️ 여유분은 판단이다 - 말 길이를 한국어 합성 길이로 가정했다
STALE_S = 8.0
# 장치가 소리를 이만큼 안 가져가면 이어폰 출력이 죽은 것으로 본다 (S15P31E111-204, 머리 "-204").
# 살아 있는 출력은 20ms(audio_out.BLOCK_MS)마다 가져간다 - 2초면 100번을 거른 것이다.
# ⚠️ 판단이다. 멀쩡한 출력이 붐빌 때 콜백이 얼마나 늦는지는 안 쟀다. 잘못 걸리면 쌓인 소리를 버리고 다시 연다
EAR_DEAD_S = 2.0
# 죽은 출력을 닫을 때 기다리는 시간. 넘기면 그 스트림을 버려 두고 **다시 열지 않는다** (_revive_ear) -
# PortAudio 가 C 안에서 막힌 채로 같은 카드를 또 열면 그것도 C 쪽 사고 자리다. 끝내기 시한(_PLAY_JOIN_S) 안에 든다
EAR_ABORT_S = 1.0
# 오디오 장치가 돌아온 뒤 PortAudio 목록 다시 읽기 · 이어폰 다시 열기를 되풀이해 보는 시간 (S15P31E111-218, 머리 "-218").
# 감시 스레드가 읽을 때마다(0.25초) 한 번씩이라 많아야 20번이다. 넘기면 접고 다음 재생 때 -204 가 다시 본다.
# ⚠️ 판단이다. 카드가 목록에 뜬 뒤 장치 파일을 열 수 있기까지 걸리는 시간은 파이에서 안 쟀다
REOPEN_TRY_S = 5.0
# 감시 스레드 몫. 이어폰을 닫는 중(abort, 많아야 EAR_ABORT_S)이면 못 기다린다 - 데몬이고, 이어폰 스레드가
# _close_ear 에서 _ear_lock 으로 그 일이 끝나기를 기다린다. 끝내기 표(_stopping)를 보고 더는 열지 않는다
_CARD_JOIN_S = 0.3
# 무음 재는 스레드 몫. Event 앞에 서 있어 바로 끝나지만, on_reached 안에서 막히면 여기까지다.
# ⚠️ 이 값을 안 두고 「남은 시한 전부」를 주면, 그 스레드가 막혔을 때 **작업 스레드가 0초를
#    받는다** - 마이크를 안 기다리고 나가는데 로그는 2.0초 기다린 것처럼 적힌다
_SILENCE_JOIN_S = 1.0
# 표시를 적는 스레드 몫. 큐 앞에 서 있어 바로 끝난다. 못 끝나도 데몬이라 프로세스는 끝난다
_HEARD_JOIN_S = 0.2
# 밑줄 있는 문장을 보내기 전에 기다리는 시간 (S15P31E111-191). 화면 명령이 오면 그때 보낸다.
# 처음 정한 값은 3초였다(차서영님 요청 · 11/06). 2026-11-09 단말 화면(480×320 저항막)에서 덮개로 시연해 보니
# 3초는 읽고 고르기에 짧아 5초로 바꿨다. touch 를 한 번 받으면 다시 재므로 한 문장이 정해지기까지 가장 긴 시간은 10초다
# (머리 "-201" touch 상한). 0 이면 기능 전체가 꺼진다 (머리 "-191")
HOLD_S = 5.0

# 설정 화면의 목소리 이름(control/settings.py VOICES) → Supertonic 3 목소리 번호 (F1~F5 = 0~4, M1~M5 = 5~9).
# 2026-11-09 열 개를 들어 보고 여성 F3 · 남성 M4 로 골랐다 (기업연계 정리/tts-voices).
VOICE_SID = {"female": 2, "male": 8}
# _release 가 받는 까닭(로그에 적는 한글) → 화면에 보내는 suggest.done 의 by (머리 "-201")
_BY = {"고름": "pick", "그대로": "keep", "시간 초과": "timeout", "끝내기": "end"}
# 세션 로그 몫 (S15P31E111-192). 다른 스레드를 다 세운 **뒤에** 따로 준다 - 그 스레드들이 끝나면서
# 남기는 행(늦게 끝난 번역문 · 끝내기로 내보낸 보류 문장)까지 큐에 들어간 다음이어야 한다.
# 재생·이어폰 합 3.5 + PUBACK 1초 + 이것 0.3 = 4.8초로 단말에 주어진 5초 안이다.
# 평소에는 큐에 몇 행만 남아 있어 금방 끝난다. 못 끝내면 남은 행만 잃고 앞 행은 커밋돼 있다
_LOG_JOIN_S = 0.3
# 상태 LED 가 살아 있는지 보는 간격 (S15P31E111-174, 머리 "상태 LED")
LED_CHECK_S = 1.0
# ⚠️ 0.06초는 **받아 적는 쪽이 없던 때** 값이라 다시 쟀다. 지금은 끝내면서 asr.stop() 이
#    남은 구간을 확정한다. 2026-11-04 교육장 파이(sensevoice): 말하는 중 close() 가
#    **0.07초 · 0.20초**, 진짜 마이크를 연 채로 **0.00초**. _JOIN_S(2.0) 안에 넉넉히 든다.
#    ⚠️ **안 재 본 자리가 아직 남았다** - 쉬지 않고 15초를 넘겨 말해 음성 인식이 긴 구간을
#       확정하는 중에 끝내는 경우다. 그때 asr.stop() 이 얼마나 잡는지는 모른다 (같은 날 노트북에서
#       그 구간 인식에 2.5초가 걸린 적이 있다). 넘으면 오류 한 줄이 남고 재생 스레드 몫이 준다.


class _Signal:
    """작업 스레드에 보내는 표. 사건과 섞이지 않게 사건이 아닌 것으로 둔다.

    repr 을 이름으로 둔다 — 작업 스레드가 예외를 적을 때 「무엇을 하다」가 보이게.
    """

    def __init__(self, name):
        self._name = name

    def __repr__(self):
        return self._name


_STOP = _Signal("끝내기")
_LOAD = _Signal("모델 올리기")
_CARD_GONE = _Signal("오디오 장치 빠짐")  # 감시 스레드 → 작업 스레드. 마이크는 작업 스레드만 여닫는다 (-218)


class _Outgoing:
    """A 에 보낼 문장 하나. 보류 중이면 타이머를 들고 있다 (머리 "-191").

    ready 가 참이 될 때까지 _outbox 앞에서 뒤의 문장을 막는다. 밑줄 없는 문장은 처음부터 참이다.
    """

    __slots__ = ("turn", "lang", "text", "local_id", "suspects", "timer", "ready", "session", "touched")

    def __init__(self, turn, lang, text, local_id, suspects, session=None):
        self.turn = turn
        self.session = session  # 이 문장의 발언(MicOpen)을 받은 때의 세션 번호 (session_log.py 머리 "세션 번호")
        self.lang = lang
        self.text = text
        self.local_id = local_id
        self.suspects = suspects  # 보류한 문장만 목록이다. 아니면 None
        self.timer = None
        self.ready = suspects is None
        self.touched = False  # touch 를 이미 한 번 받았다 (머리 "-201" touch 상한)


def _log_pick(heard, term, lang):
    """picked 를 안 줬을 때. 세션 로그에 남기는 것은 이것과 따로 DeviceB 가 한다 (_on_suggest)."""
    _log.info("후보를 골랐다 (%s): %r → %r", lang, heard, term)


class _Incoming:
    """재생 지시 하나가 두 단계를 지나는 동안 들고 다니는 것.

    루프 스레드가 만들어 _plays 에 넣고, 재생 스레드가 꺼내 옮기면서 구를 clauses 에 넣고,
    이어폰 스레드가 _speeches 에서 꺼내 그 구를 합성한다. 셋이 **같은 객체**를 본다.

    seq      화면이 이 발화의 원문 줄에 매긴 번호. 번역 자막이 **같은 번호**를 가리켜야 한다
             (screen_ws.py handle). 원문을 내리다 터진 회차에서는 None 이고, 그때는 자막을 안 보낸다
    received 받은 시각 (time.monotonic). 이어폰 스레드가 들리기까지의 지연을 잴 때 쓴다 (STALE_S)
    lang     도착 언어. 루프 스레드가 받은 때 정한다 (-203). 재생 · 이어폰 스레드는 DeviceB._lang 을 안 읽는다
    cancel   끼어들기로 이 발화를 멈춰라. **발화마다 하나**다 - 객체에 하나 두면 그 사람의
             다음 발화까지 막힌다 (머리 조합표 ③)
    clauses  재생 스레드 → 이어폰 스레드. 구가 하나씩 들어오고 **None 이 끝**이다.
             ⚠️ 크기를 안 막는다. 막으면 이어폰이 느릴 때 번역이 거기서 멈춰 자막이 같이 늦는다 -
                떼어 놓은 까닭이 그것이다. 한 발화에 구가 최악 4개라(티켓 2-2) 쌓여도 작다
             ⚠️ **아무도 안 꺼내 가는 때가 있다** (-193). 이어폰 스레드가 늦은 발화로 보고 소리를 건너뛰면
                (DeviceB._too_late) 재생 스레드는 그래도 구를 끝까지 넣고, 그 구는 객체와 같이 버려진다.
                크기를 막으면 재생 스레드가 그 발화에서 **영영 멈춘다** - 위 까닭에 하나가 더 붙는다
    utt      계측 줄의 발화 키 (contract/eventlog.py utt_key). 계측이 꺼져 있으면 None (-183)
    cmd_ns   받은 시각 (time.monotonic_ns). play_start 줄의 from_cmd_ms 를 여기서 잰다. 꺼져 있으면 None
    """

    __slots__ = ("play", "seq", "received", "cancel", "clauses", "session", "utt", "cmd_ns", "lang")

    def __init__(self, play, seq, session=None, utt=None, cmd_ns=None, lang=None):
        self.play = play
        self.seq = seq
        # 도착 언어. 옮기면 받은 때의 내 언어, 안 옮기면 원문 언어 (DeviceB.handle). None 이면 내 언어를 모른다
        self.lang = lang
        self.session = session  # 받은 때의 세션 번호. 번역문 행이 이 번호로 남는다 (session_log.py 머리)
        self.utt, self.cmd_ns = utt, cmd_ns
        self.received = time.monotonic()  # 루프 스레드가 handle(Play) 에서 만든다 - 그때가 받은 때다
        self.cancel = threading.Event()
        self.clauses = queue.Queue()


class DeviceB:
    """단말 입출력. A 가 start · handle · close 셋으로만 부른다.

    source 를 안 주면 실제 마이크(DeviceSource)다. 노트북 시험에서는 WavSource 를 준다.
    transcriber 를 안 주면 **받아 적지 않는다** — 마이크만 보는 회차다. 단말을 띄우는
    main.py 는 늘 준다 (device/asr_in.py make_transcriber).
    mt 를 안 주면 **받은 발화를 안 옮긴다** - 자막도 소리도 안 난다. 주면 재생 스레드가 선다.
    tts 를 안 주면 **소리만 안 난다** - 자막은 그대로 흐른다 (--play 없는 판). 주면 이어폰 스레드가 더 선다.
    ⚠️ tts 만 주면 안 된다. 구를 내는 쪽이 재생 스레드라 받을 것이 없다 - start() 가 끄고 적는다.
    sink 는 표본율을 받아 AudioSink 를 돌려주는 함수다. 안 주면 실제 이어폰(DeviceSink)이다.
    노트북 시험에서는 WavSink 를 만드는 함수를 준다. 함수인 이유: 표본율을 합성 모델을 올린 뒤에야 안다.
    lang 은 이 단말 사용자의 언어다. **두 쪽이 같이 쓴다** - 받아 적는 쪽에 넘기는 말의 언어이고
    (Spoken.lang 으로 돌아온다), 받은 발화를 옮길 때는 도착 언어다 (설정 파일 D-33, main.py 가 준다).
    화면에서 고르면 다시 띄우지 않고 바뀐다 (set_lang, S15P31E111-203). 받아 적기는 다음 발언부터,
    옮기기는 다음에 받는 발화부터다.
    device_no · role · configured 는 화면에 내리는 값이라 ScreenServer 에 그대로 넘긴다 (device.info).
    suggesters 는 언어 → 의심 단어를 찾는 것(interp.asr.suggest.Suggester) 사전이다. 받아 적힌 문장의 언어로
    고른다 - 화면에서 언어를 바꾸면 그 언어 것이 쓰인다 (-203). 의심 단어가 있으면 hold_s 초 동안 보내기를 보류한다.
    그 언어 것이 없으면 그 언어 문장은 밑줄 없이 바로 간다.
    hold_s 가 0 이면 밑줄 기능이 꺼진다. picked 는 후보를 고르면 (들은 말, 고른 용어, 언어) 로 불린다 -
    **루프 스레드**에서 불리니 오래 걸리는 일을 하면 안 된다 (머리 "-191").
    session_log 는 대화 기록(device/session_log.py SessionLog)이다. 안 주면 기록하지 않는다.
    ⚠️ 받은 것을 **close() 가 닫는다** - 다른 스레드가 남긴 마지막 행까지 넣은 뒤에 닫아야 해서다.
    """

    def __init__(self, source=None, *, transcriber=None, lang=None, mt=None, tts=None, glossary=None,
                 suggesters=None, hold_s=HOLD_S, picked=None,
                 split=None, sink=None, fill_first=True, device_no=None, role=None,
                 configured=False, session_log=None, buttons=None, led=None, config_error=False,
                 voice=None, log=None, cards=None, portaudio=None, card_wait=None, card_clock=None):
        self._source = source if source is not None else DeviceSource()
        # 카드 감시 (S15P31E111-218, 머리 "-218"). cards 는 /proc/asound 를 읽는 것(alsa_card.ProcCards)이다 - main.py 가
        # 진짜 장치를 쓰는 회차에만 준다. 안 주면 감시 스레드가 없다 (시험 · WAV 회차). 시험은 같은 모양의 가짜를 준다
        self._cards = cards
        self._card_monitor = None
        # PortAudio 목록 다시 읽기와 열린 스트림 수 (alsa_card.PortAudio). 시험은 가짜를 준다
        self._portaudio = portaudio if portaudio is not None else alsa_card.PORTAUDIO
        # 감시 스레드의 박자와 시계 (alsa_card.CardMonitor wait · now). 안 주면 POLL_S 마다 자고 time.monotonic 이다.
        # 시험은 한 번씩 읽게 하는 것과 가짜 시계를 준다 - 실제 시간에 기댄 시험이 바쁜 CI 에서 흔들렸다 (!137 1차)
        self._card_wait = card_wait
        self._card_now = card_clock if card_clock is not None else time.monotonic
        # 돌아온 카드와 다시 해 볼 시한 (Card, _card_now 시각). 감시 스레드만 만진다 (_on_card · _card_tick)
        self._card_back = None
        self._card_reloaded = False  # 돌아온 뒤 PortAudio 목록을 맞췄다 (다시 읽었거나 그럴 일이 없었다)
        self._card_gate = LogGate()  # 「목록을 다시 못 읽었다」. 읽을 때마다 다시 해 보므로 누른다
        # 계측 로그. A 와 같은 EventLog 하나를 쓴다 (main.py). 안 주면 쓰지 않는 것이고 원문도 사람용 줄에 안 쓴다
        self._log = log if log is not None else EventLog(device_no)
        self._tracing = self._log.enabled
        # (받은 블록 수, 그 시각). 소스 스레드가 쓴다. 계측이 켜져 있을 때만. 받아 적는 쪽 스레드가 읽는다
        # ⚠️ 한 칸에 묶는다. 따로 읽으면 그 사이에 블록이 와서 말 끝이 블록 하나(20 ms)만큼 틀린다
        self._last_block = (0, 0)
        self._heard = queue.SimpleQueue()  # 장치 스레드가 찍은 (표, 시각). _heard_work 가 적는다
        self._heard_thread = None
        self._fill_first = fill_first  # 첫 소리 시작 규칙. 참이면 티켓 3-3 의 ②, 거짓이면 ③ (play.py)
        self._lang = lang  # 이 단말 사용자의 언어. 받아 적을 때도 옮길 때도 이것이다 (독스트링)
        self._split = split  # 글을 구로 나누는 함수 (interp.tts.split_clauses). 번역 조각을 모아 끊을 때 쓴다
        self._make_sink = sink if sink is not None else DeviceSink
        self._ear = None  # 이어폰 스레드만 바꾼다. 합성 모델을 올린 뒤 _open_ear 가 채운다
        # 이어폰을 열고 닫는 일 (S15P31E111-218). 이어폰 스레드(-204 다시 열기)와 감시 스레드(-218)가 같이 하므로 이 락 하나로
        # 가른다. 잠금 순서는 머리 "-218" - 이것을 쥔 채 PortAudio.lock · EarOutput._lock 을 잡을 수 있고 거꾸로는 안 된다
        self._ear_lock = threading.Lock()
        self._late_error = None  # _too_late 가 락 밑에서 받은 예외. 이어폰 스레드만 건드린다 (_ear_work 가 적는다)
        # 죽은 이어폰 출력 다시 열기 (-204, _revive_ear). -218 부터 감시 스레드도 _ear_lock 을 쥐고 만진다
        self._ear_stuck = False  # 죽은 출력을 닫다 시간이 찼다. 그 뒤로는 다시 열지 않는다
        # 띄울 때 USB 카드가 없어서 못 열었다 (-240). 카드가 돌아오면 감시 스레드가 열고 내린다. _ear_lock 안에서만 바꾼다
        self._ear_awaits_card = False
        self._reopen_gate = LogGate()  # 「다시 못 열었다」를 누른다. 재생마다 다시 열어 본다
        # 번역·재생 (S15P31E111-162 · -178). **스레드가 둘이고 서는 조건이 다르다.**
        #   번역기(mt)가 있으면   재생 스레드가 선다. 받은 발화를 옮겨 **자막**을 내린다
        #   합성기(tts)도 있으면  이어폰 스레드가 더 선다. 그 구를 합성해 **소리**를 낸다
        # 그래서 --play 를 안 준 단말(합성기 없음)에서도 자막은 그대로 흐른다 (머리 "-162 · -178")
        self._mt, self._tts, self._glossary = mt, tts, glossary
        # 이 단말 사용자가 고른 목소리 이름 (device.json voice, 없으면 None). 보내는 문장마다 Spoken.voice 로 싣고,
        # 목소리가 안 실려 온 발화를 낼 때도 쓴다. set_voice 가 루프 스레드에서 바꾼다 - 참조 하나라 락이 없다
        self._voice = voice
        self._voice_default = None  # 합성기의 기본 목소리 번호(ai 설정). 합성기를 올린 뒤 이어폰 스레드가 적는다
        self._play_thread = None
        self._ear_thread = None
        # ⚠️ **큐 둘과 쥔 것 둘을 락 하나 밑에 모은다.** queue.Queue 를 쓰면 안 된다 -
        #    꺼내는 일과 「내가 쥐었다」를 적는 일이 갈라져서, 그 **사이에** StopPlay 가 끼면
        #    큐에도 없고 쥔 것도 아닌 발화가 생긴다. 끼어들기가 그 발화만 조용히 지나친다.
        #    창이 마이크로초라 눈에 안 띄는데, 틀렸을 때 나는 것이 하필 이 스토리의 완료 조건
        #    (「멈춘 뒤 자막이 더 안 흐른다」)이다. 꺼내기와 적기를 한 자리에 묶는다
        self._play_lock = threading.Lock()
        self._plays = collections.deque()  # 루프 → 재생 스레드. _Incoming 이 들어간다
        self._speeches = collections.deque()  # 재생 → 이어폰 스레드. 같은 _Incoming 이 들어간다
        self._plays_ready = threading.Condition(self._play_lock)
        self._speeches_ready = threading.Condition(self._play_lock)
        self._now_playing = None  # 재생 스레드가 옮기는 중인 _Incoming
        self._now_speaking = None  # 이어폰 스레드가 소리 내는 중인 _Incoming
        # 이어폰 스레드가 마지막으로 소리를 건너뛴 발화의 단말 번호. 다음 것을 꺼내면 지운다 (_take).
        # 건너뛰고 쉬는 중에 그 사람 끼어들기가 오면 버퍼를 비우는 데 쓴다 (_stop_play, 머리 조합표 ③).
        # ⚠️ 발화(_Incoming)째 들고 있지 않는다 - 그러면 아무도 안 꺼내 가는 구(clauses)가 다음 발화까지 남는다
        self._skipped_sender = None
        # 이어폰 통에 마지막으로 소리를 넣은 발화의 단말 번호 (S15P31E111-242). 합성이 끝나도 그 소리는 통에 남아
        # 더 들린다 (11/16 ssafy-02 회수 뒤 1.5초). 쉬는 중에 그 사람 StopPlay 가 오면 통을 비우는 데 쓴다 (_stop_play)
        # ⚠️ **실제로 넣은 발화만** 적는다 (_speak). 못 넣고 끝난 발화(예외 · 늦어서 건너뜀 · 이어폰 없음)를 적으면
        #    통에 든 앞사람 소리를 그 사람 것으로 알고 비운다 (!153 리뷰 2). 통을 비우면 지운다
        self._sounding = None
        self._drop_gate = LogGate()  # 「이어폰이 없어 소리를 못 낸다」를 누른다. 발화마다 쌓이지 않게
        # ⚠️ **둘을 가른다.** 「번역기를 아예 안 받았다」(루프 스레드)와 「받았는데 못 올렸다」
        #    (재생 스레드)는 손대는 자리가 다르다 - 앞은 띄운 명령, 뒤는 모델 파일이다.
        #    한 그릇에 담으면 먼저 난 쪽이 뒤의 것을 눌러 버린다
        self._no_mt_gate = LogGate()  # 「번역기를 안 받아 받은 발화를 버린다」
        self._mt_gate = LogGate()  # 「번역기가 안 올라가 옮길 발화를 버린다」
        self._mic = MicInput(self._source, self._deliver)
        self._asr = AsrInput(transcriber) if transcriber is not None else None
        # 무음을 재나. ⚠️ **_asr 로 가르면 안 된다** - _asr 를 비우는 자리가 **둘** 있는데
        #    (start() 가 언어를 못 받았을 때 · 모델을 못 올렸을 때) 그 둘은 마이크가 돌면서
        #    글자만 안 나오는 회차라 **무음 신호를 보내야** 한다. 그 회차는 발언이 열릴 때
        #    장치 실패(DeviceFault)도 알리지만(_open_mic), 그것이 A 에 못 닿으면 남는 것이
        #    무음 신호뿐이다. 둘 다 없으면 그 사람이 발언권을 쥔 채 회의가 멈춘다.
        #    여기서 가르는 것은 「애초에 받아 적을 생각이 없는 회차인가」다 - 마이크만 보는
        #    진단 회차(transcriber 를 안 준다)에서는 글자가 날 수 없어, 걸면 한도마다 신호가
        #    나가 말하는 중에 발언권을 뺏는다. -160 도 그 회차에서는 무음 반납을 안 했다.
        #    그래서 **만들 때 정해지고 안 바뀐다.**
        self._watch_silence = transcriber is not None
        # 발언 중 소리 크기를 1초 단위로 센다 (-197). 무음 시계의 크기 문턱과 「소리 요약」 줄에 쓴다
        self._meter = MicMeter(voice_at=self._vad_voice_at)
        # ⚠️ 무음 시계는 문장만이 아니라 **말소리**로도 다시 센다 (-197, device/silence.py 머리).
        #    말소리 = VAD 가 말로 봤고 **그리고** 1초 크기가 문턱 이상 (_heard_voice_at)
        self._silence = SilenceWatch(self._on_silence, voice_at=self._heard_voice_at)
        self._commands = queue.Queue()
        self._thread = None
        self._stopping = threading.Event()
        self._doing = None  # 작업 스레드가 지금 하는 일. close() 가 시간 초과 때 적는다
        # B → A 입구. 받아 적은 문장(Spoken) · 무음 신호(SilenceReached) · 장치 실패(DeviceFault)가 이리로 나간다.
        self._to_control = None
        # --- 아래는 작업 스레드와 소스 스레드만 건드린다 ---
        self._turn = None  # 열려 있는 개방의 발언 번호. 닫혀 있으면 None
        # (발언 번호, 그 MicOpen 을 받은 때의 세션 번호) (S15P31E111-192). _turn 과 같이 서고 같이 지운다 - 늦은 문장도 받는다.
        # ⚠️ **튜플 하나로 둔다.** 둘을 따로 두면 받아 적는 쪽 스레드가 한쪽만 바뀐 짝을 읽는다 (asr.stop() 이 시한을
        #    넘겨 그 스레드가 아직 도는 사이 다음 발언이 열리는 회차). 참조 하나는 한 번에 바뀐다
        self._opened = None
        self._opened_at = None
        # 이번 개방에서 문장이 나온 시각들 (-197). 받아 적는 쪽 스레드가 더하고, 무음 신호 줄과 소리 요약이 읽는다
        self._said_at = []
        self._blocks = 0  # 이번 개방에서 받은 블록 수. 누계가 아니다
        # ⚠️ steps=(1,) · every=0 으로 좁힌다. 이 LogGate 는 소리를 읽는 콜백 안에서 쓰인다.
        #    1·10·100 으로 벌리면 그 I/O 가 다시 입력을 흘린다 (MicInput._consumer_gate 와 같은 자리).
        self._block_gate = LogGate(steps=(1,), every=0)
        # 「USB 사운드카드를 못 찾았다」를 누르는 LogGate. 마이크는 발화마다 여닫으므로
        # 안 누르면 카드가 빠진 채 회의가 도는 동안 발화 한 번에 한 줄씩 쌓인다.
        #
        # ⚠️ 카드가 빠지면 **줄이 둘** 나간다 — DeviceSource 도 제 LogGate 로 「이름 조각에
        #    걸리는 장치가 없다」를 적는다(audio_in.py). 겹치는 것을 알고 둔다. 둘이 말하는
        #    것이 다르기 때문이다: 저쪽은 **고르다 못 찾았다**, 이쪽은 **그래서 무엇으로
        #    열렸나**(이름, 또는 이름조차 못 읽어 입력 장치가 아예 없다). 교육장에서 카드를
        #    뽑고 보니 저쪽 줄만으로는 「기본 입력 장치로 연다」로 읽혀, 없는 장치가 있는 것처럼
        #    보였다 (2026-11-04 대조군). 한 줄로 합치려면 audio_in 쪽을 고쳐야 하는데
        #    그건 이 티켓이 아니다.
        self._device_gate = LogGate()
        # 「루프가 닫혀 못 넘겼다」를 누르는 LogGate. 끝내는 중에는 남은 문장이 여럿 올 수 있다
        self._send_gate = LogGate()
        # 「화면에 알리다 터졌다」를 누르는 LogGate. 한 번 터지면 사건마다 터질 수 있다
        self._screen_gate = LogGate()
        # 화면 앱이 붙는 자리 (S15P31E111-163). **B 가 들고만 있고** 안은 device/screen_ws.py 다.
        # ⚠️ 라우트(/ws)를 다는 것은 밖이다 - 화면 앱을 내주는 HTTP 서버가 main.py 에서 서므로,
        #    거기서 `device.screen.attach(app)` 로 단다. A 는 이 칸을 모른다 (계약은 셋뿐이다)
        self.screen = ScreenServer(device_no, role, lang, configured=configured,
                                   silence_elapsed=lambda: self._silence.elapsed_s, log=self._log)
        # 오인식 밑줄 (S15P31E111-191). _outbox · _held · _out_closed 와 문장마다 붙은 타이머는
        # _out_lock 을 잡고서만 만진다 (머리 "-191" 조합표 ④). suggesters · hold_s · picked 는 만들 때 정해지고 안 바뀐다
        # ⚠️ 언어마다 하나씩 들고 있는다 (-203). 화면에서 언어를 바꿔도 새로 만들지 않는다 - 용어집을 다시 읽는 일이 없다
        self._suggesters = dict(suggesters or {})
        self._hold_s = hold_s
        self._picked = picked if picked is not None else _log_pick
        self._suggest_gate = LogGate()  # 「suggest() 에서 예외가 발생했다」. 문장마다 쌓이지 않게
        self._out_lock = threading.Lock()
        self._outbox = collections.deque()  # A 에 보낼 문장. 받은 순서대로다
        self._held = {}  # local_id → 보류 중인 _Outgoing. 화면 명령이 이것으로 찾는다
        self._out_closed = False  # close() 뒤에는 보류하지 않는다
        # 대화 기록 (S15P31E111-192). 행을 만드는 자리는 넷이다 - handle(받은 원문) · _play(번역문) ·
        # _flush(내 발화) · _on_suggest(고른 후보). 세션 시작·끝은 handle 이 넘긴다
        self._session_log = session_log
        # 지금 열린 세션 번호. 루프 스레드만 바꾼다 (handle). 세션 로그와 계측 줄이 같이 읽는다 (_session)
        self._session_id = None
        self._device_no = device_no  # 내 발화 · 고른 후보 행의 sender
        self._record_gate = LogGate()  # 「기록을 큐에 못 넣었다」
        # 물리 버튼 · 다이얼 (S15P31E111-205 · -206). buttons 는 GpioInput 을 만드는 함수다 - main.py --gpio 가 넘긴다
        # (가짜 B 와 같은 모양, control/fake_b.py). open · close · state_changed 는 루프 스레드에서만 부른다
        # (device/gpio_in.py 머리 "스레드 계약")
        self._make_buttons = buttons
        self._buttons = None
        self._status = None  # 마지막으로 받은 DeviceState.status. 바뀔 때만 버튼을 0.3초 막는다
        # 상태 LED (S15P31E111-174, 머리 "상태 LED"). led 는 StatusLed 를 만드는 함수다 - main.py --gpio 가 넘긴다.
        # 여닫기 · show · check 는 전부 루프 스레드에서 부른다 (gpio_led.py 머리 "스레드 계약")
        self._make_led = led
        self._led = None
        # role 이 None 이면(시험에서 안 준 회차) 참여자로 둔다. StatusLed 에 None 을 그대로 주면
        # 「설정의 role 이 틀렸다」로 적는데, 그건 설정 오류가 아니다
        self._led_role = role if role is not None else Role.PARTICIPANT
        self._config_error = config_error  # 설정 파일이 깨졌다 (main.py 가 read_config 결과로 준다)
        self._led_loop = None
        self._led_timer = None  # 다음 _check_led 알람 (asyncio.TimerHandle)
        self._led_gate = LogGate()  # 「LED 를 다루다 예외가 발생했다」. 1초마다 부르므로 누른다

    # ---- 계약이 정한 셋 (A 의 루프 스레드에서 불린다) ----

    def start(self, to_control):
        """처음 한 번. 작업 스레드를 띄우고 모델을 올리라고 넣는다."""
        self._to_control = to_control
        # 화면이 누른 것은 받아 적은 문장과 **같은 입구**로 A 에 간다. 밑줄 명령만 B 안에서 끝난다
        self.screen.start(self._send, self._on_suggest)
        if self._make_buttons is not None and self._buttons is None:
            # 누름은 gpiozero 스레드에서 불린다. _send 가 to_control 로 루프에 넘긴다.
            # 뜻(요청 · 취소 · 반납)은 A 가 상태로 정하므로 intent 를 안 붙인다 (contract/events.py ButtonPress)
            # 다이얼은 A 를 안 거치고 화면으로만 간다 (-206). 화면 서버가 루프에 넘긴다
            # ⚠️ GpioInput 하나가 버튼 · 다이얼 · 다이얼 누름 핀을 한 번에 연다. 콜백이 없어도 핀은 연다
            self._buttons = self._make_buttons(on_press=lambda: self._send(ButtonPress()),
                                               on_rotate=self.screen.dial, on_select=self.screen.select)
            self._buttons.open()  # 핀을 못 열어도 예외가 안 난다. 빠진 것은 GpioInput 이 로그에 남긴다
        self._start_led()
        if self._thread is not None:
            return  # 두 번 불러도 스레드는 하나다
        if self._asr is not None and self._lang is None:
            # 받아 적는 쪽에 넘길 언어가 없다. 그대로 두면 발언마다 래퍼가 예외를 일으킨다.
            # ⚠️ 여기서 멈추지는 않는다 - 마이크와 재생은 멀쩡하다. 끄고 한 번 크게 적는다
            _log.error(
                "언어(lang)를 안 받아서 받아 적기를 끈다. 글자가 안 나오므로 발언권이 열릴 때마다 "
                "A 에 장치 실패를 알려 바로 반납된다 - main.py 가 주는 값이다"
            )
            self._asr = None
        self._silence.start()
        if self._asr is not None:
            # ⚠️ 스레드를 띄우기 **전에** 넣는다. 큐가 FIFO 라, 이 뒤에 루프가 넣는 마이크
            #    열기 지시는 모델이 올라간 뒤에 선다 (머리 "모델은 켤 때 올린다")
            self._commands.put(_LOAD)
        self._thread = threading.Thread(target=self._work, name="device-b", daemon=True)
        self._thread.start()
        if self._tts is not None and self._mt is None:
            # ⚠️ 구를 내는 쪽이 재생 스레드라, 번역기가 없으면 이어폰 스레드는 받을 것이 없다.
            #    조용히 안 울리면 「이어폰을 꽂았는데 소리가 안 난다」를 카드부터 의심하게 된다
            _log.error("합성기만 받았다. 구를 내는 쪽이 번역 스레드라 소리가 안 난다 - 번역기도 같이 줘야 한다")
            self._tts = None
        if self._mt is not None:
            self._play_thread = threading.Thread(target=self._play_work, name="device-b-play", daemon=True)
            self._play_thread.start()
        if self._tts is not None:
            self._ear_thread = threading.Thread(target=self._ear_work, name="device-b-ear", daemon=True)
            self._ear_thread.start()
            if self._tracing:
                self._heard_thread = threading.Thread(target=self._heard_work, name="device-b-heard", daemon=True)
                self._heard_thread.start()
        if self._cards is not None:
            # 맨 뒤에 띄운다. 빠짐이 오면 작업 스레드 큐에 넣고 화면에 알리는데, 둘 다 위에서 섰다 (머리 "-218")
            self._card_monitor = alsa_card.CardMonitor(OUTPUT_NAME_HINTS, self._on_card, cards=self._cards,
                                                       on_tick=self._card_tick, name="device-b-card",
                                                       wait=self._card_wait, now=self._card_now)
            self._card_monitor.start()

    def set_voice(self, voice):
        """이 단말의 목소리 이름을 바꾼다 (설정 화면 → /api/config voice, VOICE_SID 의 키). 루프 스레드에서 불린다.

        **다음에 보내는 문장부터** Spoken.voice 에 실려 듣는 단말이 그 목소리로 낸다. 합성기 번호는 여기서 안 건드린다 -
        발화마다 이어폰 스레드가 고른다 (_speak). 그래서 합성기가 없는 단말(--play 없음)에서도 뜻이 있다.
        """
        self._voice = voice

    def handle(self, event):
        """A → B 사건 하나. 큐에 넣고 바로 돌아온다. 여는 일은 작업 스레드가 한다.

        ⚠️ **사건을 하나도 빼지 않고 화면 서버에도 넘긴다.** 거기서 가리는 쪽이 낫다 -
           화면에 무엇이 필요한지를 두 자리(여기와 screen_ws)에서 따로 세면 한쪽만 늘어난다.
           화면과 상관없는 것(마이크 지시)은 거기서 조용히 지나간다.

        ⚠️ **화면을 먼저 부른다** (-178). 화면이 발화에 매긴 seq 를 받아 큐에 같이 넣어야
           번역 자막이 **같은 줄**을 가리킨다 (screen_ws.py handle). -163 까지는 큐가 먼저였다.
        ⚠️ **화면 쪽 예외를 여기서 막는다.** -162 까지 이 메서드는 큐에 넣기만 해서 예외가 날
           수 없었는데, 화면 서버가 들어오면서 **보낼 값을 만드는 일**이 이 안에서 돌게 됐다.
           A 쪽에는 이것을 감싸는 자리가 없어서(control/node.py consume), 그대로 올려 보내면
           화면 하나 때문에 **루프가 끝나고 MQTT·마이크·발언권이 같이 죽는다.**
           화면이 안 그려지는 것과 단말이 꺼지는 것은 다르다.
           순서를 바꾼 뒤에도 그 말이 서야 한다 - 터져도 seq 만 None 이 되고 **아래 큐는 그대로
           간다.** 자막 없이 소리만 나는 회차이지 마이크·재생이 멎는 회차가 아니다.
        """
        utt = cmd_ns = None
        if self._tracing and isinstance(event, Play):
            # ⚠️ 키를 **여기서** 만든다. 받을 때의 세션으로 묶는다 - 꺼낼 때는 세션이 이미 바뀌었을 수 있다 (contract "세션 시작 · 종료").
            #    끝난 세션의 남은 발화는 A 가 StopPlay 로 버리게 한다 (-242)
            # ⚠️ 화면보다 먼저 적는다. play_cmd 는 B 가 받은 시각이다
            utt, cmd_ns = utt_key(self._session_id, event.turn, event.sender, event.index), time.monotonic_ns()
            self._log.event(Stage.PLAY_CMD, utt, translate=event.translate)
        seq = None
        try:
            seq = self.screen.handle(event)
        except Exception:
            if self._screen_gate.fail():
                _log.exception("화면에 알리다 예외가 발생했다: %s", self._brief(event))
        match event:
            case MicOpen():
                # ⚠️ 세션 번호를 **여기서**(루프 스레드, 받은 때) 붙인다. 작업 스레드가 꺼낼 때 읽으면 그사이
                #    세션이 끝나거나 바뀔 수 있다 - 모델을 올리는 동안(파이 3.6~8.9초) 지시가 큐에서 기다린다
                # ⚠️ 받아 적을 언어도 여기서 붙인다 (-203). 발언권을 받은 뒤 화면에서 언어를 바꿔도 이 발언은
                #    받은 때의 언어로 받아 적는다 - 「발언 중이면 다음 발언부터」다
                self._commands.put((event, self._session(), self._lang))
            case MicClose():
                self._commands.put(event)
            case SessionStarted(session_id):
                self._session_id = session_id
                if self._session_log is not None:
                    self._session_log.started(session_id)
            case SessionEnded(session_id):
                if self._session_id == session_id:
                    self._session_id = None  # 다른 번호의 끝이면 그대로 둔다 (session_log.py ended 와 같다)
                if self._session_log is not None:
                    self._session_log.ended(session_id)
            case Play():
                # 받은 때의 세션이 그 발화의 세션이다. A 가 지금 세션으로 걸러서 넘기고
                # (control/receive_filter.py #2), 세션이 바뀌면 사건마다 끝에 먼저 알린다 (control/node.py consume → link.sync)
                session = self._session()
                self._record("heard", session, sender=event.sender, turn=event.turn, idx=event.index,
                             lang=event.lang, text=event.text)
                if self._mt is None:
                    # 꺼내 갈 스레드가 없다. 쌓아 두면 회의 내내 늘기만 한다 (머리 조합표 ②)
                    if self._no_mt_gate.fail():
                        _log.warning("번역기가 없어 받은 발화를 버린다 - 자막도 소리도 안 난다: [%s] %s",
                                     event.sender, event.text)
                    # ⚠️ 원문 줄은 **바로 위에서 이미 나갔다** (willTranslate=true). 닫아 주지 않으면
                    #    그 줄이 회의 내내 「번역 중」으로 남는다 (_close_subtitle)
                    self._close_subtitle(event, seq, stopped=False)
                    self._log.event(Stage.DROPPED, utt, reason="no_mt")
                else:
                    # 도착 언어를 **받은 때** 정한다 (-203). 옮길지(translate)는 A 가 받은 때의 내 언어로 판정했다.
                    # 재생 스레드가 꺼낼 때 읽으면, 그사이 화면에서 언어를 바꾼 회차에 판정과 도착 언어가 어긋난다
                    lang = self._lang if event.translate else event.lang
                    self._hand(self._plays_ready, self._plays, _Incoming(event, seq, session, utt, cmd_ns, lang=lang))
            case StopPlay(sender):
                # 끼어들기. 루프 스레드에서 멈춤 표를 세우고 래퍼에 전하기만 한다.
                # ⚠️ **여기도 경계를 세운다.** 이 안에서 이어폰·래퍼를 건드리는데, 올려 보내면
                #    위 독스트링이 막으려던 그대로 **루프가 끝나고 MQTT·마이크가 같이 죽는다.**
                #    끼어들기 한 번 때문에 단말이 꺼지면 안 된다
                try:
                    self._stop_play(sender)
                except Exception:
                    _log.exception("끼어들기를 처리하다 예외가 발생했다: %s", sender)
            case DeviceState(status):
                # ⚠️ DeviceState 를 받는 case 는 **이 하나뿐이어야 한다.** match 는 처음 맞는 것만 돌아서,
                #    둘로 나누면 뒤의 것(버튼 막기 또는 LED)이 조용히 안 돈다
                # 상태가 **바뀐** 직후 0.3초 누름을 안 받는다 (가짜 B 와 같은 규칙, control/fake_b.py).
                # 같은 상태가 다시 오면 막지 않는다 - 계약이 「같은 값이 다시 와도 결과가 같게」다
                if status != self._status and self._buttons is not None:
                    self._buttons.state_changed()
                self._status = status
                # 상태 LED (머리 "상태 LED"). 같은 값이 다시 와도 StatusLed 가 핀을 안 건드린다 - 매번 넘긴다
                self._led_call(lambda led: led.show(event))
            case _:
                pass  # 나머지는 위 화면 서버가 받았다

    def set_lang(self, lang):
        """화면에서 고른 언어로 바꾼다 (S15P31E111-203). **루프 스레드**에서 불린다. 바꿨으면 True.

        부르는 곳은 화면 앱의 PUT /api/config 하나다 (device/rest_api.py, main.py 가 잇는다). 값 검사는 거기서 한다.
        계약의 셋(start · handle · close) 밖이다 - A 가 아니라 화면 쪽이 부른다. 화면 서버(screen)와 같은 자리다.

          받아 적기     다음 MicOpen 부터. 열린 발언은 받은 때의 언어로 끝난다 (handle)
          옮기기 · 소리  다음에 받는 Play 부터. 이미 받은 발화는 받은 때의 도착 언어로 끝난다 (_Incoming.lang)
          A            LangChanged 를 올린다. A 가 받은 발화의 번역 판정을 이 언어로 바꾼다 (control/node.py on_lang)
          화면          device.info 의 lang. ⚠️ 여기서 안 보낸다 - 부른 쪽(PUT)이 바로 뒤에 mark_configured 로
                       device.info 를 한 번 보낸다. 여기서도 보내면 저장 한 번에 device.info 가 둘 간다

        모델은 다시 안 올린다. 받아 적기(SenseVoice)는 두 언어를 켤 때 다 올리고, 번역(quickmt)은 두 방향을,
        합성(Supertonic)은 모델 하나로 두 언어를 낸다 (ai/config/default.yaml asr.langs · mt.quickmt.preload).
        밑줄 찾는 것도 언어마다 만들어 둔다 (suggesters).
        """
        if lang == self._lang:
            return False
        _log.info("언어를 바꾼다: %s → %s. 받아 적기는 다음 발언부터, 옮기기는 다음에 받는 발화부터", self._lang, lang)
        self._lang = lang
        self.screen.lang = lang
        self._send(LangChanged(lang))
        return True

    def close(self):
        """끝낼 때 한 번. 작업 스레드를 세우고 마이크를 닫는다. 재생·이어폰 스레드가 있으면 그것도 세운다.

        세션 로그는 **맨 마지막에** 닫는다. 위 스레드들이 끝나면서 남기는 행이 먼저 큐에 들어가야 한다.
        ⚠️ finally 로 둔다 - 아래 _close_threads 는 start() 전이면 중간에 돌아오고, 예외가 나도 기록은 닫혀야 한다.
        """
        try:
            self._close_threads()
        finally:
            if self._session_log is not None:
                try:
                    self._session_log.close(timeout=_LOG_JOIN_S)
                except Exception:
                    _log.exception("세션 로그를 닫다 예외가 발생했다")

    # ---- 상태 LED (S15P31E111-174). 전부 루프 스레드다 ----

    def _start_led(self):
        if self._make_led is None or self._led is not None:
            return  # 안 붙이는 회차거나 두 번째 start()
        try:
            led = self._make_led(role=self._led_role)
            if self._config_error:
                # 여는 **앞에** 건다. 열 때 지금 상태에서 고르므로 소등을 한 번 거치지 않고 바로 빨강 점등이 된다
                led.show_local(Local.CONFIG_ERROR)
            led.open()  # 핀을 못 열어도 예외가 안 난다. 1초 확인이 다시 열어 본다
        except Exception:
            _log.exception("상태 LED 를 붙이다 예외가 발생했다. LED 없이 계속 간다")
            return
        self._led = led
        try:
            self._led_loop = asyncio.get_running_loop()
        except RuntimeError:
            # 루프 밖에서 start() 를 부른 회차(시험)다. 상태는 그대로 걸리고 1초 확인만 빠진다
            _log.warning("루프 밖에서 시작했다. 상태 LED 의 1초 확인을 안 건다")
            return
        self._led_timer = self._led_loop.call_later(LED_CHECK_S, self._check_led)

    def _check_led(self):
        """1초마다. 죽어 있으면 check() 가 핀을 해제하고, 여기서 다시 열어 본다."""
        self._led_timer = None
        if self._led is None:
            return  # 닫혔다
        # ⚠️ 예외를 막아야 다음 알람이 걸린다. 안 막으면 한 번 터진 뒤로 확인이 영영 끊긴다
        self._led_call(lambda led: led.check() or led.open())
        self._led_timer = self._led_loop.call_later(LED_CHECK_S, self._check_led)

    def _led_call(self, act):
        led = self._led
        if led is None:
            return
        try:
            act(led)
        except Exception:
            # handle() 과 같은 까닭이다 - 올려 보내면 LED 하나 때문에 루프가 끝나고 MQTT·마이크가 같이 죽는다
            if self._led_gate.fail():
                _log.exception("상태 LED 를 다루다 예외가 발생했다 (%d번째)", self._led_gate.total)

    def _stop_led(self):
        timer, self._led_timer = self._led_timer, None
        if timer is not None:
            timer.cancel()
        led, self._led = self._led, None
        if led is None:
            return
        try:
            led.close()
        except Exception:
            _log.exception("상태 LED 핀을 해제하다 예외가 발생했다")

    def _close_threads(self):
        # 버튼 · 다이얼 핀부터 해제한다 (-205). 루프 스레드라 GpioInput 계약에 맞고, 해제한 뒤에는 누름이 _send 로,
        # 다이얼이 화면으로 안 간다.
        # ⚠️ 아래 화면 닫기와 같은 까닭으로 막는다 - 여기서 예외가 나면 마이크가 열린 채 남는다
        buttons, self._buttons = self._buttons, None
        if buttons is not None:
            try:
                buttons.close()
            except Exception:
                _log.exception("버튼 핀을 해제하다 예외가 발생했다")
        # 그다음 상태 LED 를 내린다 (머리 "상태 LED"). 1초 확인도 여기서 멈춘다.
        # ⚠️ 아래 화면 닫기와 같은 까닭으로 _stop_led 안에서 예외를 막는다 - 여기서 예외가 나면 마이크가 열린 채 남는다
        self._stop_led()
        # ⚠️ **스레드보다 화면을 먼저 닫는다.** 붙어 있는 WebSocket 처리기가 살아 있으면 뒤에서 서버를
        #    내릴 때(main.py 의 runner.cleanup) 그것을 기다린다 - 단말에 주어진 시간은 5초다.
        #    기다리지 않고 걸어만 두므로 아래 시한을 안 먹는다 (2026-11-04 실측 7 ms)
        try:
            self.screen.close()
        except Exception:
            # ⚠️ handle() 과 **같은 까닭**으로 막는다. 여기가 close() 의 앞머리라, 터지면
            #    아래가 통째로 안 돈다 - 마이크가 열린 채 남고 나머지 세 스레드도 안 선다.
            #    1회차 리뷰에서 handle() 에만 경계를 세우고 여기를 안 봤다
            _log.exception("화면을 닫다 예외가 발생했다")
        self._send_held()
        thread, self._thread = self._thread, None
        play_thread, self._play_thread = self._play_thread, None
        ear_thread, self._ear_thread = self._ear_thread, None
        # ⚠️ **네 스레드가 한 시한을 나눠 쓴다.** 각자 제 시한을 쓰면 합이 단말에 주어진 5초에
        #    닿는다 - 무음 1.0 + 작업 2.0 + 재생 1.0 + 이어폰 3.5 에 PUBACK 1초를 더하면 두 배다
        deadline = time.monotonic() + _PLAY_JOIN_S

        def left_s():
            return max(0.0, deadline - time.monotonic())

        # 카드 감시부터 세운다 (-218). 끝내는 중에 이어폰을 다시 열지 않게. ⚠️ 제 몫만 준다 (_CARD_JOIN_S)
        monitor, self._card_monitor = self._card_monitor, None
        if monitor is not None:
            # ⚠️ 끝내기 표를 **먼저** 세운다. 감시 스레드가 _ear_lock 을 기다리다(이어폰 스레드가 닫는 중) 아래 join 이 시간을
            #    넘긴 뒤에 들어와도 PortAudio 목록을 다시 읽거나 이어폰을 열지 않게 (_reload_portaudio · _reopen_ear 가 락 안에서 본다).
            #    Pa_Terminate 가 sounddevice 의 atexit(_exit_handler)와 겹치면 안 된다
            self._stopping.set()
            card_left_s = min(_CARD_JOIN_S, left_s())
            if not monitor.stop(timeout=card_left_s):
                _log.warning("카드 감시 스레드가 %.1f초 안에 안 끝났다 - 이어폰을 닫는 중일 수 있다. 데몬이라 그대로 둔다",
                             card_left_s)
        # 무음 재는 스레드를 먼저 세운다. 끝내는 중에 신호가 나가지 않게.
        # ⚠️ **제 몫만** 준다. 남은 전부를 주면 뒤의 둘이 굶는다
        self._silence.stop(timeout=min(_SILENCE_JOIN_S, left_s()))
        if thread is None:
            return  # start() 전이거나 이미 닫았다
        self._stopping.set()  # 큐에 남은 열기·재생 지시를 다른 스레드가 건너뛰게
        self._commands.put(_STOP)
        if play_thread is not None:
            self._hand(self._plays_ready, self._plays, _STOP)
        if ear_thread is not None:
            self._hand(self._speeches_ready, self._speeches, _STOP)
        if play_thread is not None or ear_thread is not None:
            self._interrupt()  # 옮기거나 합성 중이면 거기서 멈추게. 안 하면 발화 하나(6초)를 다 만들고야 끝난다
        waited_s = min(_JOIN_S, left_s())
        thread.join(timeout=waited_s)
        if thread.is_alive():
            # 조용히 지나가면 마이크가 열린 채 남은 것을 아무도 모른다.
            # 「하던 일」을 같이 적는다 - 모델 올리기(파이 3.6~8.9초 > _JOIN_S 2.0)면 못 기다린 것이 맞다
            _log.error(
                # ⚠️ 상수가 아니라 **실제로 기다린 값**을 적는다. 앞 스레드가 시한을 먹으면
                #    여기가 0초가 될 수 있는데, 그때 「2.0초 기다렸다」로 적으면 거짓이다
                "작업 스레드가 %.1f초 안에 안 끝났다 (하던 일: %r). 마이크가 열린 채 남았을 수 있다",
                waited_s, self._doing,
            )
        if play_thread is not None:
            # ⚠️ **제 몫만** 준다. 남은 전부를 주면 아래 이어폰 스레드가 굶는다 (_MT_JOIN_S)
            mt_left_s = min(_MT_JOIN_S, left_s())
            play_thread.join(timeout=mt_left_s)
            if play_thread.is_alive():
                _log.error("재생 스레드가 %.1f초 안에 안 끝났다. 번역 모델을 올리는 중이거나 옮기는 중일 수 있다",
                           mt_left_s)
        if ear_thread is not None:
            ear_left_s = left_s()
            ear_thread.join(timeout=ear_left_s)
            if ear_thread.is_alive():
                # ⚠️ 이 채로 프로세스가 끝나면 onnxruntime 스레드가 죽으면서 abort 가 난다 (2호기에서 봤다)
                _log.error("이어폰 스레드가 %.1f초 안에 안 끝났다. 모델을 올리는 중이거나 합성 중일 수 있다",
                           ear_left_s)
        if self._heard_thread is not None:
            self._heard.put(_STOP)  # 이어폰을 닫았으니 표시가 더 안 온다
            self._heard_thread.join(timeout=min(_HEARD_JOIN_S, left_s()))

    # ---- 작업 스레드 ----

    def _work(self):
        try:
            while True:
                command = self._commands.get()
                if command is _STOP:
                    return
                if self._stopping.is_set():
                    continue  # 끝내는 중에 들어온 지시로 마이크를 다시 열지 않는다
                self._doing = command
                try:
                    self._apply(command)
                except Exception:
                    # 한 번 실패했다고 스레드를 죽이지 않는다. 장치가 잠깐 점유되면
                    # 여기서 예외가 발생하는데, 다음 발언권에서 다시 열어야 한다.
                    _log.exception("지시를 처리하다 예외가 발생했다: %r", command)
                finally:
                    self._doing = None
        finally:
            # 어떤 길로 나가든 마이크는 닫고 나간다. 여기서 예외를 올려 보내면 스레드가
            # 통째로 터지면서 「끝났다」와 구별이 안 된다 — 적어 두고 조용히 나간다
            self._doing = _STOP
            try:
                self._stop_mic("끝내기")
            except Exception:
                _log.exception("끝내면서 마이크를 닫다 예외가 발생했다")

    def _apply(self, command):
        if command is _LOAD:
            try:
                self._asr.load()  # 오래 걸린다. 걸린 시간은 AsrInput 이 적는다
            except Exception:
                # ⚠️ **끄고 간다.** 안 끄면 발언마다 start() 가 예외를 일으키는데, 그 줄이
                #    마이크 여는 줄보다 **앞**이라 마이크가 영영 안 열린다. 그러면 장치 쪽
                #    자국(기본 장치로 떨어졌나 · 블록 0개)이 한 줄도 안 남아, 모델 탓인데
                #    하드웨어부터 의심하게 된다. 언어를 못 받은 회차와 같은 자리로 모은다 -
                #    발언이 열리면 _open_mic 이 장치 실패를 알리고, 무음 재기도 그대로 건다
                _log.exception("받아 적는 모델을 못 올렸다. 받아 적기를 끈다 - 발언권이 열릴 때마다 "
                               "A 에 장치 실패를 알려 바로 반납된다")
                self._asr = None
                # A 로그에도 남긴다. 걸린 발언이 없어 A 는 반납하지 않는다 (contract DeviceFault.turn)
                self._send(DeviceFault(FaultKind.STT_LOAD, None))
            return
        if command is _CARD_GONE:
            self._lose_mic()
            return
        match command:
            case (MicOpen(turn, silence_limit_s), session, lang):
                self._open_mic(turn, silence_limit_s, session, lang)
            case MicClose(reason):
                self._stop_mic(reason.value)

    def _open_mic(self, turn, silence_limit_s, session, lang):
        # ⚠️ 가르는 축은 **「마이크가 열려 있나」가 아니라 「발언을 쥐고 있나」**다.
        #    여는 데 실패하면 마이크는 안 열렸는데 받아 적는 쪽은 돌고 있다(그쪽을 먼저 시작한다).
        #    is_open 으로 가르면 그 회차에서 앞 개방을 안 닫고 _turn 만 덮어써서, 앞 발언의
        #    늦은 문장(D-32)에 **다음 발언 번호**가 붙는다 - 번호를 쥐고 있는 이유가 거꾸로 된다.
        if self._turn is not None:
            if turn == self._turn and self._mic.is_open:
                return  # 같은 지시가 두 번 왔고 열려 있다. 발언권은 멱등이다
            # ⚠️ 닫는 사유를 「끝내기」로 적으면 안 된다 - 끝나는 것이 아니라 다음 발언이다.
            #    번호가 같으면 **다시 여는 것**이다 (앞서 열다 실패한 회차). 멱등은 열려 있을
            #    때 무시하는 것이지 실패를 기억하는 것이 아니다
            self._stop_mic(f"새 발언 {turn}" if turn != self._turn else f"발언 {turn} 다시 열기")
        self._turn = turn
        self._opened = (turn, session)  # session 은 handle 이 MicOpen 을 받은 때의 것이다
        self._blocks = 0
        self._opened_at = None  # 여는 데 실패했을 때 지난 개방의 시각으로 재지 않게
        # ⚠️ 무음 재기를 걸기 **전에** 비운다. 지난 개방의 크기 값이 이번 시계를 밀면 안 된다
        self._meter.reset()
        self._said_at = []
        self._block_gate.clear()  # 지난 개방의 자국이 이번 개방을 누르지 않게
        # ⚠️ 무음 재기를 **제일 먼저** 건다. 아래에서 예외가 발생해 마이크가 안 열려도,
        #    A 는 열린 줄로 알고 발언권을 쥐고 있다. 걸어 두지 않으면 그 발언권이 영영
        #    안 풀린다. 글자가 아직 없으면 이 순간부터 잰다 (contract SilenceReached)
        if self._watch_silence:
            self._silence.open(turn, silence_limit_s)
            if self._asr is None:
                # 받아 적을 회차인데 받아 적는 쪽이 꺼졌다 (모델을 못 올렸다 · 언어를 못 받았다).
                # 글자가 영영 안 나오니 이 발언은 이어 갈 수 없다 - 무음 한도를 기다리지 않고 알린다.
                # ⚠️ 그래도 **아래로 그대로 간다.** 무음 재기는 위에서 걸어 두었으니, 이 신호가
                #    A 에 못 닿아도(루프가 닫혔다 등) 발언권은 한도에서 풀린다. A 가 반납하면
                #    MicClose 가 와서 _stop_mic 이 지금처럼 닫는다
                self._send(DeviceFault(FaultKind.STT_LOAD, turn))
        # ⚠️ 받아 적는 쪽을 **마이크보다 먼저** 시작한다. 반대로 하면 첫 블록이 start() 전에
        #    도착해 버려진다 (AsrInput.feed)
        if self._asr is not None:
            self._asr.start(lang, self._on_text)  # lang 은 handle 이 MicOpen 을 받은 때의 것이다
        started = time.monotonic()
        try:
            self._mic.open()  # 실패하면 예외가 올라간다. _work 가 받아 적는다
            self._opened_at = time.monotonic()
            _log.info("마이크 열림 (발언 %d, %.0fms)", turn, (self._opened_at - started) * 1000)
            self._log.event(Stage.MIC_OPEN, session=session, turn=turn,
                            open_ms=round((self._opened_at - started) * 1000, 1))
        except Exception:
            # A 는 마이크가 열린 줄로 안다. 알리지 않으면 아무도 말 못 하는 채로 무음 한도까지
            # 발언 중으로 남는다 (contract DeviceFault "왜 필요한가"). 알리고 예외는 그대로 올린다
            self._send(DeviceFault(FaultKind.MIC_OPEN, turn))
            raise
        finally:
            # ⚠️ **열다 예외가 발생해도 적는다.** 카드가 빠진 회차에서 파이는 기본 입력 장치가
            #    아예 없어서(-1) 여는 자리에서 예외가 발생한다 — 2026-11-04 교육장 대조군.
            #    이 줄을 open() 뒤에만 두면, 하필 이 줄이 필요한 바로 그 경우에 안 적힌다.
            #    고른 장치 이름은 여는 데 실패해도 남는다 (DeviceSource 독스트링).
            #
            # ⚠️ **카드가 없는 회차가 둘인데 여기서 나오는 줄이 다르다** (2026-11-04 교육장 실측).
            #    띄울 때 이미 없다   fell_back=True · 이름 None → 「입력 장치가 하나도 없을 수 있다」
            #    도는 중에 빠졌다    fell_back=**False** · 이름은 낡은 값 그대로 → **이 줄이 아무
            #                      말도 안 한다.** PortAudio 목록이 프로세스 동안 안 바뀌어
            #                      고르는 데는 성공하고 여는 데서 터지기 때문이다. 그 회차에
            #                      남는 단서는 AudioFormatError 하나뿐이다
            self._note_device()

    def _stop_mic(self, why):
        """마이크를 닫는다. why 는 로그에 그대로 적는 글자다 — 닫기 사유 · 끝내기 · 새 발언."""
        self._silence.close()
        was_open = self._mic.is_open
        # ⚠️ 쥔 시간을 **여기서** 잰다. 아래 _stop_asr() 은 남은 구간을 확정하느라 막히는데
        #    (긴 발언에서 노트북 2.5초) 그 뒤에 재면 0.3초 연 마이크가 2.8초로 찍힌다.
        #    같은 값이 「블록 0개」 경고에도 들어가서 「몇 초 동안 0개인가」를 길게 읽게 된다
        closed_at = time.monotonic()
        held = closed_at - self._opened_at if self._opened_at is not None else 0.0
        if was_open:
            self._mic.close()  # 블록은 이 순간 끊긴다
        # ⚠️ 마이크를 닫은 **뒤에** 멈춘다. 남은 구간을 확정하면서 문장 하나가 더 올 수 있고
        #    (D-32), 그 문장에는 **이번** 발언 번호가 붙어야 한다. 그래서 _turn 은 아래에서
        #    지운다 - 이 줄이 돌아오면 받아 적는 쪽의 작업 스레드는 끝나 있다
        self._stop_asr()
        turn, self._turn = self._turn, None
        opened, self._opened = self._opened, None
        if not was_open:
            return  # 안 열렸는데 닫으라는 지시. 적을 것이 없다
        blocks = self._blocks
        self._log.event(Stage.MIC_CLOSE, session=opened[1] if opened is not None else None, turn=turn, reason=why,
                        held_s=round(held, 2), blocks=blocks)
        if blocks:
            _log.info(
                "마이크 닫힘 (발언 %s, 사유 %s): %.1f초 동안 블록 %d개 · %d바이트",
                turn, why, held, blocks, BLOCK_BYTES,
            )
            # 발언마다 한 줄 (-197). 「왜 문장이 안 나왔나」를 가르는 값이다 (mic_meter.py summary)
            _log.info("소리 요약 (발언 %s): %s", turn, self._meter.summary(self._opened_at, closed_at, self._said_at))
        else:
            # ⚠️ 「0개」를 성공으로 읽으면 안 된다. 마이크는 뽑혀도 예외가 발생하지 않고
            #    플래그도 안 선다 — 빠진 마이크와 조용한 방이 여기서는 구별되지 않는다.
            #    그래서 0 은 info 가 아니라 경고로 낸다.
            _log.warning(
                "마이크 닫힘 (발언 %s, 사유 %s): %.1f초 동안 블록을 **하나도 못 받았다** "
                "- 마이크가 빠졌거나 다른 장치로 열렸을 수 있다",
                turn, why, held,
            )

    def _stop_asr(self):
        """받아 적는 쪽을 멈춘다. 남은 문장 하나가 이 안에서 _on_text 로 온다 (D-32).

        ⚠️ 예외를 올려 보내지 않는다. 여기서 올려 보내면 _stop_mic 이 중간에 끊겨 _turn 이
           안 지워지고, 다음 개방이 「같은 발언이 두 번 왔다」로 읽혀 마이크가 안 열린다.
        """
        if self._asr is None:
            return
        try:
            self._asr.stop()
        except Exception:
            _log.exception("받아 적는 쪽을 멈추다 예외가 발생했다")

    def _lose_mic(self):
        """오디오 장치가 빠졌다 (-218, 감시 스레드가 _CARD_GONE 을 넣었다). 열린 마이크를 닫고 A 에 장치 실패를 알린다.

        ⚠️ 알리기가 먼저다. _send 는 루프에 넘기고 바로 돌아와서 마이크는 그 직후에 닫힌다. 반대로 하면 _stop_mic 안의
           asr.stop()(남은 구간 확정, 긴 발언이면 노트북 2.5초)만큼 반납이 늦는다. 그 사이 확정된 문장도 A 가 보낸다 -
           device_fault 는 마이크를 닫은 뒤 온 문장을 보내는 사유다 (control/device_link.py KEPT).
        안 열려 있으면 할 일이 없다. 다음 열기는 카드 확인(CardWatch)에서 막혀 지금처럼 mic_open 실패로 간다.
        """
        if not self._mic.is_open:
            return
        turn = self._turn
        _log.warning("발언 %s 중에 오디오 장치가 빠졌다 - 마이크를 닫고 A 에 장치 실패를 알린다 (device_fault 반납)", turn)
        self._send(DeviceFault(FaultKind.MIC_LOST, turn))
        self._stop_mic("오디오 장치 빠짐")

    def _note_device(self):
        """USB 사운드카드를 못 찾아 기본 장치로 떨어졌나. 그 값을 읽는 곳이 여기다.

        ⚠️ ok() 가 아니라 clear() 다. ok() 는 settle_s 동안 이어서 멀쩡해야 구간을 닫는데,
        그 값은 1초 watchdog 을 전제로 고른 것이다. 여는 일은 watchdog 이 아니라 **발화마다**
        불려서 10초가 차는 때가 다음 발화로 밀린다 (DeviceSource.start 의 같은 자리).
        """
        fell_back = getattr(self._source, "fell_back_to_default", False)
        name = getattr(self._source, "device_name", None)
        if fell_back:
            if self._device_gate.fail():
                # ⚠️ 「열었다」로 적지 않는다. 이 줄은 여는 데 실패했을 때도 적힌다.
                if name is None:
                    # 이름조차 못 읽었다. 파이에서 카드를 뽑으면 기본 입력 장치가 아예 없어서
                    # (-1) 이 자리가 난다 — 2026-11-04 교육장 대조군. 「이름이 다른 카드가
                    # 잡혔다」와 「입력 장치가 하나도 없다」는 손을 대는 자리가 다르다
                    _log.warning(
                        "USB 사운드카드를 이름으로 못 찾았고 기본 입력 장치의 이름도 못 읽었다 "
                        "- 입력 장치가 하나도 없을 수 있다 (카드가 빠졌나)"
                    )
                else:
                    _log.warning("USB 사운드카드가 아닌 기본 입력 장치를 골랐다: %s", name)
        elif self._device_gate.clear():
            _log.info("USB 사운드카드를 다시 찾았다: %s", name)

    # ---- 멈추기 (루프 스레드에서 부른다) ----

    @staticmethod
    def _tell_stop(model):
        """래퍼에 「멈춰라」를 전하고, 터졌으면 그 예외를 돌려준다. 어느 스레드에서 불러도 되는 것이 계약이다.

        ⚠️ **여기서 로그를 안 쓴다.** _stop_play 가 _play_lock 을 쥔 채 부르는데, 표준 오류가
           막히면 그 사이 재생·이어폰 두 스레드가 다 선다. 적는 일은 부르는 쪽이 락 밖에서 한다.
        ⚠️ 래퍼의 cancel 은 **표를 세우는 일**이라 금방 돌아온다 (mt/base.py · tts/base.py).
           Supertonic 은 받고도 만들던 구를 끝까지 만드는데, 그것도 cancel() 이 기다리는 게
           아니라 다음 구에서 멈추는 것이다 (_PLAY_JOIN_S 주석).
        """
        if model is None:
            return None
        try:
            model.cancel()
        except Exception as exc:
            return exc
        return None

    @staticmethod
    def _hush(ear, unheard=None):
        """이어폰 통을 비우고, 터졌으면 그 예외를 돌려준다. **로그를 안 쓴다** (_tell_stop 와 같은 까닭).

        unheard 에 목록을 주면 비우기 전에 안 울린 표시(EarOutput.take_marks)를 거기 붙인다 (-183, !116 리뷰 2).
        stop() 은 표시를 말없이 지운다. 그러면 버퍼에 남아 있던 **앞 발화**가 play_done 도 dropped 도 안 남긴다 -
        버퍼는 사람별로 안 나뉘어서, 끼어든 사람 것이 아닌 발화의 소리도 같이 버려진다.
        ⚠️ 떼기와 비우기 사이에 장치가 가져간 블록의 표시는 안 울리고 dropped 로 간다. 같은 스레드의 두 호출 사이다.

        ⚠️ 올려 보내지도 않는다. 부르는 자리가 **둘 다 루프 스레드**다 - close 에서 올라가면
           마이크가 열린 채 남고, _stop_play 에서 올라가면 루프가 죽는다.
        """
        if ear is None:
            return None
        try:
            if unheard is not None:
                unheard.extend(ear.take_marks())
            ear.stop()
        except Exception as exc:
            return exc
        return None

    def _cancel(self, model):
        """_tell_stop 에 적기를 붙인 것. **락을 안 쥔 자리**에서 쓴다 (close 의 _interrupt)."""
        failed = self._tell_stop(model)
        if failed is not None:
            _log.error("멈추라는 말을 못 전했다: %s", model.name, exc_info=failed)

    def _interrupt(self):
        """하던 번역·합성을 **전부** 멈추고 통을 비운다. 끝내기(close) 자리다.

        ⚠️ 끼어들기는 여기가 아니라 _stop_play 다. 끝낼 때는 누구 발화든 다 멈추면 되지만,
           끼어들기는 **그 사람 것만** 멈춰야 한다 (머리 조합표 ③).
        ⚠️ 이미 장치 손에 넘어간 한 블록은 더 들린다.
        """
        self._cancel(self._mt)
        self._cancel(self._tts)
        failed = self._hush(self._ear)
        if failed is not None:
            _log.error("이어폰을 멈추다 예외가 발생했다", exc_info=failed)

    def _stop_play(self, sender):
        """재생 멈춤: 이 단말이 보낸 발화의 번역과 소리를 멈춘다 (contract StopPlay, D-31 · -242).

        A 가 끼어들기 · 진행자 회수 · 세션 종료 때 보낸다. B 는 사유를 모른다 - 그래서 로그 문구에도 사유를 안 쓴다.

        **루프 스레드**에서 불린다. 여기서는 표를 세우고 래퍼에 멈추라고만 전한다 - 실제로
        빠져나오는 일은 재생·이어폰 스레드가 제 구 사이에서 한다.

        ⚠️ **두 단계를 따로 본다.** 이어폰이 한 발화쯤 뒤처질 수 있어서, 옮기는 중인 발화와
           소리 내는 중인 발화가 다를 수 있다. 걸리지도 않은 쪽에 cancel 을 걸면 **엉뚱한
           사람의 발화가 끊긴다** (머리 조합표 ③).
        """
        failed, marks = [], []
        with self._play_lock:
            now_playing, now_speaking = self._now_playing, self._now_speaking
            playing = self._marked(now_playing, sender)
            speaking = self._marked(now_speaking, sender)
            # 그 사람 발화의 소리를 건너뛰고 쉬는 중이다. 건너뛰지 않았다면 그 다음 발화를 소리 내는 중이었을
            # 자리라, 버퍼에 남은 소리를 똑같이 비운다 (머리 조합표 ③ 「건너뛰고 쉬는 중」, S15P31E111-193).
            # ⚠️ 버퍼는 사람별로 안 나뉜다. 그 앞에 든 다른 사람 소리도 같이 버려진다 - 첫 줄(소리 내는 중)과 같다
            # _now_speaking 은 따로 안 본다 - _take 가 hold 를 적기 전에 _skipped_sender 를 지우므로 둘이 같이 서지 않는다
            skipped = self._skipped_sender is not None and self._skipped_sender == sender
            # 그 사람 소리를 통에 다 넣고 쉬는 중인데 아직 들린다 (S15P31E111-242). 다음 발화를 소리 내는 중이면 안 본다 -
            # 버퍼가 사람별로 안 나뉘어 비우면 그 발화까지 끊긴다. ⚠️ 그 앞에 든 다른 사람 꼬리는 같이 버려진다 (첫 줄과 같다)
            ear = self._ear  # 한 번만 읽는다 - 끝낼 때 이어폰 스레드가 None 으로 바꾼다 (_close_ear_locked, !153 리뷰 3)
            sounding = (now_speaking is None and self._sounding == sender
                        and ear is not None and ear.queued_bytes > 0)
            waiting = self._drop_queued(self._plays, sender)
            unheard = self._drop_queued(self._speeches, sender)
            # ⚠️ **락을 쥔 채 전한다.** 놓고 나서 전하면, 그 틈에 재생 스레드가 멈춘 발화를 끝내고
            #    **다음 사람 발화**를 꺼내 번역에 들어갈 수 있다. 그때 닿는 mt.cancel() 이 엉뚱한
            #    사람의 번역을 자르는데, 그 발화에는 멈춤 표가 없어 자막이 **「다 왔다」로 닫힌다** -
            #    잘린 줄을 화면이 멀쩡한 번역으로 읽는다. ear.stop() 도 같은 틈에 남의 소리를 버린다.
            #    꺼내 쥐는 자리(_take)와 놓는 자리(_done)가 같은 락이라, 쥔 동안은 못 넘어간다.
            #    ⚠️ **「표만 락 안에서 세우고 멈추라는 말은 밖에서」로 바꾸면 안 된다.** 그러면
            #       원자성이 그대로가 아니라 **없어진다** - 위 틈이 바로 그것이다. 되돌리면
            #       test_a_barge_in_does_not_let_the_next_sender_start_before_the_cancel_lands 가 깨진다.
            #    ℹ️ 여기서 부르는 셋은 다 금방 돌아온다 - 래퍼의 cancel 은 표를 세우는 일이고
            #       (_tell_stop), EarOutput.take_marks() · stop() 은 제 통을 비울 뿐이라 이 락을 되짚지 않는다.
            #       **적는 일은 락 밖으로 뺐다** - 표준 오류가 막히면 두 스레드가 다 선다
            if playing:
                failed.append((self._mt.name, self._tell_stop(self._mt)))  # 다음 구를 안 내놓게
            if speaking:
                failed.append((self._tts.name, self._tell_stop(self._tts)))
            if speaking or skipped or sounding:
                # 아직 안 들린 소리를 버린다. 장치 손에 넘어간 한 블록은 더 들린다.
                # 버린 소리에 달린 첫 소리·재생 끝 표시는 marks 로 떼어 온다 - 적는 일은 락 밖에서 (-183)
                failed.append(("이어폰", self._hush(ear, marks if self._tracing else None)))
                self._sounding = None  # 통을 비웠다
        # ⚠️ **버린 대기 발화의 자막을 닫는다.** 그 줄은 원문이 willTranslate=true 로 이미 나갔는데
        #    _play 를 한 번도 안 지나므로 닫아 줄 자리가 여기밖에 없다. 안 닫으면 끼어들기 뒤에
        #    대기하던 줄들이 회의 내내 「번역 중」으로 남는다
        for what, exc in failed:
            if exc is not None:
                _log.error("멈추라는 말을 못 전했다: %s", what, exc_info=exc)
        for item in waiting:
            self._close_subtitle(item.play, item.seq, stopped=True)
        if self._tracing:
            # 멈춘 발화마다 dropped 한 줄. 같은 발화가 「옮기는 중」이면서 「소리 차례를 기다리는 중」일 수 있어 하나로 센다.
            # ⚠️ 소리를 이미 건너뛴 발화(skipped)는 _tell_skipped 가 stale 로 적었다
            cut = waiting + unheard + [x for x, hit in ((now_playing, playing), (now_speaking, speaking)) if hit]
            told = dict.fromkeys(x.utt for x in cut)
            for utt in told:
                self._log.event(Stage.DROPPED, utt, reason="stopped")
            # 비운 버퍼에 소리가 남아 있던 발화. 소리 내던 발화는 위에서 적었고, 그 앞 발화(남의 것일 수 있다)는 여기서만 잡힌다
            self._tell_unheard(marks, "stopped", told)
        # ⚠️ 큐 둘을 **따로** 센다. 같은 발화가 「옮기는 중」이면서 「소리 차례를 기다리는 중」일 수
        #    있어서, 합쳐 세면 발화 하나가 둘로 읽힌다
        _log.info("재생 멈춤: %s (옮기던 중 %s · 소리 내던 중 %s%s · "
                  "버린 대기 발화 %d개 · 버린 대기 소리 %d개)",
                  sender, "예" if playing else "아니오", "예" if speaking else "아니오",
                  " · 소리를 건너뛰고 쉬던 중 - 버퍼를 비운다" if skipped else
                  " · 다 넣은 소리가 통에 남아 있었다 - 비운다" if sounding else "",
                  len(waiting), len(unheard))

    def _close_subtitle(self, play, seq, text="", *, stopped):
        """이 발화의 번역 자막을 닫는다. **옮기지 못하고 버릴 때도 반드시 닫는다.**

        원문 줄은 handle() 에서 이미 나갔고, 거기 실린 willTranslate=true 는 화면에게
        「번역이 뒤따라 온다」는 약속이다. 화면은 done 이 올 때까지 그 줄을 「번역 중」으로 둔다
        (screen_ws.py 머리). 그래서 **약속을 못 지키는 길마다 닫아 줘야 한다.**

        닫는 자리는 넷이고, 한 발화는 그중 **하나만** 지난다 - 그래서 두 번 닫히지 않는다.

          handle        번역기를 아예 안 받았다 (큐에 넣지도 않는다)
          _play 앞머리   내 언어를 모른다 · 번역기가 안 올라갔다
          _play 끝       다 옮겼거나 중간에 잘렸다
          _stop_play    끼어들기로 대기 줄에서 뺐다 (_play 를 한 번도 안 지난다)

        ⚠️ 끝내기(close)로 건너뛴 대기 발화는 **안 닫는다.** 그때는 화면 서버가 이미 닫힌 뒤라
           (close 가 화면부터 닫는다) 보낼 곳이 없다.
        """
        if not play.translate:
            return  # willTranslate=false 로 나갔다. 화면이 애초에 안 기다린다
        try:
            self.screen.translated(seq, text, True, stopped=stopped)
        except Exception:
            # ⚠️ **부르는 자리 중 둘이 루프 스레드다** (handle · _stop_play). handle 독스트링이
            #    약속한 「화면 때문에 루프가 죽지 않는다」가 여기서도 서야 한다 - 그 try 는
            #    screen.handle 만 감싸고 있어 이 길은 밖이다 (2회차 리뷰)
            if self._screen_gate.fail():
                _log.exception("화면에 번역 자막을 닫다 예외가 발생했다 (발화 %s)", seq)

    @staticmethod
    def _marked(item, sender):
        """이 단계가 쥔 발화가 그 단말 것이면 멈춤 표를 세운다. 세웠으면 참."""
        if item is None or item.play.sender != sender:
            return False
        item.cancel.set()
        return True

    @staticmethod
    def _drop_queued(waiting, sender):
        """줄에서 그 단말의 것을 빼낸다. **뺀 것들을** 돌려준다. ⚠️ **_play_lock 을 쥔 채** 부른다.

        ⚠️ 표만 세우고 두면 안 된다 - 이어폰 스레드는 제 줄에서 꺼낸 것만 보는데, 재생 스레드가
           이미 넣어 둔 것이 거기 남아 있으면 **소리는 안 나도 자막은 이미 끝난 뒤**다.
           빼는 쪽이 「멈춘 뒤 더 안 흐른다」와 같은 말이 된다.
        ⚠️ 끝내기 표(_STOP)는 남긴다. 그것까지 빼면 스레드가 안 끝난다.
        """
        keep, dropped = [], []
        for item in waiting:
            if item is not _STOP and item.play.sender == sender:
                item.cancel.set()
                dropped.append(item)
            else:
                keep.append(item)
        waiting.clear()
        waiting.extend(keep)  # 남은 것의 순서는 그대로다
        return dropped

    # ---- 재생·이어폰 두 줄을 여닫는 자리 (둘 다 _play_lock 밑이다) ----

    def _hand(self, ready, waiting, item):
        """줄 끝에 하나 놓고 기다리는 스레드를 깨운다."""
        with ready:
            waiting.append(item)
            ready.notify()

    def _take(self, ready, waiting, hold, skip=None):
        """줄에서 하나 꺼내 **그 자리에서** hold 에 적는다. 끝내기 표면 None 을 돌려준다.

        ⚠️ 꺼내기와 적기가 갈라지면 그 사이에 든 StopPlay 가 이 발화를 못 본다 (__init__ 의 락 주석).
        건너뛸 것(끝내는 중 · 끼어들기로 버려진 것 · skip 이 None 아닌 값을 돌려준 것)은 여기서 걸러 다음 것을 꺼낸다.
        skip 은 이어폰 스레드만 준다 - 늦은 발화의 소리 건너뛰기 (_too_late).
        ⚠️ 건너뛴 것은 hold 에 **한 번도 안 적힌다** - 소리를 안 낸 발화의 합성을 멈추라고 할 까닭이 없다.
           대신 그 단말 번호를 _skipped_sender 에 적는다. 쉬는 중에 그 사람 끼어들기가 오면 _stop_play 가 이것을 보고
           버퍼에 남은 소리를 비운다. 다음 것을 꺼내면 지운다 - 그때부터는 hold 가 그 일을 한다.
        ⚠️ 건너뛴 것의 로그는 **락을 놓은 뒤에** 적는다 (_tell_skipped). 락 밑에서 적으면 표준 오류가 막힐 때
           재생 스레드와 루프 스레드(handle · 끼어들기)까지 같이 선다 - _stop_play 가 로그를 밖으로 뺀 까닭과 같다
        """
        while True:
            with ready:
                while True:
                    while not waiting:
                        ready.wait()
                    item = waiting.popleft()
                    if item is _STOP:
                        return None
                    if self._stopping.is_set() or item.cancel.is_set():
                        continue  # 끝내는 중이거나 끼어들기로 버려진 발화다. 락을 쥔 채 다음 것을 본다
                    late = skip(item) if skip is not None else None
                    if late is None:
                        if skip is not None:
                            self._skipped_sender = None
                        setattr(self, hold, item)
                        return item
                    self._skipped_sender = item.play.sender
                    break  # 적을 것이 생겼다. 이때만 락을 놓는다 - 재생 스레드(skip 없음)는 여기 안 온다
            self._tell_skipped(item, *late)

    def _done(self, hold):
        with self._play_lock:
            setattr(self, hold, None)

    # ---- 재생 스레드: 옮겨서 자막을 내리고 구를 넘긴다 (S15P31E111-162 · -178) ----

    def _play_work(self):
        try:
            self._load_mt()
            while True:
                item = self._take(self._plays_ready, self._plays, "_now_playing")
                if item is None:
                    return
                try:
                    self._play(item)
                except Exception as exc:
                    # 한 발화가 실패했다고 스레드를 죽이지 않는다. 다음 발화는 받는다
                    # 계측 줄에는 예외 종류만 쓴다. 메시지는 사람용 줄의 추적에만 남긴다
                    self._log.event(Stage.DROPPED, item.utt, reason="play_error", error=type(exc).__name__)
                    _log.exception("옮기다 예외가 발생했다: [%s] %s", item.play.sender, self._shown(item.play.text))
                finally:
                    self._done("_now_playing")
        finally:
            self._close_model(self._mt)

    def _load_mt(self):
        started = time.monotonic()
        try:
            self._mt.load()
        except Exception:
            # 단말은 뜬다. 마이크는 돌고 받은 발화에 번역만 안 붙는다 - 그것을 아무도 모르면 안 되니 오류로 적는다
            _log.exception("번역 모델을 못 올렸다. 받은 발화에 번역 자막이 안 뜨고 소리도 안 난다")
            return False
        _log.info("번역 모델 올림 (%s, %.1f초)", self._mt.name, time.monotonic() - started)
        return True

    def _play(self, item):
        """재생 지시 하나를 옮긴다. 구가 나올 때마다 **화면에 밀고** 이어폰 스레드에 넘긴다.

        ⚠️ **화면이 먼저다.** 합성을 먼저 하면 자막이 소리를 따라 늦는다 - 2026-11-06 파이 실측에서
           한 발화의 번역이 다 끝나는 시각이 0.772초 ↔ 5.710초로 갈린 자리가 여기다 (머리).
        """
        play = item.play
        # 도착 언어. 옮기면 내 언어, 안 옮기면 원문 언어 그대로 (같은 말이라 A 가 translate=False 로 줬다).
        # handle 이 받은 때 정했다 (_Incoming.lang)
        lang = item.lang
        if lang is None:
            _log.error("내 언어를 모른다 (lang 을 안 받았다). 옮겨야 하는 발화를 버린다: [%s] %s", play.sender,
                       self._shown(play.text))
            self._close_subtitle(play, item.seq, stopped=False)
            self._log.event(Stage.DROPPED, item.utt, reason="no_lang")
            return
        if play.translate and not self._mt.is_ready:
            if self._mt_gate.fail():
                _log.warning("번역기가 안 올라가 옮길 발화를 버린다 (위 오류): [%s] %s", play.sender,
                             self._shown(play.text))
            # ⚠️ **모델이 없는 단말에서는 받은 발화가 전부 이 길로 온다.** 안 닫으면 화면이
            #    통째로 「번역 중」이 된다 - 단말은 뜨는데 화면만 거짓말을 한다
            self._close_subtitle(play, item.seq, stopped=False)
            self._log.event(Stage.DROPPED, item.utt, reason="not_ready")
            return
        self._mt_gate.clear()
        self._log.event(Stage.MT_START, item.utt, translate=play.translate)
        to_ear = self._tts is not None
        if to_ear:
            # 이어폰 스레드가 꺼내 간다. 구는 아래에서 하나씩 들어간다
            self._hand(self._speeches_ready, self._speeches, item)
        started = time.monotonic()
        first_at = None
        said = []

        def cut():
            """그만두라는 말이 왔나. 끝내기(close)와 끼어들기(StopPlay)가 같은 자리다."""
            return self._stopping.is_set() or item.cancel.is_set()

        try:
            # ⚠️ **try 안에서 부른다.** 래퍼 계약(mt/base.py)이 약속한 것은 Iterator 뿐이라, 제너레이터가
            #    아니라 그 자리에서 터지는 래퍼가 올 수 있다. 밖에서 부르면 아래 finally 를 안 지나
            #    item.clauses 에 끝 표가 안 들어가고 **이어폰 스레드가 영영 기다린다**
            pieces = self._mt.translate(play.text, play.lang, lang, self._glossary) if play.translate else [play.text]
            if self._tracing and play.translate:
                pieces = mt_pieces(self._log, item.utt, pieces)
            for clause in stream_clauses(pieces, self._split):
                if cut():
                    break  # 래퍼의 cancel() 만으로는 다음 구로 넘어가 버린다
                said.append(clause)
                if play.translate:
                    # ⚠️ **지금까지 옮긴 전부**를 보낸다. 하나가 버려져도 다음 것이 메운다 (screen_ws 머리)
                    self.screen.translated(item.seq, " ".join(said), False)
                    if first_at is None:
                        first_at = time.monotonic()
                if to_ear:
                    item.clauses.put(clause)
            if not said and not cut():
                # 옮긴 글이 비었다. 낼 소리가 없다. ⚠️ 이어폰 스레드는 구를 하나도 못 받으면 안 적는다 (_speak)
                self._log.event(Stage.DROPPED, item.utt, reason="no_audio")
        finally:
            if to_ear:
                item.clauses.put(None)  # 「구는 여기까지」. ⚠️ 터져도 넣는다 - 안 넣으면 이어폰이 기다린다
            self._close_subtitle(play, item.seq, " ".join(said), stopped=cut())
            if said and play.translate:
                # ⚠️ 끼어들기로 잘렸으면 **잘린 데까지**가 남는다. 잘렸는지를 적는 칸은 아직 없다
                #    (안 옮긴 발화는 받은 원문 행과 글이 같아 따로 안 남긴다)
                self._record("translated", item.session, sender=play.sender, turn=play.turn, idx=play.index,
                             lang=lang, text=" ".join(said))
        _log.info(
            "옮김 [%s] 발언 %d-%d (%s→%s, %s): 구 %d개 · 첫 자막 %s · 전부 %.2f초%s · %s",
            play.sender, play.turn, play.index, play.lang, lang, "옮김" if play.translate else "그대로",
            len(said), f"{first_at - started:.2f}초" if first_at is not None else "없음",
            time.monotonic() - started, " · **재생 멈춤으로 잘렸다**" if item.cancel.is_set() else "",
            self._shown(" ".join(said)),
        )

    # ---- 이어폰 스레드: 넘어온 구를 합성해 넣는다 (S15P31E111-162 · -178) ----

    def _ear_work(self):
        try:
            if self._load_tts():
                self._voice_default = getattr(self._tts, "voice", None)  # ai 설정의 기본 목소리. 아무도 안 골랐을 때 이것
                self._open_ear()
            while True:
                item = self._take(self._speeches_ready, self._speeches, "_now_speaking", self._too_late)
                if item is None:
                    return
                error, self._late_error = self._late_error, None
                if error is not None:
                    _log.error("늦은 발화인지 가르다 예외가 발생했다 - 건너뛰지 않고 소리를 낸다: [%s] %s",
                               item.play.sender, self._shown(item.play.text), exc_info=error)
                try:
                    self._revive_ear()  # 출력이 죽었으면 닫고 다시 연다 (-204). 소리를 낼 일이 생긴 지금 본다
                    self._speak(item)
                except Exception as exc:
                    self._log.event(Stage.DROPPED, item.utt, reason="play_error", error=type(exc).__name__)
                    _log.exception("재생하다 예외가 발생했다: [%s] %s", item.play.sender, self._shown(item.play.text))
                finally:
                    self._done("_now_speaking")
        finally:
            self._close_ear()
            self._close_model(self._tts)

    def _too_late(self, item):
        """들리기까지의 지연이 STALE_S 를 넘으면 (지연 초, 버퍼 초), 아니면 None. 이어폰 스레드가 _play_lock 밑에서 부른다.

        지연 = 받은 지 지난 시간 + 이어폰 버퍼에 남은 소리 길이. 첫 구를 합성하는 시간은 안 넣는다 -
        버퍼가 빌 때만 실제보다 작고, 번역이 밀리지 않으면 그때 실제 값은 STALE_S 보다 한참 아래다
        (파이 실측 11/08 quickmt: 번역 큐 대기 0, 첫 구 합성 1.5~2.9초).
        ⚠️ 번역이 밀리면 큐에서 기다린 시간도 지연에 들어간다. 버퍼가 비어도 건너뛸 수 있다 - 그 발화는
           실제로 그만큼 늦게 들리므로 규칙대로다. 번역 시간 자체(첫 구가 나오기까지)는 여기서도 안 들어간다.
        ⚠️ **소리만** 건너뛴다. 번역은 재생 스레드가 따로 끝까지 해서 자막은 정상으로 done 처리된다.
           재생 스레드가 이 발화에 넣는 구는 아무도 안 꺼내 가고 객체와 같이 버려진다.
        ⚠️ 락 순서: _play_lock → EarOutput 의 락. EarOutput 은 _play_lock 을 안 잡으므로 엇갈리지 않는다.
        ⚠️ **여기서 로그를 적지 않는다** - 락 밑이다 (_take). 적는 것은 _tell_skipped 다.
        ⚠️ 이어폰이 없으면 가르지 않는다. 어차피 소리가 안 나고, 그 까닭은 _speak 가 _drop_gate 로 적는다 -
           여기서 「늦어서」로 먼저 가로채면 진짜 까닭(합성기·이어폰이 안 열렸다)이 로그에서 사라진다.
        ⚠️ **예외를 올려 보내지 않는다.** _take 밖으로 나가면 _ear_work 의 루프가 끝나 이어폰 스레드가 죽고,
           재생 스레드는 아무도 안 꺼내 가는 _speeches 에 회의 내내 넣는다. 가르지 못하면 건너뛰지 않고
           (None) 예외를 _late_error 에 남긴다 - 적는 일은 락을 놓은 뒤 _ear_work 가 한다.
        ⚠️ **죽은 출력의 버퍼는 0 으로 센다** (-204). 나가지 않고 쌓이기만 한 소리라 들리기까지의 지연이 아니다.
           세면 그 길이가 STALE_S 를 넘는 순간부터 모든 발화를 건너뛴다 (11/09 실기 20회). 이 발화를 꺼내면
           _ear_work 가 _revive_ear 로 그 버퍼를 버리고 다시 연다.
        """
        ear = self._ear
        if STALE_S <= 0 or ear is None:  # 0 이하는 끈 것으로 본다. 음수면 모든 발화를 건너뛰게 된다
            return None
        try:
            dead = ear.stalled_s > EAR_DEAD_S
            buffered = 0.0 if dead else ear.queued_bytes / (CHANNELS * SAMPLE_WIDTH) / ear.samplerate
        except Exception as exc:
            self._late_error = exc
            return None
        age = time.monotonic() - item.received + buffered
        return (age, buffered) if age > STALE_S else None

    def _tell_skipped(self, item, age, buffered):
        """건너뛴 발화를 적는다. _take 가 **락을 놓은 뒤에** 부른다.

        LogGate 로 누르지 않는다. 건너뛴 발화마다 한 줄이라, 들린 발화마다 찍히는 「재생 …」 줄(_speak)과
        같은 빈도다 - 들렸든 건너뛰었든 발화마다 한 줄이 남는다. 몇 개를 건너뛰었는지도 이 줄 수로 센다.
        """
        play = item.play
        # 옮기지 않는 발화(같은 언어)는 번역 자막이 원래 없다 (_close_subtitle). 그때 「자막은 간다」고 적지 않는다
        _log.info("늦어서 소리를 건너뛴다 [%s] 발언 %d-%d: 들리기까지 지연 %.1f초 (버퍼 %.1f초) > %.1f초%s · %s",
                  play.sender, play.turn, play.index, age, buffered, STALE_S,
                  " · 번역 자막은 간다" if play.translate else "", self._shown(play.text))
        self._log.event(Stage.DROPPED, item.utt, reason="stale", age_s=round(age, 2))

    def _load_tts(self):
        started = time.monotonic()
        try:
            self._tts.load()
        except Exception:
            # 단말은 뜬다. 자막은 그대로 흐르고 소리만 안 난다 - 오류로 적는다
            _log.exception("합성 모델을 못 올렸다. 받은 발화는 소리로 안 난다 (자막은 뜬다)")
            return False
        _log.info("합성 모델 올림 (%s, %dHz, %.1f초)", self._tts.name, self._tts.samplerate,
                  time.monotonic() - started)
        return True

    def _open_ear(self):
        """이어폰을 연다. 표본율은 합성 모델이 알려 준 값이다."""
        rate = self._tts.samplerate
        sink = self._make_sink(rate)
        ear = EarOutput(sink)
        try:
            if self._tracing:
                ear.watch(lambda tag, at_ns: self._heard.put((tag, at_ns)))  # 장치 스레드다. 큐에 넣고 바로 돌아온다
            with self._ear_lock:  # 감시 스레드가 PortAudio 목록을 다시 읽는 중이면 기다린다 (머리 "-218" 잠금 순서)
                try:
                    ear.open()
                except Exception as exc:
                    if not self._no_card(sink, exc):
                        raise
                    # USB 카드가 없어서 못 열었다 (-240). 닫힌 채로 두면 카드가 돌아올 때 감시 스레드가 연다 (_reopen_ear).
                    # ⚠️ 락 안에서 둔다 - 여는 사이에 돌아온 카드를 감시 스레드가 「열 것이 없다」로 지나치지 않게
                    self._ear, self._ear_awaits_card = ear, True
                    _log.error("이어폰을 못 열었다 (%dHz) - USB 사운드카드가 없다. 꽂으면 연다. "
                               "그때까지 받은 발화는 소리로 안 난다 (자막은 뜬다): %s", rate, exc)
                    return
                self._ear = ear
        except Exception:
            # 단말에서 목 합성기(24000)로 띄우면 여기서 난다 (USB 카드가 그 값을 안 받는다).
            # 단말은 뜨고 받은 발화만 소리로 안 난다 - 오류로 적는다
            _log.exception("이어폰을 못 열었다 (%dHz). 받은 발화는 소리로 안 난다 (자막은 뜬다)", rate)
            return
        name = getattr(sink, "device_name", None)  # DeviceSink 만 있다. WavSink 에는 없다
        if getattr(sink, "fell_back_to_default", False):
            # DeviceSink 도 한 줄 적지만(「이름 조각에 걸리는 장치가 없다」) 그 줄만으로는 어디로
            # 열렸는지 모른다. 단말에서 그 길은 HDMI 다 - 끊김 0회로 멀쩡하게 끝나면서 소리만 안 들린다
            _log.warning("USB 사운드카드가 아닌 기본 출력 장치로 열렸다: %s - 단말이면 HDMI 라 이어폰에서 안 들린다", name)
        _log.info("이어폰 열림 (%dHz, %s)", rate, name or type(sink).__name__)

    def _no_card(self, sink, exc):
        """띄울 때 이어폰을 못 연 까닭이 「USB 카드가 없다」인가 (-240). 카드를 안 보는 회차면 늘 거짓 - 열어 줄 쪽이 없다.

        카드가 없으면 둘 중 하나로 막힌다: 이름으로 못 찾아 기본 장치로 떨어진 뒤 그 장치가 안 열린다 (11/13 ssafy-02) ·
        PortAudio 목록에는 남았는데 /proc 에 없다 (CardGoneError). 표본율처럼 카드가 있는데 막힌 것은 여기 안 든다.
        """
        if self._cards is None:
            return False
        return isinstance(exc, CardGoneError) or bool(getattr(sink, "fell_back_to_default", False))

    def _revive_ear(self):
        """이어폰 출력이 죽었으면 닫고, 닫혀 있으면 다시 연다 (S15P31E111-204, 머리 "-204"). 이어폰 스레드만 부른다.

        로그는 한 줄씩이다 - 죽음 감지(경고) · 다시 열기 성공(정보) · 실패(경고, LogGate) · 닫다 막힘(오류).
        카드가 없어 못 열면 여기서는 안 적는다. CardWatch 가 빠짐·다른 번호·돌아옴을 이미 한 줄씩 적는다.
        ⚠️ 띄울 때 못 연 이어폰(self._ear 가 None)은 다시 열어 보지 않는다. 그때는 까닭이 카드가 아니라
           표본율 같은 설정이라 (_open_ear) 재생마다 다시 열어도 같은 데서 막힌다.
        ⚠️ 띄울 때 USB 카드가 없어서 못 연 이어폰(_ear_awaits_card, -240)도 여기서는 안 연다. 카드가 돌아오면 감시 스레드가
           연다 (_reopen_ear) - 없는 동안 재생마다 기본 장치를 열다 막히는 일을 되풀이하지 않는다.
        ⚠️ _ear_lock 안에서 돈다 (-218). 감시 스레드가 같은 출력을 닫고 여는 일과 겹치지 않게. 로그도 락 안에서 적는다 -
           이 락을 기다리는 것은 감시 스레드뿐이라 표준 오류가 막혀도 루프 · 재생 스레드는 안 선다.
        """
        with self._ear_lock:
            self._revive_ear_locked()

    def _revive_ear_locked(self):
        ear = self._ear
        if ear is None or self._ear_stuck or self._ear_awaits_card:
            return
        if ear.is_open:
            stalled = ear.stalled_s
            if stalled <= EAR_DEAD_S:
                return
            unheard = ear.take_marks()  # 버릴 소리에 달린 첫 소리·재생 끝 표시 (-183). close_dead 가 지우기 전에 뗀다
            dropped, closed = ear.close_dead(EAR_ABORT_S)
            _log.warning("이어폰 출력이 죽었다 - 장치가 %.1f초 동안 소리를 안 가져갔다. 닫고 쌓인 소리 %.1f초를 버린다",
                         stalled, dropped / (CHANNELS * SAMPLE_WIDTH) / ear.samplerate)
            self._tell_unheard(unheard, "ear_dead")
            if not closed:
                self._ear_stuck = True
                _log.error("죽은 이어폰 출력을 닫다 %.1f초 넘게 막혔다 - 다시 열지 않는다. "
                           "백엔드를 다시 켜야 소리가 난다 (자막은 간다)", EAR_ABORT_S)
                return
        try:
            ear.open()
        except CardGoneError:
            return  # CardWatch 가 적었다. 다음 재생 때 다시 본다
        except Exception as exc:
            if self._reopen_gate.fail():
                _log.warning("이어폰 출력을 다시 못 열었다 - 다음 재생 때 다시 본다 (자막은 간다): %s", exc)
            return
        self._reopen_gate.clear()
        _log.info("이어폰 출력을 다시 열었다 (%dHz, %s)", ear.samplerate,
                  getattr(ear.sink, "device_name", None) or type(ear.sink).__name__)

    def _speak(self, item):
        """넘어온 구를 합성해 이어폰 통에 넣는다. 다 넣으면 돌아온다 - 다 들린 것은 아니다."""
        play = item.play
        ear = self._ear
        # 닫힌 이어폰(-204: 죽어서 닫았는데 카드가 아직 없다)에는 합성하지 않는다. 넣어도 버려지고 CPU 만 쓴다
        if ear is None or not ear.is_open or not self._tts.is_ready:
            if self._drop_gate.fail():
                _log.warning("소리를 못 낸다 - 합성 모델이나 이어폰이 안 열렸다 (위 오류). 자막은 간다: [%s] %s",
                             play.sender, self._shown(play.text))
            self._log.event(Stage.DROPPED, item.utt, reason="not_ready")
            return
        self._drop_gate.clear()
        lang = item.lang  # 재생 스레드가 옮긴 그 언어다 (_play)
        # 목소리: **말한 사람이 고른 것**(Play.voice) → 없으면 내 설정 → 그것도 없으면 합성기 기본값. 발화마다 고르므로
        # 진행자가 남성, 참여자가 여성을 골랐으면 듣는 쪽에서 둘이 다른 목소리로 들린다. 합성기는 구마다 voice 를 읽는다
        # (interp.tts.supertonic _generate) - 이어폰 스레드만 쓰는 자리라 락이 없다
        sid = VOICE_SID.get(play.voice, VOICE_SID.get(self._voice, self._voice_default))
        if sid is not None:
            self._tts.voice = sid
        voice_note = f"{play.voice} (말한 사람)" if play.voice in VOICE_SID else f"{self._voice} (내 설정)" if self._voice in VOICE_SID else "기본"
        # 발화 번호를 **여기서 받아 쥐고** write 마다 준다. 중단된 발화의 늦은 조각이 이 번호로 걸러진다 (audio_out.py)
        utterance = ear.begin()
        received = time.monotonic()
        synthesize = lambda clause: self._tts.synthesize(clause, lang)  # noqa: E731
        write = lambda pcm: ear.write(pcm, utterance)  # noqa: E731
        trace = None
        if self._tracing:
            trace = PlayTrace(self._log, item.utt, ear, item.cmd_ns)
            synthesize, write = trace.synthesize(synthesize), trace.write(write)
        speaking = Speaking(synthesize, write, self._tts.samplerate, fill_first=self._fill_first)
        said = []
        stopped = False
        try:
            while True:
                clause = self._next_clause(item)
                if clause is None:
                    stopped = self._stopping.is_set() or item.cancel.is_set()
                    break
                said.append(clause)
                speaking.say(clause)
            if not stopped:
                speaking.end()  # ⚠️ 그만둘 때는 안 부른다 - 쌓아 둔 소리를 이어폰에 쏟는다 (play.py)
        finally:
            ear.finish()  # 터져도 「여기까지」를 알린다. 안 하면 뒤의 조용함이 끊김으로 세어진다
            if speaking.started and speaking.audio_bytes:  # 통에 소리를 넣었다. 다 넣은 뒤에도 더 들린다 (_stop_play, -242)
                with self._play_lock:
                    if not item.cancel.is_set():  # 멈춘 발화의 소리는 _stop_play 가 이미 비웠다
                        self._sounding = play.sender
        if trace is not None and said and not stopped:
            # 터진 발화는 _ear_work 가, 끼어들기로 멈춘 발화는 _stop_play 가 dropped 로 적는다. 끝내기로 멈춘 발화는 안 적는다.
            # 구가 하나도 안 왔으면 재생 스레드가 적는다 (_play · _play_work)
            trace.finish(speaking, self._tts.samplerate, ear.playback.starved)
        made = time.monotonic() - received
        _log.info(
            "재생 [%s] 발언 %d-%d (%s, %s, 목소리 %s): 구 %d개 (시작 전 쌓은 구 %d개) · 첫 조각 %s · 소리 %.1f초 · "
            "만드는 데 %.2f초 · 끊김 %d회%s · %s",
            play.sender, play.turn, play.index, lang, "옮김" if play.translate else "그대로", voice_note,
            speaking.clauses, speaking.held_before_start,
            f"{speaking.started_at - received:.2f}초" if speaking.started_at is not None else "없음",
            speaking.audio_bytes / 2 / self._tts.samplerate, made, ear.playback.starved,
            " · **재생 멈춤으로 잘렸다**" if item.cancel.is_set() else "", self._shown(" ".join(said)),
        )

    def _next_clause(self, item):
        """다음 구를 기다린다. 더 없거나(None) 그만둘 때는 None 을 돌려준다.

        ⚠️ **자다 깨서 표를 본다.** 그냥 get() 으로 막으면, 번역이 늦어지는 동안 끝내기도
           끼어들기도 못 본다 - 단말에 주어진 5초가 거기서 샌다 (_CLAUSE_WAIT_S).
        """
        while True:
            if self._stopping.is_set() or item.cancel.is_set():
                return None
            try:
                return item.clauses.get(timeout=_CLAUSE_WAIT_S)
            except queue.Empty:
                continue

    def _tell_unheard(self, tags, reason, told=()):
        """안 울리고 떼어 낸 표시(EarOutput.take_marks)의 발화마다 dropped 한 줄 (-183).

        부르는 자리는 둘이다 - 이어폰 스레드의 _revive_ear (ear_dead), 루프 스레드의 _stop_play (stopped). 둘 다 락 밖이다.
        표시는 한 발화에 둘(첫 소리 · 재생 끝)까지라 발화로 한 번만 센다. told 에 든 발화는 이미 적었다.
        첫 소리가 이미 울린 발화도 적는다 - 나머지 소리가 안 나갔다. 계측이 꺼져 있으면 표시가 안 달려 tags 가 비어 있다.
        """
        seen = set(told)
        for _stage, utt, _extra, _since in tags:
            if utt not in seen:
                seen.add(utt)
                self._log.event(Stage.DROPPED, utt, reason=reason)

    def _heard_work(self):
        """장치 스레드가 찍은 첫 소리 · 재생 끝을 줄로 쓴다. 장치 스레드에서는 I/O 를 못 한다 (audio_out.py _pull)."""
        while True:
            item = self._heard.get()
            if item is _STOP:
                return
            (stage, utt, extra, since_ns), at_ns = item
            if since_ns is not None:
                extra = {**extra, "from_cmd_ms": round((at_ns - since_ns) / 1e6, 1)}
            try:
                self._log.event(stage, utt, at_ns=at_ns, **extra)
            except Exception:
                _log.exception("계측 줄을 쓰다 예외가 발생했다: %s", stage)

    def _close_ear(self):
        # ⚠️ _ear_lock 을 쥔다 (-218). 감시 스레드가 닫거나 여는 중이면 그것이 끝나기를 기다린다 (많아야 EAR_ABORT_S)
        with self._ear_lock:
            self._close_ear_locked()

    def _close_ear_locked(self):
        ear, self._ear = self._ear, None
        if ear is None:
            return
        try:
            if ear.stalled_s > EAR_DEAD_S:
                # 죽은 출력에 stop() 을 부르면 남은 버퍼가 나가기를 기다린다 - 끝내기 시한을 넘길 수 있다 (-204)
                if not ear.close_dead(EAR_ABORT_S)[1]:
                    _log.error("죽은 이어폰 출력을 닫다 %.1f초 넘게 막혔다 - 버려 두고 끝낸다", EAR_ABORT_S)
                return
            ear.close()  # 통을 비우고 장치를 닫는다. 끊긴 횟수는 EarOutput 이 적는다
        except Exception:
            _log.exception("이어폰을 닫다 예외가 발생했다")

    # ---- 카드 감시 스레드: 빠지면 닫고 돌아오면 연다 (S15P31E111-218, 머리 "-218") ----

    def _on_card(self, event):
        """빠짐 · 돌아옴 하나 (alsa_card.CardEvent). **감시 스레드**에서 불린다. 줄은 CardMonitor 가 이미 적었다.

        돌아옴은 할 일을 걸어 두기만 한다. 실제로 맞추고 여는 것은 바로 뒤의 _card_tick 이다 - 실패하면 다음 읽기에서
        다시 해 봐야 해서 한 자리에 모았다.
        """
        if self._stopping.is_set():
            return
        self.screen.audio(event.present)
        if event.present:
            self._card_back = (event.card, self._card_now() + REOPEN_TRY_S)
            self._card_reloaded = False
            return
        self._card_back = None  # 돌아온 뒤 하던 일을 거둔다. 또 빠졌다
        if event.card is None:
            return  # 띄울 때부터 없다. 닫을 것이 없다 (이어폰이 기본 장치로 열렸으면 -204 처럼 그대로 둔다)
        self._commands.put(_CARD_GONE)  # 마이크는 작업 스레드만 여닫는다 (MicInput 에 락이 없다) → _lose_mic
        self._shut_ear()

    def _card_tick(self):
        """감시 스레드가 읽을 때마다. 돌아온 카드가 있으면 PortAudio 목록을 맞추고 이어폰을 연다. 시한이 차면 접는다."""
        back = self._card_back
        if back is None or self._stopping.is_set():
            return
        card, until = back
        # ⚠️ 시한을 **먼저** 본다. 아래가 예외를 내면(목록을 읽다 터졌다) 그 뒤에 두었을 때 영영 안 닿는다
        if self._card_now() > until:
            self._card_back = None
            if self._card_reloaded:
                _log.warning("오디오 장치가 돌아왔는데 %.0f초 안에 이어폰을 못 열었다 - 다음 재생 때 다시 본다 (자막은 간다)",
                             REOPEN_TRY_S)
            else:
                _log.warning("오디오 장치가 card%d 로 돌아왔는데 %.0f초 안에 PortAudio 목록을 못 다시 읽었다 - "
                             "백엔드를 다시 켜야 잡는다 (자막은 간다)", card.num, REOPEN_TRY_S)
                # 입력 쪽만 끝내 안 떴고 재생 쪽은 목록에 있으면 이어폰은 연다 (-241). 안 열면 카드 없이 켠 단말(-240)은
                # 소리까지 영영 없다. 마이크는 못 찾은 채다 - 위 줄대로 백엔드를 다시 켜야 한다
                if self._portaudio.knows(card):
                    self._reopen_ear()
            return
        if not self._card_reloaded:
            self._leave_default_output()
            self._card_reloaded = self._reload_portaudio(card)
        if self._card_reloaded and self._reopen_ear():
            self._card_back = None

    def _shut_ear(self):
        """오디오 장치가 빠졌다. 열린 이어폰을 바로 닫는다 - 다음 재생을 안 기다린다. **감시 스레드**.

        닫는 길은 -204 의 죽은 출력과 같다(close_dead: 쌓인 소리를 버리고 abort, EAR_ABORT_S 까지만). 빠진 카드에 stop() 을
        부르면 남은 버퍼가 나가기를 기다린다 - 나갈 곳이 없다. 닫다 막히면 _ear_stuck 이 서고 그 뒤로 다시 안 연다 (-204 와 같다).
        """
        with self._ear_lock:
            ear = self._ear
            if ear is None or not ear.is_open:
                return
            unheard = ear.take_marks()  # 버릴 소리에 달린 첫 소리 · 재생 끝 표시 (-183). 닫기 전에 뗀다
            dropped, closed = ear.close_dead(EAR_ABORT_S)
            if not closed:
                self._ear_stuck = True
        _log.info("이어폰 출력을 닫았다 (오디오 장치 빠짐). 쌓인 소리 %.1f초를 버린다",
                  dropped / (CHANNELS * SAMPLE_WIDTH) / ear.samplerate)
        self._tell_unheard(unheard, "ear_dead")
        if not closed:
            _log.error("빠진 카드의 이어폰 출력을 닫다 %.1f초 넘게 막혔다 - 다시 열지 않는다. "
                       "백엔드를 다시 켜야 소리가 난다 (자막은 간다)", EAR_ABORT_S)

    def _leave_default_output(self):
        """USB 카드가 돌아왔는데 이어폰이 기본 장치(단말이면 HDMI)로 열려 있으면 닫는다 (-240). **감시 스레드**.

        카드 없이 켰는데 기본 장치가 열린 단말이다 (모니터가 소리를 받는다). 그대로 두면 그 스트림 때문에 PortAudio 목록을
        못 다시 읽고 소리는 HDMI 에 남는다. 닫으면 바로 뒤의 _reload_portaudio · _reopen_ear 가 USB 카드로 연다.
        기본 장치는 살아 있으므로 abort 가 아니라 close 로 닫는다 (_reopen_ear 가 기본 장치로 열린 것을 닫는 것과 같다).
        """
        with self._ear_lock:
            ear = self._ear
            if (self._stopping.is_set() or ear is None or not ear.is_open
                    or not getattr(ear.sink, "fell_back_to_default", False)):
                return
            unheard = ear.take_marks()  # 버릴 소리에 달린 첫 소리 · 재생 끝 표시 (-183). 닫기 전에 뗀다
            ear.close()
        _log.info("기본 출력 장치로 열려 있던 이어폰을 닫았다 (오디오 장치 돌아옴) - USB 사운드카드로 다시 연다")
        self._tell_unheard(unheard, "ear_dead")

    def _reload_portaudio(self, card):
        """돌아온 카드를 PortAudio 목록이 모르면(다른 번호로 돌아왔다) 다시 읽는다. 맞췄거나 할 일이 없으면 참. **감시 스레드**.

        ⚠️ 열린 스트림이 0개일 때만 읽는다 (alsa_card.PortAudio.reload). 빠질 때 마이크 · 이어폰을 닫았으므로 보통 0 이다.
           남아 있으면(마이크를 아직 닫는 중 · 닫다 막힌 스트림) 거짓을 돌려주고 다음 읽기에서 다시 해 본다.
        ⚠️ _ear_lock 을 쥔다 - 이어폰 스레드가 그 사이에 열지 않게. 마이크 열기와는 PortAudio.lock 이 가른다 (머리 "-218")
        """
        with self._ear_lock:
            if self._stopping.is_set():
                return True  # 끝내는 중이다. 할 일이 없다 (_close_threads)
            # 마이크가 달린 카드면 **입력 쪽까지** 목록에 떠야 안다고 친다 (-241). 재생 쪽만 뜬 목록으로 이어폰을 열면
            # 그 스트림 때문에 목록을 못 다시 읽고, 마이크는 백엔드를 다시 켤 때까지 이름으로 못 찾는다 (11/13 ssafy-02).
            # 같은 번호로 돌아온 카드도 여기서 걸린다 - 입력 쪽이 빠진 낡은 목록이면 다시 읽는다
            capture = self._card_captures(card)
            if self._portaudio.knows(card, capture=capture):
                return True
            why = self._portaudio.reload()
            # ⚠️ 다시 읽은 뒤에도 본다. 카드가 /proc 에 뜬 직후라 장치 파일을 아직 못 열면 PortAudio 가 훑을 때 그 카드를
            #    빼먹는다(짐작, 파이에서 안 봤다). 그 목록으로 열면 기본 장치(단말이면 HDMI)로 떨어져 거기 남는다
            if why is None and not self._portaudio.knows(card, capture=capture):
                why = (f"다시 읽었는데 목록에 card{card.num} 의 입력 쪽이 아직 없다" if self._portaudio.knows(card)
                       else f"다시 읽었는데 목록에 card{card.num} 가 아직 없다")
        if why is None:
            self._card_gate.clear()
            return True
        if self._card_gate.fail():
            _log.warning("오디오 장치가 card%d 로 돌아왔는데 PortAudio 목록을 아직 못 다시 읽는다 (%s) - 다시 해 본다",
                         card.num, why)
        return False

    def _card_captures(self, card):
        """돌아온 카드에 마이크 쪽이 있나 (/proc, -241). 옛 모양의 가짜(captures 가 없다)는 「없다」로 친다."""
        captures = getattr(self._cards, "captures", None)
        return bool(captures(card.num)) if captures is not None else False

    def _reopen_ear(self):
        """닫힌 이어폰을 돌아온 카드로 다시 연다. 열었거나 열 것이 없으면 참, 다시 해 볼 일이면 거짓. **감시 스레드**.

        열 것이 없다 = 이어폰이 없다(띄울 때 설정 때문에 못 열었다 · 합성 모델을 아직 올리는 중) · 닫다 막혔다 · 이미 열려 있다.
        띄울 때 USB 카드가 없어서 못 연 이어폰(_ear_awaits_card, -240)도 여기서 연다.
        """
        with self._ear_lock:
            ear = self._ear
            if self._stopping.is_set() or ear is None or self._ear_stuck or ear.is_open:
                return True
            try:
                ear.open()
            except CardGoneError:
                return False  # CardWatch 가 적었다. 다음 읽기에서 다시 본다
            except Exception as exc:
                failed = exc
            else:
                failed = None
                if getattr(ear.sink, "fell_back_to_default", False):
                    # 돌아온 USB 카드를 목록에서 못 찾아 기본 장치(단말이면 HDMI)로 열렸다. 거기 두면 그 스트림 때문에 목록을
                    # 다시 못 읽고 소리는 HDMI 로 간다 - 닫고 다시 해 본다
                    ear.close()
                    failed = RuntimeError("USB 카드가 아닌 기본 출력 장치로 열렸다")
                else:
                    self._ear_awaits_card = False  # 이제 여느 이어폰이다. 죽으면 재생 때도 다시 연다 (_revive_ear)
        if failed is not None:
            if self._reopen_gate.fail():
                _log.warning("오디오 장치가 돌아왔는데 이어폰 출력을 아직 못 연다 - 다시 해 본다: %s", failed)
            return False
        self._reopen_gate.clear()
        _log.info("이어폰 출력을 다시 열었다 (오디오 장치 돌아옴, %dHz, %s)", ear.samplerate,
                  getattr(ear.sink, "device_name", None) or type(ear.sink).__name__)
        return True

    @staticmethod
    def _close_model(model):
        """close() 는 래퍼 계약(mt/base.py · tts/base.py)에 없다. 가진 엔진(quickmt · gemma)만 부른다."""
        close = getattr(model, "close", None) if model is not None else None
        if close is None:
            return
        try:
            close()
        except Exception:
            _log.exception("모델을 닫다 예외가 발생했다: %s", model.name)

    # ---- 소스 스레드 (블록이 오는 자리) ----

    def _deliver(self, pcm):
        """블록 하나. **소스 스레드**에서 불린다.

        ⚠️ 예산은 블록당 20 ms 다. 파이 실측 2026-11-04: 받는 쪽이 25 ms 를 쓰면 199개 중
           126개만 왔다(31회 흘림). 넘기면 늦게 오는 게 아니라 **잃는다.** 그래서 여기서
           하는 일은 세기 · 길이 확인 · 크기 재기(-197) · 받아 적는 쪽에 먹이기 넷뿐이다. 먹이는 데
           드는 값은 노트북 중앙값 0.04 ms · 파이 0.01 ms 로 예산의 0.2% 라 큐를 따로 두지 않는다
           (asr_in.py 머리). 크기 재기는 노트북 0.021 ms 다 (mic_meter.py 머리).

        ⚠️ 이 스레드에서 close() 를 부르면 안 된다 — 소스를 멈추는 일이 바로 이 스레드가
           끝나기를 기다린다. MicInput 이 MicContractError 로 알려 준다. 닫는 일은 작업
           스레드가 한다.
        """
        self._blocks += 1
        if self._tracing:
            self._last_block = (self._blocks, time.monotonic_ns())
        if len(pcm) != BLOCK_BYTES and self._block_gate.fail():
            _log.warning("블록 길이가 %d바이트가 아니다: %d바이트", BLOCK_BYTES, len(pcm))
        self._meter.feed(pcm)  # 크기. 노트북 11 µs (mic_meter.py 머리)
        if self._asr is not None:
            # 예외가 발생하면 MicInput 이 받아 이 블록만 버리고 마이크는 계속 돈다
            # (audio_in.py MicInput._deliver). 그 횟수는 MicInput.consumer_errors 에 쌓인다
            self._asr.feed(pcm)

    # ---- 받아 적는 쪽 스레드 · 무음 재는 스레드 ----

    def _on_text(self, text, lang):
        """문장 하나가 확정됐다. **받아 적는 쪽의 작업 스레드**에서 불린다.

        ⚠️ 여기서 A 를 바로 부르면 안 된다. _send 가 to_control 로 넘기고, to_control 이
           loop.call_soon_threadsafe 로 루프에 넘긴다 (contract/events.py "스레드").
        """
        # ⚠️ 세션은 문장이 확정된 지금이 아니라 **그 발언의 MicOpen 을 받은 때**의 것이다. 세션이 끝나고
        #    asr.stop() 이 마무리한 마지막 문장도 제 세션으로 남는다 (session_log.py 머리 "세션 번호")
        # ⚠️ 번호와 세션을 **한 번에** 읽는다 (__init__ 의 _opened)
        opened = self._opened
        turn, session = opened if opened is not None else (None, None)
        if turn is None:
            # 열린 개방이 없다. _turn 은 asr.stop() 이 돌아온 뒤에 지우므로 늦은 문장도
            # 번호를 받는다 - 그래도 나면 번호 없이 보낼 수는 없어 버리고 적는다
            _log.warning("발언 번호가 없는데 문장이 왔다. 버린다: %s", self._shown(text))
            return
        self._said_at.append(time.monotonic())
        self._silence.mark()  # 글자가 나왔다. 무음을 처음부터 다시 잰다
        local_id = uuid.uuid4().hex
        if self._tracing:
            self._trace_spoken(turn, session, lang, text, local_id)  # ⚠️ A 에 넘기기(_flush) 전에 적는다
        suspects = self._suspects(text, lang)
        with self._out_lock:
            if self._out_closed:
                suspects = None  # 끝내는 중이다. 화면이 닫혀 고를 사람이 없다 (머리 "-191" 조합표 ④)
            entry = _Outgoing(turn, lang, text, local_id, suspects, session)
            if suspects is not None:
                self._held[local_id] = entry
                self._arm(entry)
            self._outbox.append(entry)
            self._flush()
            # 화면에도 올린다. ⚠️ 자기 발화는 **MQTT 를 돌아오지 않는다** - A 가 제 발화를 재생
            # 쪽으로 안 보내므로, 이 단말 화면에 띄울 길은 여기뿐이다 (계약 §5-4)
            # ⚠️ 락 **안에서** 부른다. 이 문장의 suggest.done 보다 먼저 루프에 넘어가야 한다 (머리 "-201").
            #    spoken 은 call_soon_threadsafe 로 넘기기만 하고 돌아온다 - _send 와 같은 까닭으로 락 안에서 된다
            self.screen.spoken(turn, lang, text, suspects, local_id,
                               self._hold_s if suspects is not None else None)

    def _trace_spoken(self, turn, session, lang, text, local_id):
        """말 끝 · STT 결과 줄. local_id 가 A 의 mqtt_pub 줄과 잇는다 (contract Spoken.local_id).

        VAD 구간 끝은 넣은 소리 기준 초다. 마지막 블록 시각에서 그 차이만큼 되돌려 이 단말 시계로 옮긴다.
        블록을 잃어도 어긋남이 쌓이지 않게 첫 블록이 아니라 마지막 블록에 맞춘다.
        ⚠️ 블록이 도착한 시각이지 소리가 입에서 나온 시각이 아니다. 블록 하나(20 ms) + 장치 버퍼만큼 늦게 찍힌다.
        session 은 그 발언의 MicOpen 을 받은 때의 것이다 (_on_text). 늦은 문장(D-32)도 제 세션으로 적힌다.
        """
        asr = self._asr  # 작업 스레드가 None 으로 바꿀 수 있다. 한 번만 읽는다
        end_s = asr.speech_end_s if asr is not None else None
        stt_ms = None
        if end_s is not None:
            blocks, last_ns = self._last_block
            at_ns = last_ns - int(max(0.0, blocks * BLOCK_FRAMES / SAMPLE_RATE - end_s) * 1e9)
            self._log.event(Stage.SPEECH_END, session=session, turn=turn, local_id=local_id, at_ns=at_ns)
            stt_ms = round((time.monotonic_ns() - at_ns) / 1e6, 1)
        self._log.event(Stage.ASR_DONE, session=session, turn=turn, local_id=local_id, lang=lang, text=text, stt_ms=stt_ms)

    def _shown(self, text):
        """사람용 줄에 쓸 글. --log-text 일 때만 원문이다 (2026-11-06 결정)."""
        return text if self._log.keep_text else f"{len(text)}자"

    def _brief(self, event):
        """사람용 줄에 쓸 사건. 원문이 든 둘(Spoken · Play)은 글을 _shown 으로 바꾼다."""
        if isinstance(event, (Spoken, Play)) and not self._log.keep_text:
            return f"{type(event).__name__}(발언 {event.turn}, {len(event.text)}자)"
        return repr(event)

    # ---- 오인식 밑줄 (S15P31E111-191, 머리 "-191") ----

    def _suspects(self, text, lang):
        """의심 단어 목록. 없거나 기능이 꺼져 있거나 붙은 화면이 없으면 None. **받아 적는 쪽의 작업 스레드**에서 불린다.

        lang 은 이 문장을 받아 적은 언어다 - 그 언어의 찾는 것을 쓴다 (-203). 발언 중에 화면에서 언어를 바꿔도
        이 발언의 문장은 받아 적은 언어 그대로라 어긋나지 않는다.

        노트북 중앙 0.37 ms · 최대 1.9 ms 라 이 스레드에서 불러도 된다 (2026-11-08, 1400회).
        ⚠️ 예외가 발생해도 문장을 잃지 않는다 - 밑줄 없이 그대로 보낸다.
        """
        suggester = self._suggesters.get(lang)
        if suggester is None or self._hold_s <= 0:
            return None
        if not self.screen.attached():
            # 고를 사람이 없다 (화면 앱이 아직 안 붙었다 · 끊겼다). 붙잡아 봐야 늦게 나갈 뿐이다 (머리 "-201")
            return None
        try:
            suspects = suggester.suggest(text)
        except Exception:
            if self._suggest_gate.fail():
                _log.exception("의심 단어를 찾다 예외가 발생했다. 밑줄 없이 보낸다: %s", self._shown(text))
            return None
        self._suggest_gate.clear()
        return list(suspects) or None

    def _arm(self, entry):
        """보류 타이머를 (다시) 건다. ⚠️ _out_lock 을 잡은 채 부른다."""
        if entry.timer is not None:
            entry.timer.cancel()
        timer = threading.Timer(self._hold_s, lambda: self._expire(entry, timer))
        timer.daemon = True
        timer.name = "suggest-hold"
        entry.timer = timer
        timer.start()

    def _expire(self, entry, timer):
        """보류 시간이 다 됐다. **타이머 스레드**에서 불린다."""
        with self._out_lock:
            # ⚠️ cancel 이 늦어 이미 떠 버린 옛 타이머다 (touch · pick 과 겹친 자리). 지나간다
            if entry.timer is not timer or self._held.get(entry.local_id) is not entry:
                return
            self._release(entry, entry.text, "시간 초과")

    def _on_suggest(self, kind, payload):
        """화면이 보낸 suggest.* 명령 하나. **루프 스레드**에서 불린다 (screen_ws.py _suggest).

        payload 의 localId 가 글자인 것은 화면 서버가 봤다. 나머지는 여기서 본다.
        """
        local_id = payload["localId"]
        picked = None
        with self._out_lock:
            entry = self._held.get(local_id)
            if entry is None:
                # 이미 보냈다 (타이머가 먼저 갔다 · 앞의 명령이 보냈다) 또는 모르는 번호다
                _log.info("보류 중이 아닌 문장에 온 명령이라 버린다: %s %s", kind, local_id)
                return
            if kind == "suggest.touch":
                if entry.touched:
                    _log.info("두 번째 touch 라 버린다. 타이머는 그대로 간다: %s", local_id)
                    return
                entry.touched = True
                _log.info("touch 를 받았다. 보류 시간을 처음부터 다시 잰다 (%.1f초): %s", self._hold_s, local_id)
                self._arm(entry)
                return
            if kind == "suggest.keep":
                self._release(entry, entry.text, "그대로")
                return
            start, end, term = payload.get("start"), payload.get("end"), payload.get("term")
            # ⚠️ type() 으로 본다. isinstance 로 보면 true 가 1 로 통과한다
            spot = next((x for x in entry.suspects
                         if type(start) is int and type(end) is int and (x.start, x.end) == (start, end)), None)
            if spot is None or term not in [c.term for c in spot.candidates]:
                # 화면이 가리킨 자리나 후보가 보낸 밑줄과 다르다. 고치지 않고 타이머에 맡긴다
                _log.warning("고른 자리나 후보가 밑줄과 맞지 않아 버린다: %.200r", payload)
                return
            # ⚠️ 보내기(_release) **앞에** 적는다. 뒤에 적으면 바로 나간 문장은 spoken → picked, 앞 문장에
            #    막힌 문장은 picked → spoken 으로 순서가 갈린다. 짝은 local_id 로 맞춘다
            self._record("picked", entry.session, sender=self._device_no, turn=entry.turn, lang=entry.lang,
                         text=term, heard=spot.heard, local_id=local_id)
            self._release(entry, entry.text[:start] + term + entry.text[end:], "고름")
            picked = (spot.heard, term, entry.lang)
        try:
            self._picked(*picked)
        except Exception:
            # 넘기다 실패해도 문장은 이미 나갔다. 루프 스레드라 올려 보내면 화면 처리기가 죽는다
            _log.exception("고른 후보를 넘기다 예외가 발생했다: %r", picked)

    def _release(self, entry, text, why):
        """보류를 풀고 보낼 수 있으면 보낸다. ⚠️ _out_lock 을 잡은 채 부른다."""
        del self._held[entry.local_id]
        entry.timer.cancel()
        entry.timer = None
        entry.text = text
        entry.ready = True
        _log.info("보류한 문장을 보낸다 (%s): %s", why, self._shown(text))
        # ⚠️ _flush **앞에** 알린다. 화면에 필요한 것은 「정해졌다」이지 「나갔다」가 아니다 (머리 "-201")
        try:
            self.screen.suggest_done(entry.local_id, text, _BY[why])
        except Exception:
            # 락을 잡은 채다. 알림 하나 때문에 문장이 안 나가면 안 된다
            _log.exception("suggest.done 을 화면에 넘기다 예외가 발생했다: %s", entry.local_id)
        self._flush()

    def _flush(self):
        """줄 앞에서부터 결정된 문장을 보낸다. ⚠️ _out_lock 을 잡은 채 부른다."""
        while self._outbox and self._outbox[0].ready:
            entry = self._outbox.popleft()
            sent = self._send(Spoken(turn=entry.turn, lang=entry.lang, text=entry.text, local_id=entry.local_id,
                                     voice=self._voice))
            # 넘긴 글 그대로 남긴다 - 후보를 골랐으면 고친 글이다 (session_log.py 머리 표).
            # ⚠️ A 에 못 넘긴 문장(루프가 닫혔다)은 안 남긴다. 넘긴 뒤 A 가 버리는 것은 B 가 모른다 -
            #    spoken 은 「A 에 넘긴 글」이다 (session_log.py 머리 표)
            if sent:
                self._record("spoken", entry.session, sender=self._device_no, turn=entry.turn, lang=entry.lang,
                             text=entry.text, local_id=entry.local_id)

    # ---- 세션 로그 (S15P31E111-192, device/session_log.py) ----

    def _session(self):
        """지금 열린 세션 번호. 세션 밖이면 None. 세션 로그(_record)와 계측 줄이 같이 읽는다 (-183).

        ⚠️ 세션 로그를 안 쓰는 회차에도 번호를 준다 - 계측 줄의 키에 든다. 기록은 _record 가 따로 거른다.
        """
        return self._session_id

    def _record(self, kind, session, **row):
        """한 행을 큐에 넣는다. 어느 스레드에서 불러도 된다 - 디스크는 기록 스레드가 쓴다.

        ⚠️ 예외를 올려 보내지 않는다. 부르는 자리가 루프 · 받아 적는 쪽 · 재생 · 보류 타이머 스레드이고, 그중
           _flush · _on_suggest 는 _out_lock 을 잡은 채다. 기록 하나 때문에 발화가 안 나가면 안 된다.
        """
        if self._session_log is None or session is None:
            return
        try:
            self._session_log.add(kind, session, **row)
        except Exception:
            if self._record_gate.fail():
                _log.exception("세션 로그에 %s 행을 못 넣었다", kind)
        else:
            self._record_gate.clear()

    def _send_held(self):
        """끝낼 때. 보류 중인 문장을 고치지 않고 받은 순서대로 보낸다 (머리 "-191" 조합표 ④).

        ⚠️ 버리지 않는다 - 이 뒤에 오는 늦은 문장은 나가므로, 버리면 앞 말만 빠진다.
        """
        with self._out_lock:
            self._out_closed = True
            for entry in list(self._held.values()):
                self._release(entry, entry.text, "끝내기")

    def _on_silence(self, turn):
        """무음이 한도에 닿았다. **무음을 재는 스레드**에서 불린다. 개방 한 번에 한 번이다."""
        _log.info("무음이 한도에 닿았다 (발언 %s). A 에 알린다 - %s", turn, self._silence_why())
        self._send(SilenceReached(turn))

    def _silence_why(self):
        """반납 줄에 붙이는 세 시각 (-197). 셋을 같이 보면 왜 무음으로 봤는지 갈린다.

          말소리 · 큰 소리 둘 다 최근   말소리만으로 늘리는 한계에 닿았다 (메아리 · 걸러지는 말, silence.py)
          말소리 오래됨 · 큰 소리 최근  말이 아닌 소리
          말소리 최근 · 큰 소리 오래됨  작은 말 (문턱 아래)
          둘 다 오래됨              조용했다
        「최근」은 한도보다 짧게 전이라는 뜻이다.
        """
        now = time.monotonic()

        def ago(at, none="없음"):
            return none if at is None else f"{now - at:.1f}초 전"

        said = self._said_at
        # 말소리 None 은 「이번 발언에 없었다」와 「VAD 를 안 돌리는 엔진이라 모른다」 둘 다다
        return (f"마지막 문장 {ago(said[-1] if said else None)} · 말소리 {ago(self._vad_voice_at(), '없음·모름')} · "
                f"문턱({self._meter.loud_dbfs:.0f} dBFS) 넘은 소리 {ago(self._meter.loud_at)}")

    def _vad_voice_at(self):
        """받아 적는 쪽 VAD 가 마지막으로 말소리를 본 시각. 모르면 None (asr_in.py AsrInput.voice_at)."""
        asr = self._asr  # 작업 스레드가 None 으로 바꿀 수 있다. 한 번만 읽는다
        return asr.voice_at if asr is not None else None

    def _heard_voice_at(self):
        """무음 시계가 보는 말소리 시각 (-197). VAD 말소리와 문턱 넘은 1초 크기 중 **이른** 쪽이다.

        둘 다 「마지막으로 그랬던 시각」이라, 이른 쪽을 고르면 「둘이 다 최근에 있었다」가 된다.
          작은 말   VAD 는 최근 · 크기는 오래됨 → 오래된 값 → 시계를 못 민다
          큰 잡음   크기는 최근 · VAD 는 오래됨 → 오래된 값 → 시계를 못 민다
        둘 중 하나라도 모르면 None - 문장만 본다 (고치기 전과 같다).
        """
        voice = self._vad_voice_at()
        loud = self._meter.loud_at
        if voice is None or loud is None:
            return None
        return min(voice, loud)

    def _send(self, event):
        """B → A. 어느 스레드에서 불러도 된다 - to_control 이 루프에 넘긴다. 넘겼으면 참."""
        to_control = self._to_control
        if to_control is None:
            # start() 전이다. 계약대로면 날 수 없는 자리라 버리고 적는다
            _log.warning("A 쪽 입구가 아직 없다. 버린다: %s", self._brief(event))
            return False
        try:
            to_control(event)
        except RuntimeError:
            # ⚠️ 루프가 이미 닫혔다. 끝내는 중에 마지막 문장이 오는 자리다 (D-32).
            #    올려 보내면 받아 적는 쪽의 작업 스레드가 통째로 죽는다. 그 스레드는
            #    asr.stop() 이 기다리는 스레드라, 죽으면 끝내기가 _JOIN_S 를 다 쓴다
            if self._send_gate.fail():
                _log.warning("루프가 닫혀 A 에 못 넘겼다: %s", self._brief(event))
            return False
        return True
