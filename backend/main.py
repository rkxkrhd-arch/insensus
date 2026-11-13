# main.py: 단말 시작점. control · device 를 함께 import 하는 곳은 여기 하나다 (contract/events.py "패키지 배치와 실행")
#
# 돌려 보기 (backend/ 에서)
#   cd backend && ~/e111/venv-backend/bin/python -m main --name ssafy-02 --gpio
#   화면 앱 서버(httpd.py)가 여기서 같이 뜬다. 그래서 python -m control.node 와 같지 않다
#   ⚠️ **윈도에서는 이 파일이 안 뜬다** — 깃발과 상관없이 그렇다. node.run 이 부르는
#      loop.add_signal_handler 를 윈도 asyncio 가 안 갖는다 (device_b.py 머리에 자세히)
#
# --gpio: 버튼(아케이드 버튼, device/gpio_in.py)을 붙인다. 가짜 B 면 누름이 친 /btn 과 같은 길로 가고(fake_b.py),
#         --mic 이면 진짜 B 가 핀을 열어 누름을 ButtonPress 로 A 에 보낸다(device_b.py). 기본은 꺼짐
#         --mic 이면 진짜 B 가 **상태 LED**(device/gpio_led.py)도 연다 (S15P31E111-174). 가짜 B 회차에는 LED 가 없다
#         --mic 이면 다이얼(회전 · 누름)도 붙는다. A 를 안 거치고 화면 /ws 로 간다(screen_ws.py 머리 "다이얼")
# --mic: 진짜 단말 입출력 객체(device/device_b.py)를 붙인다. 발언권을 받으면 마이크가 실제로 열리고,
#        받아 적은 문장이 발화로 나간다. 무음이 한도에 닿으면 발언권을 반납한다. 기본은 꺼짐
#   ⚠️ 깃발을 안 주면 지금까지와 **완전히 같게** 가짜 B 로 돈다. 팀 시험 시나리오는 그 길을 쓴다
#   ⚠️ 이 회차에서는 **표준 입력으로 치는 발화 · /screen · /btn 이 없다.** 가짜 B 가 들던 길이라서다
#   ⚠️ 대신 **화면 앱이 /ws 로 붙는다** (S15P31E111-163). /screen 으로 치던 승인·회수·세션을
#      화면 앱이 보낸다 - 가짜 B 판에는 그 자리가 없고, 이 판에만 선다
#   ⚠️ 설정 저장 · 대화 기록 내보내기 REST(/api/*, device/rest_api.py, S15P31E111-194)도 이 판에만 선다.
#      저장한 역할은 **다시 띄운 뒤부터** 적용된다. 단말 유닛 안이면 역할이 바뀐 PUT 뒤 유닛을 try-restart 한다
#      (_systemctl, S15P31E111-221). 언어는 **바로** 걸린다 (S15P31E111-203, 발언 중이면 다음 발언부터)
#   ⚠️ 받아 적는 모델(interp)이 있어야 뜬다. backend/requirements.txt 에는 없다 - 저장소의 ai/src 를
#      경로에 끼워 쓴다 (device/asr_in.py 머리). 못 들이면 **단말이 뜨기 전에** 멈춘다
#   모델 프로필은 --play 와 **같은** INTERP_PROFILE 을 본다. 깃발로 따로 가르지 않는다 -
#      가르면 받아 적기만 진짜 모델이고 번역·합성은 목인 회차가 조용히 생긴다
# --play: 받은 발화를 **소리로도** 낸다 (device_b.py 이어폰 스레드, S15P31E111-162). --mic 과 같이 준다. 기본은 꺼짐
#   ⚠️ **번역은 이 깃발과 상관없이 돈다** (S15P31E111-178). 받은 발화의 번역 자막은 화면으로 내려가고,
#      이 깃발은 그 번역을 **이어폰으로도 들려줄지**만 가른다. 그래서 번역기는 --mic 회차면 늘 올라간다
#   모델 프로필은 INTERP_PROFILE 로 고른다 (단말: pi). 없으면 ai/config/default.yaml 대로 전부 목 엔진이다
#   ⚠️ 모델 라이브러리(interp)는 단말 설치 목록(requirements.txt)에 없다. ai 의존성이 든 가상환경에서
#      띄운다. 못 들여오면 띄우는 자리에서 멈춘다 (S15P31E111-162 5절)
#   첫 소리를 언제 내기 시작하나(티켓 3-3 의 ②/③)는 device/play.py 에 있다. 여기서는 안 고른다
# --play-wav: --play 와 같이 준다. 이어폰 대신 이 WAV 파일에 쓴다 (노트북 시험용. WSL 에는 오디오 장치가 없다)
# --bundle: 화면 앱 번들 폴더. 기본은 저장소의 frontend/dist (httpd.py BUNDLE)
# --http-port: 화면 앱 서버 포트. 없으면 공통 설정 backend.port, 거기도 없으면 8000.
#   ⚠️ 노트북에서 단말 여러 개를 띄울 때는 이것을 달리 준다. 안 그러면 둘째가 8000 에서 터진다
# --session-db: 대화 기록(device/session_log.py, S15P31E111-192)을 쌓을 SQLite 파일. --mic 회차에서만 쓰인다.
#   기본은 $XDG_DATA_HOME/e111/session.db (없으면 ~/.local/share/e111/session.db). 빈 값('')이면 기록하지 않는다
#   ⚠️ 기본으로 켜 둔다. 단말 유닛(infra/systemd/e111-backend.service)이 이 인자를 안 주므로, 꺼 두면 단말이 아무것도 안 남긴다
#   ⚠️ 파일을 못 만들어도 단말은 뜬다 - 오류 한 줄을 남기고 기록 없이 돈다
#   ⚠️ 노트북에서 단말 여러 개를 --mic 로 띄울 때는 이것도 달리 준다 (--http-port 와 같다). 기본 자리가 같아서
#      두 단말이 한 파일에 쓰고, 행에 「어느 단말이 적었나」 칸이 없어 섞이면 못 가른다
# --log: 계측 로그를 표준 출력에 쓴다. A 와 B 가 같은 EventLog 하나를 쓴다 (-183). --log-text 는 원문도 남긴다 (infra/monitoring/e2e-trace.md)
# ⚠️ 핀 공장(lgpio)이 venv 에 없으면 버튼 없이 돈다 (requirements.txt gpiozero 주석). 노트북도 같다
#
# 루프는 여기가 쥔다. 서버와 node.run 이 한 루프 위에서 번갈아 돈다 (S15P31E111-158)

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

