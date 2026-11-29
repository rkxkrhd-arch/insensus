# asr_in.py: 마이크 블록을 받아 적는 쪽(ASR)에 먹이고, 문장이 확정되면 알린다 (S15P31E111-161)
#
# 받아 적는 쪽은 모델 래퍼(저장소의 ai/src/interp)다. 부르는 모양이 넷뿐이다 (계약 v2 2절).
#
#   load()                     모델을 올린다. 오래 걸린다. ⚠️ **한 숫자로 못 적는다** -
#                              2026-11-04 교육장 파이(ssafy-03, sensevoice)에서 같은 날 셋이 나왔다.
#                                8.91초  ~/ai_dev/.venv · 오전 (그날 처음 올림)
#                                5.25초  ~/ai_dev/.venv · 오후 (같은 환경, 같은 기기)
#                                3.58~3.74초  ~/ljb-venv (kiwipiepy 없음)
#                              kiwipiepy(한국어 띄어쓰기)가 1.5초쯤이고, 오전·오후 차이는
#                              **짐작으로 파일 캐시**다 - 안 재 봤다.
#                              → **어느 환경에서 언제 잰 값인지 같이 적는다.** 켜는 데 드는
#                                시간을 약속할 때는 제일 큰 값(8.9초)으로 잡는다
#                              ℹ️ 같은 프로세스에서 두 번째 load() 는 0.00초다 (래퍼가 이미 올라가 있다)
#   start(lang, on_utterance)  발언권을 받으면
#   feed(pcm)                  20ms 블록마다. 기다리지 않고 바로 돌아온다
#   stop()                     발언이 끝나면. 남은 구간을 확정해 on_utterance 를
#                              **한 번 더 부를 수 있다** (D-32). 끝나면 돌아온다
#
# on_utterance(u) 가 주는 것은 u.text · u.lang 둘뿐이다. ⚠️ **부분 결과가 없다** - 글자가
# 한 자씩 흐르지 않고 문장이 확정될 때마다 통째로 온다. 2026-11-04 실측으로는 말을 쉬고
# 0.3~0.5초 뒤다.
#
# ---- feed 는 소리 콜백 안에서 그대로 한다 ----
#
# 2026-11-04 실측: 노트북 중앙값 0.04 ms(최대 0.1 ms) · 파이 중앙값 0.01 ms. 20 ms 넘은
# 블록은 노트북 0/434개 · 파이 0/269개다. 블록 예산 20 ms 의 0.2% 라 따로 큐를 두지 않는다.
#
# ---- 빈 결과와 헛소리는 여기서 안 거른다 ----
#
# 받아 적는 쪽이 이미 거른다 (계약 v2 2절, ai/src/interp/asr/filters.py). 두 번 거르면
# 어느 쪽이 버렸는지 로그로 못 가른다.
#
# ---- ⚠️ 모델 라이브러리가 단말 설치 목록에 없다 ----
#
# backend/requirements.txt 에는 paho-mqtt · sounddevice · gpiozero · aiohttp 넷뿐이고
# interp 는 거기 없다. 지금은 저장소의 ai/src 를 import 경로에 끼워 쓴다 - **노트북과,
# 모델이 깔린 가상환경을 빌려 쓰는 단말에서 도는 데까지다.** 단말에 무엇을 어떻게 깔지는
# 다른 스토리다.
#
# 그래서 interp 를 모듈 맨 위가 아니라 make_transcriber() 안에서 import 한다. 마이크
# 깃발을 안 준 회차와 device/ 시험이 numpy 를 들이지 않게 - 시험용 가상환경에는 numpy 가
# 없다(backend/requirements-dev.txt). 시험은 네 메서드를 가진 mock 을 넣는다.

import logging
import os
import sys
import threading
import time
from pathlib import Path

_log = logging.getLogger(__name__)

# 모델 래퍼(interp)가 있는 폴더. 없으면 저장소의 ai/src 를 쓴다.
# ⚠️ 이름을 저장소에 **이미 있던 것**으로 맞춘다 (tools/e2e_demo/common.py use_interp).
#    한때 받아 적는 쪽과 재생 쪽이 서로 다른 이름을 봐서, 하나만 설정하면 다른 쪽이 조용히
#    저장소 기본값을 썼다. 들여오는 자리는 use_interp() 하나다 - main.py 의 _models 도 이것을 부른다.
#    T11(단말에 모델 깔기)이 서면 이 변수도 같이 없어진다.
AI_SRC_ENV = "E2E_AI_SRC"


def make_transcriber():
    """저장소의 모델 래퍼로 받아 적는 쪽 하나를 만든다. **모델은 아직 안 올린다** (load 가 올린다).

    프로필(pi · mock …)은 환경변수 INTERP_PROFILE 로 온다. ⚠️ **깃발로 따로 받지 않는다** -
    번역·합성(main.py 의 _models)도 같은 환경변수를 보므로, 여기만 따로 가르면 받아 적기는
    진짜 모델이고 번역·합성은 목인 회차가 조용히 생긴다.
    ⚠️ interp 를 못 들이면 여기서 예외가 발생한다. 부르는 쪽(main.py)이 단말을 띄우기 전에
       잡아서 멈춘다 - 띄운 뒤에 첫 발언권에서 터지면 그 회차는 발언 내내 조용하다.
    """
    use_interp()
    from interp import create_transcriber, load_config

    return create_transcriber(load_config())


def use_interp():
    """interp(저장소 ai/src)를 import 경로에 넣는다. 이미 들어 있으면 아무 일도 없다.

    받아 적는 쪽과 재생 쪽(main.py _models)이 **같이 쓴다.** 두 자리가 따로 넣으면 안 된다.
    """
    src = os.environ.get(AI_SRC_ENV) or str(Path(__file__).resolve().parents[2] / "ai" / "src")
    if src not in sys.path:
        sys.path.insert(0, src)


