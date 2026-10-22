# audio_in.py: 마이크를 열고 닫고, 들어온 소리를 16kHz·모노·int16 블록으로 내놓는다 (S15P31E111-31)
#
# 돌려 보기 (실제 마이크. 3초 녹음해서 블록 수와 피크를 찍는다)
#   .venv\Scripts\python backend\device\audio_in.py
#   .venv\Scripts\python backend\device\audio_in.py --wav rec.wav     # 파일을 입력으로
#
# 두 가지만 한다.
#   AudioSource  소리가 어디서 오는가.  장치(DeviceSource) 와 파일(WavSource) 을 바꿔 끼운다
#   MicInput     언제 여는가.  "현재 발언자 = 나" 일 때만 열고 그 밖의 상태면 즉시 닫는다 (SRS F-07-R5)
#
# 둘을 나눈 이유는 바뀌는 이유가 다르기 때문이다 — 규칙은 발언권 명세가 바뀔 때,
# 소스는 장치가 바뀔 때. 사람이 마이크에 대고 말하지 않아도 회귀 테스트가 돌아야 해서
# 파일 쪽이 필요하다.
#
# 여기서 안 하는 것
#   분절·무음 판정(VAD)   AI 트랙 몫.  on_block 이 그 자리다 — 감싸서 붙이면 된다
#   무음 10초 신호         10초 타이머를 A 와 B 중 누가 쥐는지가 backend-split.md §9 ①번으로 열려 있다
#   contract/ 의 이름들    Event·마이크 지시는 아직 저장소에 없다.  이 어댑터는 "열라면 연다"까지다
#
# 샘플레이트를 왜 16kHz 로 바로 여는가
#   audio-frontend.md §1 의 권장 파이프라인은 48kHz 캡처 → 16kHz 리샘플이다.  그 48kHz 는
#   잡음 억제(RNNoise)가 48kHz 전용이라서 필요한 것인데, 그걸 쓸지는 §3 이 "A/B 실측 후 결정"
#   으로 남겼다(AI 트랙).  10/19 에 이 노트북에서 16kHz 로 입력·출력이 그냥 열렸고(피크 -8.7 dBFS),
#   §7 도 ALSA plughw 에 변환을 맡기는 길을 적어 두었다.  그래서 지금은 바로 16kHz 로 연다.
#   ⚠️ RNNoise 를 쓰기로 하면 여기가 바뀐다 — 48kHz 로 열고 리샘플 단을 하나 끼워야 한다.
#
# 블록이 왜 320프레임(20ms)인가
#   audio-frontend.md §7 이 20~30ms 를 권하고, §2 표의 WebRTC VAD 는 10·20·30ms 프레임만 받는다.
#   나중에 VAD 가 붙을 때 블록을 다시 쪼개지 않도록 처음부터 합법 프레임으로 낸다.
#
# 스레드 계약 — 이 파일에 락이 없는 이유
#   open() 과 close() 는 **한 스레드에서만** 부른다.  python-backend.md §3 이 "모든 이벤트를
#   asyncio 루프 하나로 모으고 상태 변경은 그 루프 안에서만" 으로 정해 두었고, 마이크 지시도
#   그 이벤트 중 하나다.  그래서 여러 스레드가 동시에 여닫는 경우를 막는 장치를 두지 않는다.
#
#   ⚠️ on_block 은 그 루프가 아니라 소스의 제 스레드에서 불린다 — 장치 쪽은 PortAudio,
#   파일 쪽은 여기서 띄운 스레드.  받는 쪽에서 loop.call_soon_threadsafe 로 루프에 넘긴다.
#   그 안에서 close() 를 부르면 안 된다(RuntimeError 로 알려 준다).  닫고 싶으면 루프에
#   넘겨서 루프가 close() 를 부른다.
#
#   뼈대(A-11)가 여러 스레드에서 여닫는 모양으로 정해지면 그때 맞춰 넣는다.  미리 넣었다가
#   네 차례의 리뷰를 그 장치의 버그로 보냈다(2026-10-21).

