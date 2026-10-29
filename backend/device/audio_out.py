# audio_out.py: 받은 PCM 조각을 이어폰으로 내보내고, 중단 지시에 즉시 조용해진다 (S15P31E111-54)
#
# 돌려 보기 (실제 이어폰. 440Hz 1초를 낸다)
#   .venv\Scripts\python backend\device\audio_out.py
#   .venv\Scripts\python backend\device\audio_out.py --wav out.wav   # 장치 대신 파일로
#   .venv\Scripts\python backend\device\audio_out.py --stop-after 0.3  # 중단을 눈으로
#
# 두 가지만 한다. audio_in.py 와 같은 가름이다.
#   AudioSink   소리가 어디로 나가는가.  장치(DeviceSink) 와 파일(WavSink) 을 바꿔 끼운다
#   EarOutput   무엇을 언제 내보내는가.  조각을 쌓아 두고, 중단 지시가 오면 즉시 버린다
#
# ⚠️ 마이크와 방향만 반대인 것이 아니다 — **미는 쪽이 바뀐다.**
#   마이크   장치가 밀어 넣는다.  우리는 받기만 하면 된다
#   이어폰   장치가 꺼내 간다.    우리는 달라고 할 때 늘 줄 것이 있어야 한다
#   못 주면 소리가 끊긴다.  그래서 여기에는 마이크 쪽에 없던 **쌓아 두는 통**이 있다.
#
# 여기서 안 하는 것
#   어느 발화를 다음에 트나   B-6 재생 큐 몫이다 (backend-split.md §4).  순서·적체 폐기·
#                        중단 때 대기 발화 버리기는 그쪽이다.  여기는 「지금 이것을 낸다」까지다
#   합성                  TTS 래퍼 몫이다.  멈추라는 말도 래퍼에 따로 해야 한다 —
#                        안 가져간다고 멈추지 않는다 (2026-10-25 실측, 모델 래퍼 계약 2판)
#   음량                  F-03-R8 이 설정값으로 맞추라고 하는데 조절 방법이 D-46 으로 열려 있다
#
# 조각을 넣을 때 발화 번호를 같이 준다 (2026-10-27, 상해님 리뷰)
#   begin() 이 발화 번호를 돌려준다.  write(조각, 그 번호) 로 넣는다.
#   **중단된 발화의 늦은 조각이 그 번호로 걸러진다** — TTS 는 멈추라는 말을 듣고도
#   한동안 더 만든다(2026-10-25 실측).  그 조각이 들어오면 끊긴 사람의 소리가 다시 난다.
#   ⚠️ 번호는 **발화를 시작할 때 받아서 쥐고 있어야** 뜻이 있다.
#      write 를 부를 때마다 새로 읽어 오면 늘 맞아떨어져서 아무것도 안 막는다.
#
# 샘플레이트를 왜 고정하지 않는가
#   입력은 16kHz 로 고정할 수 있었다(ASR 이 그것만 받는다).  출력은 **엔진이 정한다** —
#   Piper 는 22.05kHz, Kokoro 는 24kHz 다(SRS F-03 구현 참고).  모델 래퍼 계약도
#   `Synthesizer.samplerate` 로 알려 주게 되어 있다.  그래서 여는 쪽이 받아서 쓴다.
#   장치가 그 값을 못 열면 PipeWire/ALSA 가 변환한다(SRS F-03 예외 표).
#
# 왜 락이 있는가 — audio_in.py 에는 없는데
#   audio_in.py 는 여닫기를 한 스레드에서만 하기로 하고 락을 없앴다(python-backend.md 3절).
#   여기는 그것으로 안 된다.  **write() 는 이벤트 루프가 부르고 _pull() 은 장치 스레드가
#   부른다** — 같은 통을 양쪽이 동시에 건드린다.  그래서 통에만 락을 건다.
#   락 안에서는 통을 자르기만 한다.  로그도 I/O 도 하지 않는다 — 장치 콜백이 늦으면 소리가 끊긴다.