class AsrInput:
    """받아 적는 쪽을 감싼다. 블록을 먹이고 문장이 확정되면 on_text(text, lang) 를 부른다.

    스레드
      load · start · feed · stop 중 load · start · stop 은 **한 스레드**에서 부른다
      (device_b.py 에서는 작업 스레드다). feed 만 블록을 주는 소스 스레드에서 온다.
      on_text 는 **받아 적는 쪽의 작업 스레드**에서 불린다 - 받는 쪽이 루프로 넘겨야 한다.

    ⚠️ feed 는 시작 전·멈춘 뒤에 온 블록을 조용히 버린다. 마이크를 닫는 것과 받아 적는
       쪽을 멈추는 것 사이에 소스 스레드가 블록 하나를 더 들고 올 수 있는데, 거기서
       래퍼에 먹이면 "stop() 뒤에 feed()" 가 되어 래퍼가 예외를 일으킨다.

    ⚠️ 그 가름이 깃발 하나로는 모자란다. 소스 스레드가 깃발을 보고 지나간 **뒤에** 작업
       스레드가 stop() 을 끝내면, 그 블록이 멈춘 래퍼로 들어간다. 그래서 feed 한 번을
       락으로 덮고, stop 은 **락을 잡았다 놓아** 들어가 있던 feed 하나가 끝나기를 기다린다.
       ⚠️ **래퍼의 stop() 은 락 밖에서 부른다** - 남은 구간을 확정하느라 2.5초까지 막히는데
          그걸 들고 있으면 그동안 오는 블록이 20ms 예산 안에 못 들어간다.
    """

    def __init__(self, transcriber):
        self._asr = transcriber
        self._on_text = None
        self._running = False
        self._feeding = threading.Lock()  # feed 한 번만 덮는다 (0.04 ms). 오래 잡지 않는다
        # 지금 오는 문장의 말소리 구간이 끝난 자리(초). on_text 안에서 읽는다 (같은 스레드). 모르면 None (-183)
        self.speech_end_s = None

    @property
    def name(self):
        """받아 적는 쪽 엔진 이름. 로그에만 쓴다 (asr_twopass · sensevoice · mock …)."""
        return getattr(self._asr, "name", "?")

    @property
    def is_running(self):
        return self._running

    @property
    def voice_at(self):
        """받아 적는 쪽 VAD 가 마지막으로 말소리를 본 시각 (time.monotonic). 모르면 None (S15P31E111-197).

        계약 v2 의 네 메서드 밖에 있는 **선택 칸**이다 (ai/src/interp/asr/base.py Transcriber.voice_at).
        VAD 를 안 돌리는 엔진(mock)과 이 칸이 없는 옛 래퍼는 None 이다 - 그때 무음 시계는 문장만 본다.
        ⚠️ 시각은 받아 적는 쪽 작업 스레드가 그 블록을 **처리한** 때다. 긴 구간을 확정하는 동안(노트북 2초)
           밀렸다가 한꺼번에 따라잡는다 - 늦게 적히는 쪽이라 반납을 그만큼 늦출 뿐 앞당기지 않는다.
        """
        value = getattr(self._asr, "voice_at", None)
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None

    def load(self):
        """모델을 올린다. **오래 걸린다** - 파이 3.6~8.9초(머리의 ⚠️ 참고). 걸린 시간(초)을 돌려주고 로그에 적는다."""
        started = time.monotonic()
        self._asr.load()
        took = time.monotonic() - started
        _log.info("받아 적는 쪽을 올렸다 (%s, %.2f초)", self.name, took)
        return took

    def start(self, lang, on_text):
        """발언권을 받았다. on_text(text, lang) 는 받아 적는 쪽의 작업 스레드에서 불린다."""
        if self._running:
            # 멈추지 않고 또 시작하면 래퍼가 예외를 일으킨다. 앞의 것을 닫고 연다
            self.stop()
        self._on_text = on_text
        self._asr.start(lang, self._deliver)
        self._running = True

    def feed(self, pcm):
        """블록 하나. **소스 스레드**에서 불린다. 시작 전·멈춘 뒤면 버린다."""
        with self._feeding:
            if not self._running:
                return
            self._asr.feed(pcm)

    def stop(self):
        """발언이 끝났다. **남은 문장 하나가 이 안에서 on_text 로 온다** (D-32). 끝나면 돌아온다."""
        if not self._running:
            return
        # ⚠️ 먼저 내린다. 그래야 늦게 온 블록이 stop() 이 도는 중에 feed 로 들어가지 않는다.
        #    on_text 는 아직 살려 둔다 - 남은 문장이 이 아래에서 오기 때문이다
        self._running = False
        # 깃발을 보고 이미 들어간 feed 가 있으면 그것 하나가 끝나기를 기다린다.
        # 잡았다 바로 놓는다 - 아래 래퍼 stop() 은 **락 밖에서** 돌아야 한다
        with self._feeding:
            pass
        try:
            self._asr.stop()
        finally:
            self._on_text = None

    def _deliver(self, utterance):
        """문장 하나가 확정됐다. 받아 적는 쪽의 작업 스레드에서 불린다."""
        on_text = self._on_text
        if on_text is None:
            # stop() 이 돌아온 뒤에 또 불렀다. 계약에 없는 일이라 적어 두고 버린다
            _log.warning("멈춘 뒤에 문장이 왔다. 버린다: %d자", len(utterance.text))  # 원문은 안 쓴다 (-183)
            return
        self.speech_end_s = getattr(utterance, "speech_end_s", None)  # 계약 v2 의 래퍼에는 없을 수 있다
        on_text(utterance.text, utterance.lang)