from __future__ import annotations

import logging
import threading
import time
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

_log = logging.getLogger(__name__)

# model-wrapper.md 3절 Transcriber.feed(pcm) 이 받는 모양과 같다
SAMPLE_RATE = 16_000
CHANNELS = 1
SAMPLE_WIDTH = 2  # int16 리틀엔디언
BLOCK_FRAMES = 320  # 20ms
BLOCK_BYTES = BLOCK_FRAMES * CHANNELS * SAMPLE_WIDTH  # 640

OnBlock = Callable[[bytes], None]


class AudioFormatError(ValueError):
    """16kHz·모노·int16 이 아닌 입력."""


class MicContractError(RuntimeError):
    """MicInput 을 쓰는 쪽이 스레드 계약을 어겼다.

    소비자(on_block)가 터진 것과 구분하려고 따로 둔다. 소비자 예외는 블록 하나를 버리고
    넘어가지만, 이것은 부르는 쪽을 고쳐야 하는 일이라 삼키지 않고 그대로 올린다.
    """


class AudioSource(Protocol):
    """소리가 오는 곳. start 하면 블록을 밀어 넣기 시작하고 stop 하면 멎는다."""

    def start(self, on_block: OnBlock) -> None: ...

    def stop(self) -> None: ...


def _check_format(w: wave.Wave_read) -> None:
    got = (w.getframerate(), w.getnchannels(), w.getsampwidth())
    want = (SAMPLE_RATE, CHANNELS, SAMPLE_WIDTH)
    if got != want:
        raise AudioFormatError(
            f"16000Hz·1채널·16비트여야 한다. "
            f"받은 것: {got[0]}Hz·{got[1]}채널·{got[2] * 8}비트"
        )


class _Playback:
    """한 번의 재생. 파일·스레드·신호를 이 실행만 들고 있다.

    ⚠️ 이것을 인스턴스가 하나씩 들고 있으면 안 된다. `stop()` 의 join 은 1초에 끊기므로
    느린 소비자 앞에서는 **옛 스레드가 살아 있는 채로** stop 이 끝난다. 신호를 공유하면
    바로 이어진 `start()` 가 그 신호를 끄면서 **옛 스레드까지 되살린다** —
    읽는 스레드가 둘이 되어 같은 `on_block` 에 두 줄기가 들어간다 (MR !21 리뷰, 2026-10-22).
    """

    __slots__ = ("wav", "thread", "stop", "done")

    def __init__(self, wav: wave.Wave_read) -> None:
        self.wav = wav
        self.thread: threading.Thread | None = None
        self.stop = threading.Event()
        self.done = threading.Event()


