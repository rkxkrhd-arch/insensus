# test_play.py: 재생 지시 하나를 구 단위로 흘리는 순서와 시작 규칙 (S15P31E111-162)
#
# 시험 이름은 영어로 쓴다 (2026-11-03 결정). 주석은 한국어다.
#
# 스레드도 장치도 없다. 가짜 번역 조각·가짜 합성기·가짜 시계로 **순서와 시각**만 본다.
# 구 나누기는 ai/src/interp/tts/clauses.py 의 규칙을 따라 적은 작은 것을 쓴다 — 백엔드 가상환경에는
# interp 의존성(numpy)이 없어 interp 를 못 들여온다. 진짜 clauses.py 는 파일로 직접 읽어 한 번 대조한다.

import importlib.util
import re
from pathlib import Path

import pytest

from device.play import SAMPLE_WIDTH, Speaking, stream_clauses

_END = re.compile(r"[,.!?]+(?=\s|$)")


def split(text, min_chars=6):
    """clauses.split_clauses 의 축소판: 문장부호 뒤에서 자르고, 공백을 한 칸으로 줄이고, 짧은 구는 붙인다."""
    text = " ".join(text.split())
    if not text:
        return []
    out, pos = [], 0
    for m in _END.finditer(text):
        out.append(text[pos:m.end()].strip())
        pos = m.end()
    if text[pos:].strip():
        out.append(text[pos:].strip())
    merged = []
    for piece in out:
        if merged and len(merged[-1]) < min_chars:
            merged[-1] = f"{merged[-1]} {piece}"
        else:
            merged.append(piece)
    if len(merged) > 1 and len(merged[-1]) < min_chars:
        last = merged.pop()
        merged[-1] = f"{merged[-1]} {last}"
    return merged