from __future__ import annotations

import logging
import threading
import time
import wave
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

_log = logging.getLogger(__name__)

CHANNELS = 1  # F-03-R6: mono. 한쪽 귀 이어폰이고 양쪽 귀 차폐는 안전상 금지다
SAMPLE_WIDTH = 2  # int16 리틀엔디언
SILENCE = b"\x00"

# 장치에 한 번에 넘기는 길이. audio_in.py 의 20ms 와 같은 크기로 맞춘다 —
# 중단 지시가 와도 이미 장치 손에 넘어간 이만큼은 더 나간다. 작을수록 빨리 조용해진다.
BLOCK_MS = 20

# WavSink 를 닫을 때 쓰기 스레드를 기다리는 시간. 넘기면 파일이 미완성일 수 있다고 알린다.
JOIN_TIMEOUT_S = 2.0

# n바이트를 달라는 요청. 장치 스레드에서 불린다.
Pull = Callable[[int], bytes]


class AudioFormatError(ValueError):
    """mono·int16 이 아닌 소리."""


class AudioSink(Protocol):
    """소리가 나가는 곳. open 하면 달라고 하기 시작하고 close 하면 멎는다."""

    samplerate: int

    def open(self, pull: Pull) -> None: ...

    def close(self) -> None: ...


def block_bytes(samplerate: int) -> int:
    return int(samplerate * BLOCK_MS / 1000) * CHANNELS * SAMPLE_WIDTH


class _Writing:
    """한 번의 내보내기. 스레드·신호를 이 실행만 들고 있다.

    ⚠️ 이것을 인스턴스가 하나씩 들고 있으면 안 된다. `close()` 의 join 은 시간이 차면
    끊기므로 **옛 스레드가 살아 있는 채로** close 가 끝난다. 신호를 공유하면 바로 이어진
    `open()` 이 그 신호를 끄면서 **옛 스레드를 되살린다.**
    audio_in.WavSource 가 `_Playback` 으로 고친 것과 같은 자리다(MR !21).

    **여기까지만 막는다.** join 이 시간 초과한 뒤 다시 열면 옛 스레드가 나가면서 제 파일
    핸들로 머리글을 한 번 더 쓰므로, 그때는 파일이 섞인다. 그걸 막는 장치는 안 넣었다 —
    `pull` 은 통만 자르고 돌아오므로 2초를 막을 수가 없고, 이 클래스는 시험용이라 단말에
    안 올라간다. 없는 상황에 장치를 미리 넣었다가 리뷰 네 번을 보낸 적이 있다(2026-10-21).
    """

    __slots__ = ("thread", "stop", "done")

    def __init__(self) -> None:
        self.thread: threading.Thread | None = None
        self.stop = threading.Event()
        self.done = threading.Event()