class WavSource:
    """WAV 파일에서 읽는다. 사람 목소리 없이 회귀 테스트를 돌리기 위한 입력.

    장치 쪽과 똑같이 다른 스레드에서 밀어 넣는다. 그래야 받는 코드가 둘을 구분하지 않는다.
    realtime=True 면 실제 속도로 흘린다(사람이 들어 볼 때). 블록마다 고정으로 쉬는 것이
    아니라 시작 시각 기준 마감까지만 쉰다 — 고정으로 쉬면 on_block 에 걸린 시간이 쌓인다.
    """

    def __init__(self, path: str | Path, *, realtime: bool = False) -> None:
        self._path = Path(path)
        self._realtime = realtime
        self._play: _Playback | None = None

    def start(self, on_block: OnBlock) -> None:
        play = self._play
        # "돌고 있다" 는 멈추라고 한 적이 없고 아직 살아 있을 때다. 멈추라고 한 실행은
        # 아직 안 죽었어도 끝난 것으로 본다 — 자기 신호를 보고 곧 나간다.
        if (
            play is not None
            and not play.stop.is_set()
            and play.thread is not None
            and play.thread.is_alive()
        ):
            return
        # 형식 확인은 여기서 한다. 스레드 안에서 터지면 부르는 쪽이 못 본다.
        w = wave.open(str(self._path), "rb")
        try:
            _check_format(w)
        except AudioFormatError:
            w.close()
            raise
        play = _Playback(w)
        play.thread = threading.Thread(
            target=self._run, args=(play, on_block), name="wav-source", daemon=True
        )
        self._play = play
        play.thread.start()

    def stop(self) -> None:
        play = self._play
        if play is None:
            return
        play.stop.set()
        if play.thread is not None and play.thread is not threading.current_thread():
            play.thread.join(timeout=1.0)
        # 파일은 여기서 안 닫는다. join 이 시간 초과했을 수 있고, 그러면 아직 읽고 있는
        # 스레드의 파일을 닫는 셈이 된다. 읽는 쪽이 끝나면서 스스로 닫는다(_run 의 finally).

    def wait(self, timeout: float | None = None) -> bool:
        """읽는 스레드가 끝날 때까지 기다린다. 장치 소스에는 없다 — 끝이 없기 때문이다.

        끝났다는 것이지 끝까지 읽었다는 뜻은 아니다. stop() 으로 끊겼을 수도 있다.
        """
        play = self._play
        if play is None:
            return True
        return play.done.wait(timeout)

    def _run(self, play: _Playback, on_block: OnBlock) -> None:
        started = time.monotonic()
        sent = 0
        try:
            while not play.stop.is_set():
                raw = play.wav.readframes(BLOCK_FRAMES)
                if not raw:
                    break
                if len(raw) < BLOCK_BYTES:
                    # 마지막 자투리는 무음으로 채운다. 길이가 다른 블록을 ASR 에 주지 않는다.
                    raw += b"\x00" * (BLOCK_BYTES - len(raw))
                if play.stop.is_set():
                    # 읽는 사이에 멈추라는 지시가 왔다. 이 블록은 안 넘긴다.
                    break
                on_block(raw)
                sent += 1
                if self._realtime:
                    # 처리 시간을 빼고 기다린다. 블록마다 고정 20ms 를 쉬면 on_block 에 걸린
                    # 시간이 그대로 쌓여, 10초짜리 파일이 11초가 된다.
                    delay = started + sent * BLOCK_FRAMES / SAMPLE_RATE - time.monotonic()
                    if delay > 0:
                        play.stop.wait(delay)
        finally:
            # 이 실행의 것만 건드린다. 남의 실행 상태를 지우면 새 재생이 끝난 것으로 보인다.
            play.wav.close()
            play.done.set()


