# play_trace.py: 재생 지시 하나의 계측 줄 (S15P31E111-183)
#
# 줄은 mt_first_fragment · mt_done · tts_first_in · tts_first_audio · play_start · play_done 여섯이다.
# device_b 가 **계측이 켜져 있을 때만** 이 함수 · 객체로 감싼다. 꺼져 있으면 원래 함수가 그대로 돈다.
# 그래서 재생 순서와 첫 소리 규칙(device/play.py Speaking)은 안 바뀐다.
#
# 스레드가 둘이다 (device_b.py 머리 "-162 · -178"). 둘이 만지는 칸이 겹치지 않는다.
#   mt_pieces   재생 스레드. 번역 조각을 흘리며 mt_first_fragment · mt_done 을 쓴다 (device_b._play)
#   PlayTrace   이어폰 스레드. 합성 · 통 넣기를 감싼다 (device_b._speak)
#
# 합성 첫 조각과 첫 소리는 다른 시각이다.
#   tts_first_audio  합성기가 첫 조각을 낸 순간. 이어폰 스레드에서 바로 쓴다
#   play_start       그 소리의 첫 샘플이 장치로 넘어간 순간. Speaking 이 소리를 쌓았다 넣거나 앞 발화가 통에 남으면 더 늦다
#   play_done        마지막 샘플이 장치로 넘어간 순간. _speak 가 돌아온 뒤에 난다
# 뒤의 둘은 장치 스레드에서 시각만 찍는다 (EarOutput.mark_first · mark_last). 쓰는 일은 device_b 의 _heard_work 가 한다.

from contract.eventlog import Stage


def mt_pieces(log, utt, pieces):
    """번역 조각을 그대로 흘리며 첫 조각과 끝을 적는다. **재생 스레드**에서 쓴다.

    ⚠️ 끝까지 안 꺼내 가면(끼어들기 · 끝내기로 잘렸다) mt_done 을 안 쓴다.
    """
    said = []
    for piece in pieces:
        if not said:
            log.event(Stage.MT_FIRST_FRAGMENT, utt)
        said.append(piece)
        yield piece
    log.event(Stage.MT_DONE, utt, text="".join(said).strip())


class PlayTrace:
    """Play 하나에 하나. **이어폰 스레드**에서만 쓴다. 표시만 장치 스레드로 넘어간다."""

    def __init__(self, log, utt, ear, cmd_ns):
        self._log, self._utt, self._ear, self._cmd_ns = log, utt, ear, cmd_ns
        self._clause_in = self._audio_out = self._written = False

    def synthesize(self, synthesize):
        """합성 함수를 감싼다. 첫 구와 첫 조각을 적는다."""

        def run(clause):
            if not self._clause_in:
                self._clause_in = True
                self._log.event(Stage.TTS_FIRST_IN, self._utt, clause=clause)
            for pcm in synthesize(clause):
                if not self._audio_out:
                    self._audio_out = True
                    self._log.event(Stage.TTS_FIRST_AUDIO, self._utt)
                yield pcm

        return run

    def write(self, write):
        """통에 넣는 함수를 감싼다. 이 발화의 첫 샘플 자리에 표시를 단다."""

        def run(pcm):
            if not self._written:
                self._written = True
                self._ear.mark_first((Stage.PLAY_START, self._utt, {}, self._cmd_ns))
            write(pcm)

        return run

    def finish(self, speaking, samplerate, starved):
        """통에 다 넣었다. 마지막 샘플 자리에 표시를 단다. 소리가 하나도 없었으면 dropped 로 적는다."""
        if not self._written:
            self._log.event(Stage.DROPPED, self._utt, reason="no_audio")
            return
        extra = {"clauses": speaking.clauses, "held_clauses": speaking.held_before_start,
                 "audio_s": round(speaking.audio_bytes / 2 / samplerate, 3), "starved": starved}
        self._ear.mark_last((Stage.PLAY_DONE, self._utt, extra, None))