class WavSink:
    """WAV 파일로 내보낸다. 이어폰 없이 회귀 테스트를 돌리기 위한 출력.

    장치 쪽과 똑같이 **제 스레드에서 꺼내 간다.** 그래야 내보내는 코드가 둘을 구분하지
    않는다. 무음까지 그대로 적는다 — 장치가 꺼내 간 것을 그대로 적는 것이 이 일이다.

    ⚠️ **realtime=False 로 돌린 파일에서는 시간을 재지 마라.** 그 모드는 디스크가
    주는 만큼 빨리 꺼내 가므로 파일의 시간축이 실제 시간과 아무 관계가 없다 —
    0.05초 동안 1.6시간어치가 적힌 적이 있다(2026-10-26). 「조각 사이에 무음이 얼마나
    들어갔나」(F-03-R4)를 재려면 기본값 그대로(realtime=True) 쓴다. 빨리 돌리는 모드는
    **내용만** 볼 때, 예를 들어 「넣은 것이 순서대로 나왔나」를 볼 때만 쓴다.
    """

    def __init__(
        self, path: str | Path, samplerate: int, *, realtime: bool = True
    ) -> None:
        self.samplerate = samplerate
        self._path = Path(path)
        self._realtime = realtime
        self._writing: _Writing | None = None

    def open(self, pull: Pull) -> None:
        writing = self._writing
        # "돌고 있다" 는 멈추라고 한 적이 없고 아직 살아 있을 때다. 멈추라고 한 실행은
        # 아직 안 죽었어도 끝난 것으로 본다 — 자기 신호를 보고 곧 나간다.
        if (
            writing is not None
            and not writing.stop.is_set()
            and writing.thread is not None
            and writing.thread.is_alive()
        ):
            return
        writing = _Writing()
        writing.thread = threading.Thread(
            target=self._run, args=(writing, pull), name="wav-sink", daemon=True
        )
        self._writing = writing
        writing.thread.start()

    def close(self) -> None:
        writing = self._writing
        if writing is None:
            return
        writing.stop.set()
        if writing.thread is not None and writing.thread is not threading.current_thread():
            writing.thread.join(timeout=JOIN_TIMEOUT_S)
            if not writing.done.is_set():
                # 파일이 아직 안 닫혔다. 지금 읽으면 머리글이 미완성이다.
                # 조용히 넘어가면 "닫았는데 파일이 깨졌다"로만 보인다.
                _log.warning("WAV 쓰기 스레드가 제때 안 끝났다. 파일이 미완성일 수 있다")

    def wait(self, timeout: float | None = None) -> bool:
        """쓰기 스레드가 끝날 때까지 기다린다. 파일이 닫혔다는 뜻이다."""
        writing = self._writing
        if writing is None:
            return True
        return writing.done.wait(timeout)

    def _run(self, writing: _Writing, pull: Pull) -> None:
        n = block_bytes(self.samplerate)
        started = time.monotonic()
        blocks = 0
        try:
            with wave.open(str(self._path), "wb") as w:
                w.setnchannels(CHANNELS)
                w.setsampwidth(SAMPLE_WIDTH)
                w.setframerate(self.samplerate)
                while not writing.stop.is_set():
                    w.writeframes(pull(n))
                    blocks += 1
                    if self._realtime:
                        # 꺼내는 데 걸린 시간을 빼고 기다린다. 고정으로 쉬면 그 시간이 쌓여
                        # 파일이 실제보다 길어진다 (audio_in.WavSource 와 같은 이유).
                        delay = started + blocks * BLOCK_MS / 1000 - time.monotonic()
                        if delay > 0:
                            writing.stop.wait(delay)
        finally:
            # 이 실행의 것만 건드린다. 남의 실행 상태를 지우면 새 쓰기가 끝난 것으로 보인다.
            writing.done.set()