class DeviceSource:
    """실제 마이크. sounddevice(PortAudio).

    device 를 안 주면 기본 입력 장치. Pi 에서는 USB 사운드카드를 이름으로 고정한다
    (audio-frontend.md §7 — 카드 번호는 부팅 순서에 따라 바뀐다).
    """

    def __init__(self, device: int | str | None = None) -> None:
        self._device = device
        self._stream = None
        self._overflow_mark = 0
        self._warning_mark = 0
        self.input_overflows = 0  # PortAudio 가 버린 입력 횟수 (누적)
        self.callback_warnings = 0  # 유실 말고 다른 이상까지 포함한 횟수 (누적)

    def start(self, on_block: OnBlock) -> None:
        if self._stream is not None:
            return
        # ⚠️ import 를 여기서 하는 이유: 모듈 맨 위에 두면 libportaudio2 가 없는 곳에서
        # 이 파일 자체가 안 열린다. 그러면 WavSource 만 쓰는 테스트까지 같이 죽는다.
        import sounddevice

        def callback(indata, frames, time_info, status) -> None:
            if status:
                # ⚠️ 콜백 안에서는 세기만 한다. 여기서 로그를 쓰면 그 I/O 가 콜백을 늦춰
                # 유실이 더 나고, 그 유실이 다시 로그를 부른다. 로그는 stop() 에서 한 번에.
                self.callback_warnings += 1
                if status.input_overflow:
                    self.input_overflows += 1
            # indata 는 PortAudio 가 돌려 쓰는 버퍼다. bytes() 로 복사해서 넘겨야 한다.
            on_block(bytes(indata))

        self._overflow_mark = self.input_overflows
        self._warning_mark = self.callback_warnings
        stream = sounddevice.RawInputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=BLOCK_FRAMES,
            device=self._device,
            callback=callback,
        )
        try:
            stream.start()
        except BaseException:
            # 연 것을 닫고 _stream 도 비워 둔 채로 올린다. 여기서 객체를 남기면 다음 open 이
            # "이미 열려 있다"고 보고 그냥 돌아가, 마이크가 열린 줄 알면서 소리가 안 들어온다.
            stream.close()
            raise
        self._stream = stream

    def stop(self) -> None:
        stream, self._stream = self._stream, None
        if stream is None:
            return
        # 이번 개방 구간에서 생긴 것만 본다. 누적으로 보면 한 번 유실된 뒤로는
        # 깨끗한 구간마다 「유실 0회」가 찍혀, 진짜 유실이 눈에 안 들어온다.
        lost = self.input_overflows - self._overflow_mark
        odd = self.callback_warnings - self._warning_mark
        if odd:
            _log.warning(
                "마이크 입력 이상 %d회 (그중 유실 %d회, 유실 누적 %d회)",
                odd,
                lost,
                self.input_overflows,
            )
        # ⚠️ PortAudio 콜백 안에서 부르면 안 된다. Pa_StopStream 은 그 콜백이 끝나기를
        # 기다리므로 영영 안 돌아온다. 그래서 MicInput.close 가 그 경우를 막는다.
        stream.stop()
        stream.close()


class MicInput:
    """마이크를 언제 여는가. SRS F-07-R5 가 사는 자리.

    "현재 발언자 = 나" 를 받은 뒤에만 열고, 그 밖의 상태를 받으면 즉시 닫는다.
    같은 지시가 두 번 와도 결과가 같다(발언권은 멱등이다 — backend-split.md A-2).

    ⚠️ **open() 과 close() 는 한 스레드에서만 부른다.**
    python-backend.md 3절이 "모든 이벤트를 asyncio 루프 하나로 모으고 상태 변경은 그 루프
    안에서만" 으로 정해 두었고, 마이크 지시도 그 이벤트 중 하나다. 그래서 여기에 락이 없다.
    블록을 주는 스레드(on_block 안)에서는 close() 를 부르지 않는다 — 부르면 그 스레드가
    자기를 기다리게 되므로, 멈추는 대신 MicContractError 로 알려 준다. 거기서 닫고 싶으면
    루프에 넘겨서 루프가 부른다(loop.call_soon_threadsafe).
    """

    def __init__(self, source: AudioSource, on_block: OnBlock) -> None:
        self._source = source
        self._on_block = on_block
        self._open = False
        self._deliver_thread: int | None = None
        self._error_mark = 0
        self.consumer_errors = 0  # on_block 이 터진 횟수 (누적)

    @property
    def is_open(self) -> bool:
        return self._open

    def open(self) -> None:
        if self._open:
            return
        self._open = True
        self._error_mark = self.consumer_errors
        try:
            self._source.start(self._deliver)
        except BaseException:
            self._open = False
            raise

    def close(self) -> None:
        if threading.get_ident() == self._deliver_thread:
            raise MicContractError(
                "on_block 안에서 close() 를 부르면 안 된다 — 소스를 멈추는 일이 "
                "바로 그 스레드가 끝나기를 기다린다. 닫으라는 지시를 이벤트 루프로 넘기고 "
                "루프에서 close() 를 불러라 (python-backend.md 3절)."
            )
        if not self._open:
            return
        self._open = False  # 블록은 이 순간 끊긴다. F-07-R5 는 여기서 지켜졌다
        self._source.stop()
        버린것 = self.consumer_errors - self._error_mark
        if 버린것:
            _log.warning("이번 개방에서 블록 %d개를 소비자 예외로 버렸다", 버린것)

    def _deliver(self, pcm: bytes) -> None:
        self._deliver_thread = threading.get_ident()
        # 닫은 뒤에 소스 스레드가 늦게 한 번 더 부를 수 있다. 그건 내보내지 않는다.
        if not self._open:
            return
        try:
            self._on_block(pcm)
        except MicContractError:
            # 계약 위반은 삼키지 않는다. 소비자가 터진 것이 아니라 부르는 쪽을 고쳐야 하는
            # 일이고, 아래에서 같이 받으면 "블록 하나 버렸다"로 묻혀 마이크가 안 닫힌 채
            # 남는다. 올려 보내면 그 자리에서 크게 터져 눈에 띈다.
            raise
        except Exception:
            # ⚠️ 소비자가 터져도 마이크는 계속 돈다. 예외를 그냥 올려 보내면 WavSource 는
            # 읽는 스레드가 죽고 DeviceSource 는 PortAudio 가 스트림을 끝내는데, 여기서는
            # 그걸 모르고 _open 을 참으로 둔다 — 그 발언이 통째로 사라진다.
            # on_block 은 ASR 래퍼를 부르는 자리이고 래퍼는 WrapperError 를 올릴 수 있다
            # (model-wrapper.md 2절). 그 발화 하나를 버리고 다음 블록으로 간다.
            self.consumer_errors += 1
            if self.consumer_errors - self._error_mark == 1:
                # 첫 번째만 자국을 남긴다. 매번 쓰면 그 I/O 가 다시 입력을 흘린다.
                _log.exception("블록을 넘기다 터졌다. 이 블록은 버리고 계속한다")