import httpd
from contract.eventlog import EventLog
from control import node
from control.device_info import APP_VERSION
from control.settings import DEFAULT_VOICE, FIELDS, read_config
from device.configured import given_args, is_configured
from device.gpio_in import GpioInput

# 백엔드 사용자 유닛 (infra/systemd/e111-backend.service).  역할이 바뀐 PUT 뒤 이것만 다시 띄운다 (S15P31E111-221) — 화면 앱은
# 그대로 두고, WebSocket 이 다시 붙으면 새 역할 화면으로 온다
BACKEND_UNIT = "e111-backend.service"
# 설정 화면 「종료」(S15P31E111-224)가 멈추는 사용자 유닛. 화면 앱을 **같이** 멈춘다 — 백엔드만 내리면 키오스크(Restart=always)가
# 「연결 중」을 영원히 보인다. 다시 켜는 길은 바탕화면 「E111 시작」 (infra/systemd/README.md)
QUIT_UNITS = ("e111-kiosk.service", BACKEND_UNIT)
from device.gpio_led import StatusLed


class FieldsFormatter(logging.Formatter):
    """interp 의 log_event 칸(record.fields)을 「키=값」으로 줄 끝에 붙인다 (S15P31E111-197).

    ⚠️ 원문 칸은 안 붙인다 - 사람이 한 말이 단말 로그에 남는다. 대신 글자 수(chars)를 붙인다.
       0 이면 빈 결과, 아니면 글자는 나왔는데 걸렀다는 뜻이다 (rejected 와 같이 본다).
    """

    HIDDEN = ("text", "raw_text")

    def format(self, record):
        line = super().format(record)
        fields = getattr(record, "fields", None) or {}
        shown = [f"{key}={value}" for key, value in fields.items() if key not in self.HIDDEN]
        if "text" in fields:
            shown.append(f"chars={len(str(fields['text']))}")
        return f"{line} {' '.join(shown)}" if shown else line