class DeviceSink:
    """실제 이어폰. sounddevice(PortAudio).

    device 를 안 주면 기본 출력 장치. Pi 에서는 USB 오디오를 **이름으로** 고정한다
    (F-03-R5 — Pi 5 에는 3.5mm 잭이 없고, 카드 번호는 부팅 순서에 따라 바뀐다).
    """

    def __init__(self, samplerate: int, device: int | str | None = None) -> None:
        self.samplerate = samplerate
        self._device = device
        self._stream = None
        self._underflow_mark = 0
        self._warning_mark = 0
        self.output_underflows = 0  # PortAudio 가 제때 못 받은 횟수 (누적)
        self.callback_warnings = 0  # 그 밖의 이상까지 포함한 횟수 (누적)

    @property
    def latency(self) -> float:
        """이미 장치 손에 넘어가 있는 소리의 길이(초). 안 열려 있으면 0.

        중단 지시를 내려도 **이만큼은 더 들린다**. F-03-R7 의 「0.5초 안」을 판정할 때
        이 값에 한 블록(BLOCK_MS)을 더한 것이 윗값이다. 장치·드라이버마다 크게 다르다 —
        같은 USB 이어폰에서 WASAPI 40ms, MME 200ms 였다(2026-10-26, PC).
        """
        return float(self._stream.latency) if self._stream is not None else 0.0

    def open(self, pull: Pull) -> None:
        if self._stream is not None:
            return
        # ⚠️ import 를 여기서 하는 이유: 모듈 맨 위에 두면 libportaudio2 가 없는 곳에서
        # 이 파일 자체가 안 열린다. 그러면 WavSink 만 쓰는 테스트까지 같이 죽는다.
        import sounddevice

        def callback(outdata, frames, time_info, status) -> None:
            if status:
                # ⚠️ 콜백 안에서는 세기만 한다. 여기서 로그를 쓰면 그 I/O 가 콜백을 늦춰
                # 더 끊기고, 그 끊김이 다시 로그를 부른다. 로그는 close() 에서 한 번에.
                self.callback_warnings += 1
                if status.output_underflow:
                    self.output_underflows += 1
            want = frames * CHANNELS * SAMPLE_WIDTH
            data = pull(want)
            # pull 은 모자라면 무음으로 채워서 돌려준다. 그래도 길이는 확인한다 —
            # 여기서 길이가 안 맞으면 PortAudio 가 통째로 터진다.
            if len(data) != want:
                data = data[:want].ljust(want, SILENCE)
            outdata[:] = data

        self._underflow_mark = self.output_underflows
        self._warning_mark = self.callback_warnings
        stream = sounddevice.RawOutputStream(
            samplerate=self.samplerate,
            channels=CHANNELS,
            dtype="int16",
            blocksize=int(self.samplerate * BLOCK_MS / 1000),
            device=self._device,
            callback=callback,
        )
        try:
            stream.start()
        except BaseException:
            # 연 것을 닫고 _stream 도 비워 둔 채로 올린다. 여기서 객체를 남기면 다음 open 이
            # "이미 열려 있다"고 보고 그냥 돌아가, 열린 줄 알면서 소리가 안 나간다.
            stream.close()
            raise
        self._stream = stream

    def close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is None:
            return
        # 이번 개방 구간에서 생긴 것만 본다. 누적으로 보면 한 번 끊긴 뒤로는 깨끗한
        # 구간마다 「끊김 0회」가 찍혀, 진짜 끊김이 눈에 안 들어온다.
        starved = self.output_underflows - self._underflow_mark
        odd = self.callback_warnings - self._warning_mark
        if odd:
            _log.warning(
                "이어폰 출력 이상 %d회 (그중 못 받은 것 %d회, 누적 %d회)",
                odd,
                starved,
                self.output_underflows,
            )
        # ⚠️ PortAudio 콜백 안에서 부르면 안 된다. Pa_StopStream 은 그 콜백이 끝나기를
        # 기다리므로 영영 안 돌아온다. 콜백 안에서 부르는 코드는 여기에 없다 —
        # pull() 은 통만 자르고 돌아온다.
        stream.stop()
        stream.close()


@dataclass
class Playback:
    """**한 발화**를 내보낸 기록. F-03-R11 이 요구하는 단위가 이것이다.

    ⚠️ 누적값이 아니다. 누적으로 두면 두 번째 발화부터 첫 발화의 시각이 그대로 찍힌다 —
    장치를 발화 사이에 안 닫기 때문에(F-03-R4) 저절로 비워지는 자리가 없다.
    audio_in.py 가 `_overflow_mark` 로 「이번 개방 구간만」을 센 것과 같은 이유다.
    """

    first_audio_at: float | None = None  # 첫 샘플을 장치에 넘긴 순간
    last_audio_at: float | None = None  # 마지막 샘플을 넘긴 순간
    played_bytes: int = 0  # 실제로 나간 소리 (무음 채움은 안 센다)
    silence_bytes: int = 0  # 통이 비어서 채워 넣은 무음
    starved: int = 0  # 말하는 중간에 통이 바닥난 횟수