def _peak_dbfs(pcm: bytes) -> float:
    import math

    peak = max(
        abs(int.from_bytes(pcm[i : i + 2], "little", signed=True))
        for i in range(0, len(pcm), 2)
    )
    return -math.inf if peak == 0 else 20 * math.log10(peak / 32768)


def main() -> None:
    import argparse
    import time

    parser = argparse.ArgumentParser(description="마이크 어댑터를 눈으로 확인한다")
    parser.add_argument("--wav", help="장치 대신 이 WAV 파일을 입력으로 쓴다")
    parser.add_argument("--seconds", type=float, default=3.0)
    parser.add_argument(
        "--device",
        help="입력 장치 번호나 이름. 안 주면 기본 장치인데, 기본이 무음을 주는 경우가 있다 "
        "(2026-10-21 이 노트북에서 MME 사운드 매퍼가 그랬다). --list 로 골라서 넣는다",
    )
    parser.add_argument("--list", action="store_true", help="입력 장치를 훑어보고 끝낸다")
    args = parser.parse_args()

    if args.list:
        import sounddevice

        for i, d in enumerate(sounddevice.query_devices()):
            if d["max_input_channels"] > 0:
                api = sounddevice.query_hostapis(d["hostapi"])["name"]
                print(f"[{i}] {d['name']}  ({api})")
        return

    device: int | str | None = args.device
    if device is not None and device.isdigit():
        device = int(device)

    blocks: list[bytes] = []
    source: AudioSource = WavSource(args.wav) if args.wav else DeviceSource(device)
    mic = MicInput(source, on_block=blocks.append)

    if args.wav:
        print(f"입력: WAV {args.wav}")
    else:
        print(f"입력: 마이크 {device if device is not None else '(기본 장치)'}")
    mic.open()
    print(f"열림: {mic.is_open}")
    if args.wav:
        source.wait(timeout=args.seconds + 5)  # type: ignore[union-attr]
    else:
        time.sleep(args.seconds)
    mic.close()
    print(f"닫힘: {not mic.is_open}")

    pcm = b"".join(blocks)
    sizes = {len(b) for b in blocks}
    print(f"블록 {len(blocks)}개 · 크기 {sizes} · {len(pcm) // 2}샘플")
    if pcm:
        print(f"피크 {_peak_dbfs(pcm):.1f} dBFS")


if __name__ == "__main__":
    main()