def real_split():
    """저장소의 진짜 구 나누기. interp 패키지를 거치지 않고 파일만 읽는다 (그 파일은 re 만 쓴다)."""
    path = Path(__file__).resolve().parents[3] / "ai" / "src" / "interp" / "tts" / "clauses.py"
    if not path.is_file():
        pytest.skip(f"진짜 구 나누기가 없다: {path}")
    spec = importlib.util.spec_from_file_location("e111_clauses", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.split_clauses


# --- 구 흘리기 ----------------------------------------------------------------


def test_one_piece_streams_like_a_plain_split():
    """옮기지 않는 발화는 조각 하나다. 결과는 split(text) 와 같아야 한다."""
    text = "안녕하세요, 반갑습니다. 오늘 안전 교육을 시작하겠습니다."
    assert list(stream_clauses([text], split)) == split(text)


def test_a_clause_is_handed_over_before_the_last_piece_arrives():
    """다 옮기기를 기다리지 않는다. 앞 구는 뒤 조각이 오기 전에 나간다."""
    pieces = ["Hello there, ", "how are you", " today? ", "I am fine."]
    seen_at = []  # (몇 번째 조각까지 읽고, 어느 구가 나왔나)
    read = 0

    def tap():
        nonlocal read
        for piece in pieces:
            read += 1
            yield piece

    for clause in stream_clauses(tap(), split):
        seen_at.append((read, clause))

    assert seen_at == [
        (2, "Hello there,"),  # 둘째 조각까지 읽었을 때 첫 구가 나왔다. 넷째를 기다리지 않았다
        (4, "how are you today?"),
        (4, "I am fine."),
    ]


def test_the_last_clause_is_held_while_it_may_still_grow():
    """마지막 구는 아직 자라는 중일 수 있다. 조각이 끝나야 낸다."""
    pieces = ["Good morning, ", "every", "one."]
    out = list(stream_clauses(pieces, split))
    assert out == ["Good morning,", "everyone."]  # "every" 와 "one." 이 한 구로 붙었다


def test_doubled_spaces_and_newlines_do_not_lose_a_clause():
    """⚠️ 함정. 구 나누기는 공백을 한 칸으로 줄인다. 모아 둔 글도 같게 줄여야 구를 찾는다 (listener.py, 10/29)."""
    pieces = ["안녕하세요,\n\n반갑습니다.  ", "오늘  안전 교육을\n시작하겠습니다."]
    assert list(stream_clauses(pieces, split)) == ["안녕하세요,", "반갑습니다.", "오늘 안전 교육을 시작하겠습니다."]


def test_a_trailing_space_is_kept_so_words_do_not_glue():
    """"Hello, world " 뒤에 "is" 가 오면 "world is" 다. 끝 공백을 버리면 "worldis" 가 된다."""
    pieces = ["Hello there, world ", "is here."]
    assert list(stream_clauses(pieces, split)) == ["Hello there,", "world is here."]


def test_no_trailing_space_lets_a_word_continue():
    pieces = ["Hello there, wor", "ld is here."]
    assert list(stream_clauses(pieces, split)) == ["Hello there,", "world is here."]


def test_streaming_matches_the_real_clause_splitter():
    """진짜 구 나누기(짧은 구 붙이기·60자 자르기 포함)로도 조각으로 흘린 결과가 통째로 나눈 것과 같다."""
    split_clauses = real_split()
    text = "Yes, I see.\n\nPlease  check the crane\nbefore lifting, and keep everyone away from the load. Thank you!"
    pieces = [text[i:i + 7] for i in range(0, len(text), 7)]  # 임의의 지점에서 잘린 조각
    assert list(stream_clauses(pieces, split_clauses)) == split_clauses(text)


# --- 시작 규칙 ------------------------------------------------------------------

RATE = 1000  # 1초 = 2000바이트. 계산이 눈에 보이게


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class Synth:
    """글자당 synth_per_char 초가 걸리고, 글자당 audio_per_char 초짜리 소리를 한 조각으로 낸다."""

    def __init__(self, clock, *, synth_per_char, audio_per_char):
        self.clock = clock
        self.synth_per_char = synth_per_char
        self.audio_per_char = audio_per_char
        self.made = []

    def __call__(self, clause):
        self.clock.t += self.synth_per_char * len(clause)
        self.made.append(clause)
        yield b"\x01\x00" * int(RATE * self.audio_per_char * len(clause))


def seconds(chunks):
    return sum(len(c) for c in chunks) / SAMPLE_WIDTH / RATE


def speak(clauses, *, synth_per_char, audio_per_char, fill_first=True):
    clock = Clock()
    synth = Synth(clock, synth_per_char=synth_per_char, audio_per_char=audio_per_char)
    written = []  # (쓴 시각, 조각)
    s = Speaking(synth, lambda pcm: written.append((clock.t, pcm)), RATE, fill_first=fill_first, now=clock)
    for clause in clauses:
        s.say(clause)
    s.end()
    return s, written, synth


def test_plain_streaming_writes_the_first_clause_as_soon_as_it_is_made():
    """③: 쌓지 않는다. 첫 구를 만들자마자 넣는다."""
    s, written, _ = speak(["ab", "cdefghij"], synth_per_char=0.5, audio_per_char=0.2, fill_first=False)

    assert s.held_before_start == 0
    assert [t for t, _ in written] == [1.0, 5.0]  # 구 하나 만들고 바로, 다음 구 만들고 바로
    assert s.started_at == 0.0  # 첫 구를 만들기 **전에** 시작했다


def test_a_short_first_clause_waits_for_one_more_before_starting():
    """②: 첫 구 소리(0.4초)로는 다음 구(4초 걸림)를 만드는 동안 못 버틴다. 하나 더 만들고 시작한다.

    2026-11-04 파이 실측의 모양: 구 1 이 1.11초치인데 구 2 가 나오기까지 2.2초 걸려 1.3초가 빈다.
    """
    #   구 1 "ab"        만드는 데 1.0초, 소리 0.4초
    #   구 2 "cdefghij"  만드는 데 4.0초 (짐작 0.5×8 = 4.0 > 쌓인 0.4) → 하나 더 만든다. 소리 1.6초
    #   구 3 "kl"        짐작 0.5×2 = 1.0 ≤ 쌓인 2.0 → 시작
    s, written, _ = speak(["ab", "cdefghij", "kl"], synth_per_char=0.5, audio_per_char=0.2)

    assert s.held_before_start == 2
    assert s.started_at == 5.0  # 구 1 (1.0) + 구 2 (4.0) 를 만든 뒤
    assert [t for t, _ in written] == [5.0, 5.0, 6.0]  # 쌓아 둔 둘을 한꺼번에, 셋째는 만들고 바로
    assert seconds([pcm for _, pcm in written]) == pytest.approx(2.4)


def test_a_long_first_clause_starts_right_away_and_loses_nothing():
    """②: 첫 구 소리가 다음 구를 만드는 동안 버틸 만큼이면 바로 시작한다. ③ 과 첫 소리 시각이 같다 (손해 0)."""
    #   구 1 (10자)  만드는 데 5.0초, 소리 2.0초.   구 2 (2자) 짐작 1.0 ≤ 2.0 → 시작
    s, written, _ = speak(["abcdefghij", "kl"], synth_per_char=0.5, audio_per_char=0.2)
    s3, written3, _ = speak(["abcdefghij", "kl"], synth_per_char=0.5, audio_per_char=0.2, fill_first=False)

    assert s.held_before_start == 1
    assert written[0][0] == written3[0][0] == 5.0
    assert [t for t, _ in written] == [5.0, 6.0]
    # ③ 은 첫 구를 만들기 전에 시작하지만 넣을 소리가 생기는 시각은 같다 - 귀에 닿는 첫 소리가 같다
    assert [t for t, _ in written3] == [5.0, 6.0]


def test_a_single_clause_is_written_at_the_end():
    """구 하나짜리 발화. 다음 구가 없으니 끝에서 넣는다."""
    s, written, _ = speak(["abcdef"], synth_per_char=0.5, audio_per_char=0.2)

    assert s.held_before_start == 1
    assert [t for t, _ in written] == [3.0]
    assert s.started is True


def test_the_estimate_follows_the_measured_pace_not_a_constant():
    """상수가 없다. 기기가 느리면 글자당 시간이 늘고, 그만큼 더 쌓고 시작한다."""
    slow, _, _ = speak(["abcd", "efgh", "ijkl"], synth_per_char=1.0, audio_per_char=0.5)  # 4자 = 4초 걸림, 소리 2초
    fast, _, _ = speak(["abcd", "efgh", "ijkl"], synth_per_char=0.25, audio_per_char=0.5)  # 4자 = 1초 걸림

    assert fast.held_before_start == 1  # 쌓인 2초 ≥ 짐작 1초 → 둘째에서 시작
    assert slow.held_before_start == 2  # 쌓인 2초 < 짐작 4초 → 하나 더. 쌓인 4초 ≥ 4초 → 셋째에서 시작


def test_estimate_is_zero_before_anything_was_measured():
    s = Speaking(lambda c: iter(()), lambda pcm: None, RATE)
    assert s.estimate("anything") == 0.0
    assert s.held_seconds == 0.0


def test_audio_bytes_count_everything_made_including_held_chunks():
    s, written, _ = speak(["ab", "cdefghij", "kl"], synth_per_char=0.5, audio_per_char=0.2)
    assert s.audio_bytes == sum(len(pcm) for _, pcm in written)
    assert s.clauses == 3