class EarOutput:
    """무엇을 언제 내보내는가. F-03-R4·R7·R11 이 사는 자리.

    조각을 통에 쌓아 두고, 장치가 달라고 할 때 그만큼 잘라 준다. 통이 비면 무음을 준다 —
    **장치는 한 번 열면 발화가 끝날 때까지 안 닫는다**(F-03-R4: 조각 사이에 다시 열면
    「툭」 하는 소리가 난다).

    ⚠️ **write() 는 기다리지 않는다.** 통에 넣고 바로 돌아온다. 여기서 장치를 기다리면
    그동안 백엔드가 버튼도 화면도 못 본다 (경계를 넘는 값을 2026-10-25 에 쟀다 —
    파이프는 한 번에 305ms 멈췄고, 그래서 쓰지 않기로 했다).
    """

    def __init__(self, sink: AudioSink) -> None:
        self._sink = sink
        self._lock = threading.Lock()
        self._chunks: deque[bytes] = deque()
        self._head = 0  # 맨 앞 조각에서 이미 내보낸 바이트 수
        self._queued = 0  # 아직 안 나간 바이트 수
        self._open = False
        self._drained = threading.Event()
        self._drained.set()
        self._feeding = False  # 이 발화의 조각이 아직 더 올 예정인가

        # 중단된 발화의 늦은 조각을 가르는 두 가지. 둘 다 있어야 한다 —
        #   _accepting   중단·끝냄 뒤, 아직 다음 발화를 안 연 동안을 막는다
        #                (그 동안은 번호가 아직 같아서 번호로는 못 막는다)
        #   _utterance   다음 발화를 이미 연 뒤를 막는다
        #                (그때는 _accepting 이 다시 참이라 그것으로는 못 막는다)
        # 끼어들기는 중단하자마자 다음 발화를 열므로 **둘째가 실제로 걸리는 자리**다.
        self._accepting = False  # 지금 발화의 조각을 받는 중인가
        self._utterance = 0  # 발화 번호. begin() 마다 올린다

        # F-03-R11 계측. 시각은 전부 time.monotonic() 이다 — 벽시계는 뒤로 갈 수 있다.
        self.playback = Playback()  # 지금 발화의 기록. begin() 마다 새로 연다
        self.starved_total = 0  # 켜 있는 동안의 누적. 닫을 때 한 번 찍는다

    @property
    def is_open(self) -> bool:
        return self._open

    @property
    def queued_bytes(self) -> int:
        with self._lock:
            return self._queued

    @property
    def samplerate(self) -> int:
        return self._sink.samplerate

    def open(self) -> int:
        """장치를 연다. 첫 발화의 번호를 돌려준다 — write() 에 그것을 준다.

        이미 열려 있으면 **지금 발화의 번호를 그대로** 돌려준다. 새 발화를 열지 않는다.
        """
        if self._open:
            return self._utterance
        self._open = True
        # 이번 개방 구간만 센다. 누적으로 두면 한 번 끊긴 뒤로는 깨끗하게 쓴 구간을
        # 닫을 때마다 「끊겼다」가 또 찍혀, 진단이 엉뚱한 데를 가리킨다.
        # DeviceSink.close() 가 _underflow_mark 로 막은 것과 같은 자리다.
        utterance = self.begin()
        self.starved_total = 0
        try:
            self._sink.open(self._pull)
        except BaseException:
            self._open = False
            raise
        return utterance

    def begin(self) -> int:
        """새 발화를 시작한다. **이 발화의 번호**를 돌려준다. 조각을 넣을 때 쓴다.

        발화 단위 계측(F-03-R11)도 여기서 새로 연다.

        **장치는 안 건드린다.** 발화 사이에 여닫지 않는 것이 F-03-R4 다.

        앞 발화가 끝난 뒤에 부른다. 순서를 지키는 것은 재생 큐(B-6) 몫이다(F-06-R1) —
        앞 발화가 아직 통에 남아 있으면 그 소리가 새 발화 기록에 섞여 들어간다.

        ⚠️ 돌려받은 번호를 **쥐고 있다가** write() 에 넘긴다. 넣을 때마다 어댑터에서
        새로 읽어 오면 늘 맞아떨어져서 늦은 조각을 하나도 못 막는다.
        """
        with self._lock:
            self.playback = Playback()
            self._feeding = False
            self._accepting = True
            self._utterance += 1
            return self._utterance

    def finish(self) -> None:
        """이 발화의 조각은 여기까지다. 더 안 온다.

        이것을 받아야 **「말하는 중간에 끊긴 것」과 「발화가 끝나서 조용한 것」을 가를 수
        있다.** 안 부르면 발화가 끝난 뒤의 조용함까지 끊김으로 세어 숫자가 커진다 —
        거꾸로 세는 것보다 낫다. 조용히 0 이 되면 아무도 못 알아챈다.

        **이 뒤에 온 조각은 버린다.** 「여기까지」라고 해 놓고 받으면, 그 소리가 다음
        발화 앞에 끼어들어 나간다 (2026-10-27 실측).
        """
        with self._lock:
            self._feeding = False
            self._accepting = False

    def write(self, pcm: bytes, utterance: int) -> None:
        """조각 하나를 통에 넣는다. 기다리지 않는다.

        utterance 는 **begin() 이 돌려준 발화 번호**다. 지금 받는 중인 발화의 것이
        아니면 조용히 버린다 — 중단된 발화의 조각이 뒤늦게 올 수 있고, 그것 때문에
        부르는 쪽이 터지면 안 된다.

        조용히 버리는 자리 셋. 셋 다 **주는 쪽이 틀린 것이 아니라 늦게 온 것**이다.

            안 열려 있다      close() 뒤
            안 받는 중이다    stop()·finish() 뒤, 아직 다음 발화를 안 열었다
            번호가 다르다     그 사이에 다음 발화가 열렸다  ← 끼어들기가 여기다

        길이가 샘플 경계에 안 맞는 것은 다르다. 그건 주는 쪽이 틀린 것이라 알려 준다.
        """
        if len(pcm) % (CHANNELS * SAMPLE_WIDTH):
            raise AudioFormatError(
                f"mono·16비트라 길이가 {CHANNELS * SAMPLE_WIDTH}의 배수여야 한다. "
                f"받은 것: {len(pcm)}바이트"
            )
        if not pcm:
            return
        with self._lock:
            if not self._open or not self._accepting or utterance != self._utterance:
                return
            self._chunks.append(pcm)
            self._queued += len(pcm)
            self._drained.clear()
            # 조각이 왔다 = 이 발화가 아직 안 끝났다. begin() 을 안 불러도 끊김은
            # 세어진다 — 못 세는 쪽으로 조용히 틀리지 않게 한다.
            self._feeding = True

    def stop(self) -> int:
        """중단 지시(IF-C09). 아직 안 나간 소리를 버린다. 버린 바이트 수를 돌려준다.

        **장치는 닫지 않는다.** 바로 다음 발화가 올 수 있고, 그때 다시 열면 「툭」 소리와
        첫 소리 지연이 생긴다(F-03-R4).

        ⚠️ 이것만으로는 반만 멈춘 것이다. **TTS 래퍼에게도 멈추라고 해야 한다** —
        안 가져간다고 멈추지 않는 것을 2026-10-25 에 확인했다. 이쪽만 하면 뒤에서 계속
        만들며 CPU 를 먹고, 저쪽만 하면 이미 통에 든 몇 초가 끝까지 들린다.

        남는 지연은 **이미 장치 손에 넘어간 한 블록**뿐이다(BLOCK_MS). F-03-R7 의
        「0.5초 안」은 그 값을 실측해서 확인한다.
        """
        with self._lock:
            dropped = self._queued
            self._chunks.clear()
            self._head = 0
            self._queued = 0
            self._drained.set()
            self._feeding = False  # 끊었으니 더 안 온다. 뒤이은 조용함은 끊김이 아니다
            self._accepting = False  # 이 발화의 늦은 조각을 더 받지 않는다
        return dropped

    def drain(self, timeout: float | None = None) -> bool:
        """통이 빌 때까지 기다린다. 다 들렸다는 뜻은 아니다 — 장치 버퍼가 남아 있다.

        끝까지 재생했는지는 여기 말고 last_audio_at 으로 본다(F-03-R11).
        """
        return self._drained.wait(timeout)

    def close(self) -> None:
        if not self._open:
            return
        self._open = False  # 더 받지 않는다
        self.stop()
        self._sink.close()
        if self.starved_total:
            _log.warning("켜 있는 동안 소리가 %d번 끊겼다", self.starved_total)

    def _pull(self, want: int) -> bytes:
        """장치 스레드에서 불린다. 통에서 want 바이트를 잘라 주고, 모자라면 무음을 채운다.

        ⚠️ 여기서는 통을 자르기만 한다. 로그·시각 포맷·예외 처리를 넣으면 그 시간이
        그대로 끊김이 된다. 센 것은 나중에 밖에서 읽는다.
        """
        out = bytearray()
        with self._lock:
            while want > len(out) and self._chunks:
                chunk = self._chunks[0]
                part = chunk[self._head : self._head + (want - len(out))]
                out += part
                self._head += len(part)
                self._queued -= len(part)
                if self._head >= len(chunk):
                    self._chunks.popleft()
                    self._head = 0
            if not self._queued:
                self._drained.set()
            play, feeding = self.playback, self._feeding

        if out:
            now = time.monotonic()
            if play.first_audio_at is None:
                play.first_audio_at = now
            play.last_audio_at = now
            play.played_bytes += len(out)

        if len(out) < want:
            # ⚠️ 모자란 것이 다 끊김은 아니다. 「조각이 더 올 예정인가」로 가른다.
            #   아직 안 왔다 (begin 뒤, 첫 write 전)   시작 지연이지 끊김이 아니다
            #   더 안 온다 (finish·stop 뒤)           발화가 끝난 뒤의 조용함이다
            #   더 온다 (write 뒤)                   말하는 중간에 바닥났다.  끊겨 들린다
            # 통이 "덜 찬" 것만 보면 안 된다. 한 블록이 통째로 비는 쪽이 더 흔하고,
            # PortAudio 의 output_underflow 도 이것은 못 잡는다 — 우리가 제때 무음을
            # 돌려줬기 때문이다. 세는 데가 여기뿐이다.
            #
            # 「첫 소리가 났나」를 같이 보지 않는다. 그 조건이 한때 있었는데 닿을 수가
            # 없었다 — feeding 이 참이면 그 순간 통에 소리가 있고(write 가 둘을 같은 락
            # 안에서 바꾼다), 그러면 바로 위에서 first_audio_at 이 찍힌다. 지워도 시험
            # 77개가 전부 통과해서 알았다(2026-10-26).
            if feeding:
                play.starved += 1
                self.starved_total += 1
            play.silence_bytes += want - len(out)
            out += SILENCE * (want - len(out))
        return bytes(out)