def parse_args(argv=None):
    extra = argparse.ArgumentParser(add_help=False)
    extra.add_argument("--gpio", action="store_true", help="버튼(아케이드 버튼)을 붙인다. --mic 이면 다이얼도 붙는다. 기본은 꺼짐")
    extra.add_argument(
        "--mic",
        action="store_true",
        help="진짜 단말 입출력 객체를 붙인다(발언권을 받으면 마이크를 연다). "
        "기본은 꺼짐 - 가짜 B 로 돈다",
    )
    extra.add_argument(
        "--mic-wav",
        type=Path,
        help="--mic 과 같이 준다. 장치 대신 이 WAV 파일을 마이크로 쓴다 "
        "(16kHz·모노·int16. 노트북 시험용)",
    )
    extra.add_argument(
        "--play",
        action="store_true",
        help="--mic 과 같이 준다. 받은 발화를 이어폰으로도 낸다. 기본은 꺼짐 - 번역 자막만 화면에 뜬다",
    )
    extra.add_argument(
        "--play-wav",
        type=Path,
        help="--play 와 같이 준다. 이어폰 대신 이 WAV 파일에 쓴다 (노트북 시험용)",
    )
    extra.add_argument(
        "--session-db",
        help="--mic 과 같이 쓰인다. 대화 기록을 쌓을 SQLite 파일. "
        "기본은 $XDG_DATA_HOME/e111/session.db (없으면 ~/.local/share/e111/). 빈 값이면 기록하지 않는다. "
        "노트북에서 단말 여럿을 띄울 때는 단말마다 달리 준다",
    )
    extra.add_argument("--bundle", type=Path, default=httpd.BUNDLE, help="화면 앱 번들(frontend 를 빌드한 dist) 폴더")
    # 기본값을 여기서 안 준다. 없으면 공통 설정이 채운다 (control/settings.py COMMON, --host·--port 와 같은 방식)
    extra.add_argument("--http-port", type=int, help="화면 앱 서버 포트. 기본은 공통 설정 backend.port")
    argv = sys.argv[1:] if argv is None else argv
    args = node.parse_args(argv, parents=[extra])
    # 화면에 보내는 「설정을 마쳤나」(device.info.configured, S15P31E111-190).
    # ⚠️ node.parse_args 가 이미 인자·파일·기본값을 합쳤다. 합친 args 로는 기본값으로 채운 것을 못 가르므로
    #    합치기 전 값 둘(argv · 파일)로 다시 본다. 파일은 한 번 더 읽는다 - 깨졌다는 줄은 apply_config 가 이미 냈다
    from_file, problem = read_config(args.config)
    args.configured = is_configured(argv, from_file)
    # 설정 파일이 깨졌다 - 상태 LED 가 빨강 점등으로 알린다 (S15P31E111-174, device_b.py 머리 "상태 LED").
    # A 는 깨진 파일을 알리고 기본값으로 계속 간다(control/settings.py apply_config). ⚠️ 다만 번호(device_id)도
    #    같이 버리므로 **--name 을 준 회차에서만** 백엔드가 뜬다. 단말 유닛은 --name 없이 번호를 device.json 에서
    #    읽어서, 파일이 깨지면 「단말 번호 없음」으로 끝나 LED 까지 못 온다. 번호 살리기는 이 스토리 밖이다
    # ⚠️ device.json 만 본다. 공통 설정(common.json)이 깨진 것은 칸마다 기본값으로 메워져 여기 안 걸린다
    args.config_error = problem is not None
    # 저장된 목소리 (설정 화면 → device.json voice). 없으면 기본값이다 — 빈 값으로 두면 화면에는 「여성」 이 보이는데 문장에는
    # 목소리가 안 실린다 (control/settings.py DEFAULT_VOICE, -237). 여기서 한 번 읽어 진짜 B 와 REST 에 넘긴다 (-211)
    args.voice = from_file.get("voice") or DEFAULT_VOICE
    # 명령 인자로 받은 role · lang. 설정 파일보다 앞서므로 화면에서 저장해도 적용되지 않는 칸이다 (device/rest_api.py RestApi)
    args.pinned = given_args(argv)
    for name in sorted(args.pinned):
        if from_file.get(name) not in (None, getattr(args, name)):
            # 화면에서 저장한 값이 파일에 있는데 인자가 이겼다 (-203). 다시 띄운 뒤 「화면에서 고른 언어가 풀렸다」를
            # 단말 로그에서 바로 찾게 한 줄 남긴다. 순서 자체는 그대로다 (control/settings.py apply_config)
            node.err(f"주의: 명령 인자 --{name} {getattr(args, name)} 가 설정 파일의 {name} {from_file[name]} 보다 앞선다. "
                     "화면에서 고른 값을 쓰려면 backend.env 의 E111_BACKEND_ARGS 에서 인자를 뺀다")
    return args