def _tone(samplerate: int, seconds: float, hz: float = 440.0) -> bytes:
    import math

    frames = int(samplerate * seconds)
    amp = int(32767 * 0.3)
    out = bytearray()
    for i in range(frames):
        v = int(amp * math.sin(2 * math.pi * hz * i / samplerate))
        out += v.to_bytes(2, "little", signed=True)
    return bytes(out)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="이어폰 어댑터를 귀로 확인한다")
    parser.add_argument("--wav", help="장치 대신 이 WAV 파일로 내보낸다")
    parser.add_argument("--seconds", type=float, default=1.0)
    # ⚠️ 22050 이 기본이었는데 파이의 USB 카드가 그 값을 거절한다 — 44100·48000 만 받는다
    # (실측 2026-10-27 ssafy-03, /proc/asound/card2/stream0). 지금 엔진(Supertonic 3)도
    # 44100 이라 둘이 맞는다. 재생 코드 자체는 엔진이 주는 값을 그대로 쓰므로 안 바뀐다.
    parser.add_argument(
        "--rate", type=int, default=44100, help="엔진이 정하는 값 (Supertonic 3 은 44100)"
    )
    parser.add_argument(
        "--device",
        help="출력 장치 번호나 이름. Pi 에서는 USB 카드를 이름으로 고정한다 (F-03-R5)",
    )
    parser.add_argument("--list", action="store_true", help="출력 장치를 훑어보고 끝낸다")
    parser.add_argument(
        "--stop-after",
        type=float,
        help="이만큼 지난 뒤 중단 지시를 넣는다. 소리가 즉시 멎어야 한다",
    )
    parser.add_argument(
        "--gap",
        type=float,
        default=0.0,
        help="조각 사이에 이만큼 쉰다. TTS 가 조각을 띄엄띄엄 주는 것을 흉내 낸다. "
        "조각 길이보다 길게 주면 소리가 끊기고, 그 횟수가 「끊김」에 잡혀야 한다",
    )
    args = parser.parse_args()

    if args.list:
        import sounddevice

        for i, d in enumerate(sounddevice.query_devices()):
            if d["max_output_channels"] > 0:
                api = sounddevice.query_hostapis(d["hostapi"])["name"]
                print(f"[{i}] {d['name']}  ({api})")
        return

    device: int | str | None = args.device
    if device is not None and device.isdigit():
        device = int(device)

    sink: AudioSink = (
        WavSink(args.wav, args.rate, realtime=True)
        if args.wav
        else DeviceSink(args.rate, device)
    )
    ear = EarOutput(sink)

    print(f"출력: {('WAV ' + args.wav) if args.wav else f'이어폰 {device or 0}'} · {args.rate}Hz")
    ear.open()
    utterance = ear.begin()  # 이 발화의 번호. 조각을 넣을 때 같이 준다
    # 조각으로 쪼개서 넣는다 — TTS 가 주는 모양이 이렇다. 장치는 한 번만 열린다(F-03-R4).
    tone = _tone(args.rate, args.seconds)
    # 다섯 조각으로 나누되 샘플 경계에 맞춘다. 아주 짧으면 통째로 한 조각이다 —
    # max 가 없으면 step 이 0 이 되어 range() 가 터진다.
    step = max(len(tone) // 5 // 2 * 2, CHANNELS * SAMPLE_WIDTH)
    chunk_seconds = step / (CHANNELS * SAMPLE_WIDTH) / args.rate
    print(f"조각 {-(-len(tone) // step)}개 · 조각 하나 {chunk_seconds:.2f}초 · 사이 쉼 {args.gap:.2f}초")
    for i in range(0, len(tone), step):
        ear.write(tone[i : i + step], utterance)
        if args.gap:
            time.sleep(args.gap)
    ear.finish()  # 조각은 여기까지다. 이 뒤의 조용함은 끊김이 아니다

    if args.stop_after:
        time.sleep(args.stop_after)
        # ⚠️ 여기에 em dash 를 쓰면 안 된다. 윈도 콘솔(cp949)이 못 찍고 터진다.
        print(f"중단: 안 나간 소리 {ear.stop()}바이트를 버렸다")
    else:
        ear.drain(timeout=args.seconds + 5)
        time.sleep(0.3)  # 장치 버퍼에 남은 것이 나갈 시간
    ear.close()

    play = ear.playback
    played = play.played_bytes / (CHANNELS * SAMPLE_WIDTH) / args.rate
    print(f"나간 소리 {played:.2f}초 · 채운 무음 {play.silence_bytes}바이트 · 끊김 {play.starved}회")
    if play.first_audio_at and play.last_audio_at:
        print(f"첫 샘플에서 마지막 샘플까지 {play.last_audio_at - play.first_audio_at:.2f}초")


if __name__ == "__main__":
    main()