def _device(args, log=None):
    """--mic 이면 진짜 단말 입출력 객체를, 아니면 None 을 준다. None 이면 node.run 이 가짜 B 를 붙인다.

    ⚠️ 깃발이 서로 안 맞거나 --mic-wav 파일이 없으면 **SystemExit 으로 멈춘다.** 그래서
    _run 이 이것을 서버보다 먼저 부른다 — 서버가 뜬 뒤에 멈추면 키오스크가 대기 화면을
    지나간 뒤에 죽는다.

    import 를 여기서 한다. 깃발을 안 준 회차가 device.audio_in 을 아예 안 들이게 — 「깃발이
    없으면 지금과 같다」를 사람 눈이 아니라 import 로도 보이게 둔다.
    """
    if args.mic_wav is not None and not args.mic:
        node.err("주의: --mic-wav 는 --mic 과 같이 줘야 쓰인다. 이번 회차는 가짜 B 로 돈다")
    if args.play and not args.mic:
        node.err("주의: --play 는 --mic 과 같이 줘야 쓰인다. 이번 회차는 가짜 B 로 돈다")
    if args.session_db and not args.mic:
        node.err("주의: --session-db 는 --mic 과 같이 줘야 쓰인다. 이번 회차는 대화를 기록하지 않는다")
    if args.play_wav is not None and not args.play:
        node.err("주의: --play-wav 는 --play 와 같이 줘야 쓰인다. 이어폰 쪽은 꺼진다")
    if not args.mic:
        return None
    if args.play_wav is not None and not args.play_wav.parent.is_dir():
        # WavSink 는 이어폰 스레드가 이어폰을 열 때(모델을 올린 뒤) 파일을 연다. 그때 터지면 모델 올린
        # 수 초가 지난 뒤라 「왜 소리가 안 나나」를 모델부터 의심하게 된다. --mic-wav 와 같은 자리에서 막는다
        raise SystemExit(f"--play-wav 로 준 파일의 폴더가 없다: {args.play_wav.parent}")
    if args.mic_wav is not None and not args.mic_wav.is_file():
        # ⚠️ WavSource 는 만들 때 파일을 안 열고 start() 에서 연다. 여기서 안 보면 단말이
        #    멀쩡히 뜬 뒤 **첫 발언권 승인 때** 작업 스레드에서 예외가 발생하고, 그 회차는
        #    발언 내내 마이크가 안 열린 채 돈다 - A 는 열린 줄로 안다. 띄우는 자리에서 막는다
        raise SystemExit(f"--mic-wav 로 준 파일이 없다: {args.mic_wav}")
    if not args.play:
        # 조용히 지나가면 「왜 소리가 안 나나」를 이어폰·카드부터 의심하게 된다.
        # ⚠️ 「버린다」가 아니다 (S15P31E111-178). 번역은 그대로 돌고 자막은 화면에 뜬다
        node.err("주의: --play 가 없다. 받은 발화는 소리로 안 난다 - 번역 자막은 화면에 그대로 뜬다")

    # ⚠️ node.run 이 곧 「한 줄 = 발화 하나, / 로 시작하면 명령」을 찍는데, 그것은 가짜 B 가
    #    표준 입력을 읽을 때 이야기다. 이 회차에서는 읽는 쪽이 없어 **쳐도 아무 일이 없다.**
    #    그 줄이 control/ 에 있어 여기서 못 고치므로 앞에서 바로잡는다 (2026-11-04 돌려 보고 찾았다)
    # ⚠️ 이 줄이 node.run 보다 **먼저** 나간다 (_device 를 서버보다 앞에서 부르므로).
    #    사이에 화면 앱 줄이 끼므로 「바로 아래」라고 쓰지 않는다
    node.err("주의: --mic 회차다. 아래에 나오는 「한 줄 = 발화 하나」·「/ 로 시작하면 명령」은 "
             "여기서 안 먹는다 - 발화는 마이크로, 화면 조작은 화면 앱의 WebSocket(/ws)으로 들어온다")

    from device.asr_in import make_transcriber
    from device.audio_in import DeviceSource, WavSource
    from device.device_b import VOICE_SID, DeviceB

    # device/ 의 로그를 표준 오류로 낸다. 안 하면 info 가 안 보여서 「블록 몇 개가 왔나」를 못 본다.
    # ⚠️ root 가 아니라 device 로거에만 단다. 깃발을 안 준 회차의 출력을 건드리지 않으려고.
    # ⚠️ 이미 달려 있으면 또 달지 않는다. 두 번 달면 같은 줄이 두 번 찍혀 블록 수를 두 번 읽게 된다
    device_log = logging.getLogger("device")
    if not device_log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        device_log.addHandler(handler)
    device_log.setLevel(logging.INFO)
    # 받아 적는 쪽의 구간 기록도 낸다 (S15P31E111-197). asr_segment 한 줄 = VAD 구간 하나:
    # 구간 길이(speech_s) · 확정 시간(decode_s) · 거른 사유(rejected). 이것이 없어서 11/09 발언 16 에서
    # 「VAD 가 말로 안 봤나, 구간이 나왔는데 걸렀나」를 못 갈랐다.
    # ⚠️ 원문 칸(text · raw_text)은 빼고 글자 수만 남긴다 (FieldsFormatter).
    # ⚠️ interp.asr 만 단다. 번역·합성(interp.mt · interp.tts)은 문장·구마다 줄이 나서 이 스토리 밖이다
    asr_log = logging.getLogger("interp.asr")
    if not asr_log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(FieldsFormatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        asr_log.addHandler(handler)
    asr_log.setLevel(logging.INFO)

    # ⚠️ 받아 적는 쪽을 **여기서** 만든다. 모델을 올리는 것은 아니고(그건 DeviceB 의 작업
    #    스레드가 한다) import 와 설정 읽기까지다. 여기서 안 잡으면 단말이 멀쩡히 뜬 뒤
    #    작업 스레드에서 터지고, 그 회차는 발언 내내 글이 한 줄도 안 올라간다
    try:
        transcriber = make_transcriber()
    except Exception as exc:
        raise SystemExit(
            f"받아 적는 쪽을 못 만들었다: {exc!r}\n"
            "  모델 래퍼(interp)를 못 들여왔다. ai 의존성이 든 가상환경에서 띄운다 (ai/requirements/pi.txt).\n"
            "  저장소의 ai/src 가 다른 자리에 있으면 환경변수 E2E_AI_SRC 로 알려 준다 (device/asr_in.py 머리)"
        ) from exc

    source = WavSource(args.mic_wav, realtime=True) if args.mic_wav is not None else DeviceSource()
    # ⚠️ 번역기는 **늘** 만든다. --play 는 이어폰만 가른다 (머리 --play). 합성기는 그때만 만든다
    # 밑줄 찾는 것은 받을 수 있는 언어마다 만든다 - 화면에서 언어를 바꾸면 그 언어 것을 쓴다 (-203)
    # 지난번에 고른 밑줄 후보 (대화 기록의 picked 행). 그 말의 후보에서 고른 용어를 앞에 보인다 (-239)
    mt, tts, glossary, suggesters, split = _models(play=args.play, langs=FIELDS["lang"][1], picks=_picks(args.session_db))
    # 목소리 (설정 화면 → device.json voice). 내가 보내는 문장에 실려 **듣는 단말**이 이 목소리로 낸다 (device_b.py VOICE_SID).
    # 파일에 없으면 기본값(DEFAULT_VOICE)이라 늘 실린다. 켠 뒤에도 /api/config 로 바뀐다 (_routes)
    voice = args.voice
    node.err(f"내 목소리: {voice} (듣는 단말에서 번호 {VOICE_SID[voice]})")
    # 표본율은 합성 모델을 올린 뒤에야 알아서, 이어폰은 만드는 함수로 넘긴다 (device_b.py)
    sink = None
    if args.play_wav is not None:
        from device.audio_out import WavSink

        def sink(samplerate):
            return WavSink(args.play_wav, samplerate)  # realtime 기본값 - 틈을 재려면 실시간이어야 한다
    session_log = _session_log(args.session_db)
    # 카드 감시 (S15P31E111-218, device_b.py 머리 "-218"). 진짜 마이크나 진짜 이어폰을 쓰는 회차에만 건다 -
    # WAV 로만 도는 회차(노트북)에는 볼 카드가 없다. /proc/asound 가 없는 기계(WSL)에서는 감시가 한 줄 적고 그친다
    cards = None
    if args.mic_wav is None or (args.play and args.play_wav is None):
        from device.alsa_card import ProcCards

        cards = ProcCards()
    # /api/log 가 읽는 자리 (device/rest_api.py). 기록을 끈 회차면 None 이다
    args.session_log_path = session_log.path if session_log is not None else None
    # device_no · role · configured 는 **화면에 내리는 값**이다 (계약 §5-1 device.info). A 는 제 것을 따로 안다
    return DeviceB(source, transcriber=transcriber, lang=args.lang,
                   mt=mt, tts=tts, glossary=glossary, suggesters=suggesters, split=split, sink=sink,
                   device_no=args.name, role=args.role, configured=args.configured, session_log=session_log,
                   buttons=GpioInput if args.gpio else None,  # 버튼 · 다이얼 핀은 진짜 B 가 start() 에서 연다 (-205 · -206)
                   led=StatusLed if args.gpio else None, config_error=args.config_error,  # LED 핀도 같다 (-174)
                   voice=voice, log=log, cards=cards, picked=_remember_pick(suggesters))


def _session_db(path):
    """대화 기록 파일의 자리. path 가 None 이면 기본 자리, 빈 값이면 None(기록 안 함)."""
    from device.session_log import default_path

    if path == "":
        return None
    # ⚠️ expanduser - backend.env · 설정 파일에서 온 '~/…' 는 셸이 안 풀어 준다. 안 풀면 작업 폴더에 「~」 폴더가 생긴다
    return Path(path).expanduser() if path is not None else default_path()


def _picks(path):
    """지난 회차까지 고른 밑줄 후보 [(언어, 들은 말, 고른 용어, 횟수)] (S15P31E111-239). 기록을 끈 회차면 빈 목록 -
    그때는 켜 둔 동안만 기억한다 (_remember_pick)."""
    from device.session_log import read_picks

    path = _session_db(path)
    return read_picks(path) if path is not None else []


def _remember_pick(suggesters):
    """후보를 골랐을 때 부를 함수 (DeviceB picked). 그 언어의 밑줄 찾기에 알려, 다음에 같은 말이 밑줄로 나오면 고른 용어가
    앞에 뜨게 한다 (interp.asr.suggest add_pick). 파일에 남기는 일은 DeviceB 가 이미 한다 (대화 기록의 picked 행) -
    다시 켜면 _picks 가 그 행을 읽는다. **루프 스레드**에서 불린다."""
    from device.device_b import _log_pick

    def picked(heard, term, lang):
        _log_pick(heard, term, lang)
        suggester = suggesters.get(lang)
        if suggester is not None:
            suggester.add_pick(heard, term)

    return picked


def _session_log(path):
    """대화 기록(S15P31E111-192). path 가 None 이면 기본 자리, 빈 값이면 None(기록 안 함).

    ⚠️ 못 만들어도 멈추지 않는다. 기록이 없는 것과 단말이 안 뜨는 것은 다르다 - 오류 한 줄을 남기고 간다.
    """
    from device.session_log import SessionLog

    path = _session_db(path)
    if path is None:
        return None
    try:
        log = SessionLog(path)
    except OSError as exc:
        node.err(f"주의: 대화 기록 파일을 못 만들었다 ({path}: {exc}). 이번 회차는 대화를 기록하지 않는다")
        return None
    node.err(f"대화 기록: {path}")
    return log


def _models(*, play, langs, picks=()):
    """번역기·합성기·용어집·의심 단어 찾기·구 나누기를 만든다. 아직 load() 전이다 - 올리는 것은 DeviceB 의 스레드들이다.

    의심 단어 찾기(S15P31E111-191)는 번역기와 **같은 용어집 파일**(mt.glossary)로 받을 수 있는 언어(langs)마다
    만든다 - {언어: 찾는 것}. 화면에서 언어를 바꾸면 다시 띄우지 않고 그 언어 것을 쓴다 (S15P31E111-203).
    한 언어 것을 못 만들면 그 언어 문장만 밑줄과 보류 없이 간다 (device_b.py _suspects).

    ⚠️ **번역기는 늘 만들고 합성기는 play 일 때만 만든다** (S15P31E111-178). 받은 발화의 번역 자막은
       이어폰이 없어도 화면에 떠야 한다. 번역기를 여기서 안 만들면 DeviceB 의 재생 스레드가 아예 안 서서,
       --play 를 안 준 단말에서 번역이 **하나도** 안 만들어진다 (티켓 2-1 실측: 재생 없음 0건 ↔ 있음 14건).
    ⚠️ 그래서 이 함수가 **--mic 회차마다** 불린다. 번역 모델을 안 올리던 단말도 이제 올린다 - 그 값은
       티켓 4-3 에서 쟀다. interp 자체는 전부터 늘 들여왔다 (바로 위 make_transcriber).

    ⚠️ interp(ai/src)는 단말 설치 목록에 없다 (S15P31E111-162 5절). 경로를 넣는 일은 받아 적는 쪽과
       **같은 함수**로 한다 (device/asr_in.py use_interp, 환경변수 E2E_AI_SRC). 합치기 전에는 두 자리가
       각자 넣었는데, 환경변수 이름이 서로 달라 하나만 설정하면 다른 쪽이 조용히 저장소 기본값을 썼다.
       못 들여오면 **여기서 멈춘다.** 서버가 뜬 뒤 그 스레드에서 죽으면 「왜 소리가 안 나나」를
       이어폰부터 의심하게 된다. _device 가 서버보다 먼저 불리므로 --mic-wav 와 같은 자리에서 걸린다
    """
    from device.asr_in import use_interp

    use_interp()
    try:
        from interp import Glossary, create_synthesizer, create_translator, load_config
        from interp.asr.suggest import load_suggester
        from interp.tts import split_clauses
    except ImportError as e:
        raise SystemExit(f"--mic: 번역·합성 모델(interp)을 못 들여왔다 ({e}). "
                         "ai 의존성이 든 가상환경에서 띄운다 (ai/requirements/pi.txt)") from e
    config = load_config()  # 프로필은 INTERP_PROFILE 로 온다. 없으면 전부 목 엔진 - 소리가 나도 모델이 낸 것이 아니다
    mt = create_translator(config)
    tts = create_synthesizer(config) if play else None
    node.err(f"모델: 번역 {mt.name} · 합성 {tts.name if tts is not None else '없음(--play 가 없다)'} "
             f"(INTERP_PROFILE={os.environ.get('INTERP_PROFILE') or '없음, 전부 목'})")
    glossary_path = config.path("mt.glossary")
    suggesters = {}
    for lang in langs:
        try:
            mine = [(heard, term, count) for at, heard, term, count in picks if at == lang]
            suggesters[lang] = load_suggester(lang, [glossary_path], picks=mine)
        except Exception as exc:
            # ⚠️ 밑줄 때문에 단말이 못 뜨면 안 된다. 못 만들면 밑줄 없이 바로 보낸다 (device_b.py _suspects).
            #    용어집 항목 모양이 틀리면 load_suggester 는 예외를 내는데 번역기 쪽 Glossary.load 는 지나갈 수 있다
            node.err(f"의심 단어 찾기를 못 만들었다 ({lang}: {exc!r}). 그 언어 문장은 밑줄 없이 간다")
    return mt, tts, Glossary.load(glossary_path), suggesters, split_clauses


def _in_user_unit():
    """systemd 유닛 안에서 돌고 있나.  systemd 가 서비스마다 INVOCATION_ID 를 준다 (systemd.exec(5)).  유닛 밖(노트북 python -m main)
    에서는 끌 유닛이 없으니 /api/quit 을 안 단다 (_routes)."""
    return bool(os.environ.get("INVOCATION_ID"))


def _systemctl(verb, *units):
    """자기 유닛에 systemd 작업을 걸어 두고 바로 돌아온다.  rest_api.py 가 200 을 답한 뒤 루프 스레드에서 부른다.

    stop        설정 화면 「종료」 — 화면 앱과 백엔드 유닛을 함께 멈춘다 (S15P31E111-224, QUIT_UNITS)
    try-restart 설정 저장으로 역할이 바뀌었다 — 백엔드 유닛을 다시 띄운다 (S15P31E111-221, BACKEND_UNIT).
                infra/scripts/e111 role 이 백엔드를 다시 띄울 때와 같은 명령이다.  ⚠️ e111 role 은 mosquitto 도 켜고 끄지만
                (sudo) 여기서는 안 한다 — 진행자 단말의 브로커 · 핫스팟은 이 함수 밖이다
                systemd 의 stop 작업이라 SIGTERM → node.run 의 정상 끝내기(offline · 브로커 끊기)를 타고, 안 끝나면
                TimeoutStopSec(5초) 뒤 SIGKILL 이 받친다.  RestartSec 을 안 기다리고 바로 다시 띄운다 — RestartSec=6 은
                죽어서 offline 을 못 보냈을 때를 위한 값이다 (infra/systemd/README.md)
    ⚠️ 자기 자신(e111-backend)을 멈추는 명령이라 **새 세션으로 떼어 놓고** 돌린다.  --no-block 으로 작업을 systemd 에
       걸어 두기만 하고 바로 돌아온다 — 유닛이 KillMode=mixed 라 TimeoutStopSec(5초) 뒤에는 이 자식까지 죽는데, 걸어 둔 작업은
       systemd 가 끝까지 한다.  sudo 없음 (사용자 유닛).  결과는 안 기다린다 — 기다릴 프로세스가 곧 없어진다.
       그래서 systemctl 이 작업을 못 걸어도 여기서는 모른다.  Popen 자체가 예외를 내면 부른 쪽(rest_api.py)이 바로 받고,
       조용히 실패하면 rest_api.py 가 RESTART_GIVE_UP_S 뒤에도 이 프로세스가 살아 있는 것을 보고 되돌린다
    """
    import subprocess

    subprocess.Popen(["systemctl", "--user", "--no-block", verb, *units], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _routes(args, device):
    """화면 앱 서버에 더 다는 라우트: /ws(화면 WS) 와 /api/*(설정 저장 · 대화 기록, S15P31E111-194).

    둘 다 진짜 B 회차에만 선다. 화면 앱은 /ws 가 없으면 못 쓰고, 저장 뒤 device.info 를 다시 보낼 곳도
    device.screen 이라서다.
    ⚠️ 저장한 role 은 **다시 띄운 뒤부터** 적용된다. lang 은 device.set_lang 으로 **바로** 건다 (device/rest_api.py 머리,
       S15P31E111-203). A 에는 B 가 LangChanged 로 알린다
    ⚠️ 종료(quit) · 역할 바뀐 뒤 다시 띄우기(on_role)는 **유닛 안에서만** 넘긴다 — 유닛 밖(노트북)에는 멈추거나 다시 띄울 유닛이 없다
    """
    from device.rest_api import RestApi

    in_unit = _in_user_unit()
    # 받을 값은 설정 파일을 읽을 때 쓰는 허용값 그대로다 (control/settings.py FIELDS). 쓴 값을 읽기가 거부하면 안 된다
    api = RestApi(config_path=args.config, read_config=read_config, device_no=args.name,
                  role=args.role, lang=args.lang, roles=FIELDS["role"][1], langs=FIELDS["lang"][1],
                  app_version=APP_VERSION, screen=device.screen, log_path=args.session_log_path,
                  pinned=args.pinned, voices=FIELDS["voice"][1], voice=args.voice,
                  apply_voice=device.set_voice, on_lang=device.set_lang,
                  quit=(lambda: _systemctl("stop", *QUIT_UNITS)) if in_unit else None,
                  on_role=(lambda: _systemctl("try-restart", BACKEND_UNIT)) if in_unit else None)

    def attach(app):
        device.screen.attach(app)
        api.attach(app)

    return attach


async def _run(args):
    # ⚠️ 단말 입출력 객체를 **서버보다 먼저** 만든다. 깃발·파일이 틀렸으면 아무것도 열기
    #    전에 걸리게 — 서버가 뜬 뒤에 걸리면 키오스크가 대기 화면을 지나간 뒤에 죽는다
    log = EventLog(args.name, sys.stdout if args.log else None, keep_text=args.log_text)
    device = _device(args, log)
    # 서버를 node.run 보다 먼저 띄운다. 브로커에 못 붙어도 /healthz 는 답한다
    # ⚠️ 단, 브로커 주소가 SYN 을 떨구면 node.run 안의 client.connect 가 같은 루프를 막는다
    #    (paho 기본 연결 제한 5초). 그동안은 /healthz 도 안 답한다 — 노트북 실측 5.14초,
    #    대조군(붙는 주소) 0.13초. 키오스크는 1초마다 20초를 다시 보므로 결국 넘어온다.
    #    푸는 자리는 control/node.py 의 client.connect 다
    # 화면 앱이 붙는 /ws 와 /api/* 를 **같은 포트에** 더 단다 (S15P31E111-163 · -194, 위 _routes).
    # 진짜 B 가 그 서버를 들고 있다 - 가짜 B 회차에는 둘 다 없고, 그때 화면 조작은 지금까지처럼
    # 표준 입력의 /screen 으로 들어온다
    server = await httpd.start(args.bundle, args.http_port, args.healthz, device_id=args.name,
                               ws=_routes(args, device) if device is not None else None)
    try:
        # 진짜 B 회차면 버튼은 DeviceB 가 쥔다 (_device). node.run 의 buttons 는 가짜 B 가 받으므로 그 회차에만 넘긴다
        await node.run(args, device=device, buttons=GpioInput if args.gpio and device is None else None, log=log)
    finally:
        await server.cleanup()  # node 가 끝난 뒤에 닫는다


def main():
    args = parse_args()
    try:
        asyncio.run(_run(args))
    except KeyboardInterrupt:
        pass  # 신호 처리기를 달기 전(시작 직후)의 Ctrl+C. control/node.py main() 과 같다
    node.err("끝")


if __name__ == "__main__":
    main()
