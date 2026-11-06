# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# match_rec.py: USB 출력 녹음(싱크 모니터)과 TTS WAV 를 조각별로 맞댄다. 2026-10-29 Pi 3 단독 데모, 유선
#   python3 match_rec.py
# 녹음 머리글은 닫히지 않았다(길이 0, 18:00 전원 끊김). 44바이트 뒤를 44.1kHz 모노 s16 로 읽는다.
# TTS WAV 를 250ms 조각으로 잘라 녹음 안에서 앞 조각 다음부터 차례로 찾는다.
#   상관   조각마다 정규화 상관 최댓값. 1 에 가까우면 그 조각 소리가 그대로 나갔다
#   끼인 무음  (조각 위치 차 - 조각 길이) 합. pw-cat 이 다음 구를 기다리며 굶은 시간
#   빠진 10ms 칸  TTS 는 소리(-40dB 위)인데 녹음은 -60dB 아래인 10ms 칸 (맞춘 자리 기준)
#   첫 소리  첫 조각 앞 0.2초가 무음인지, TTS 첫 유성 30ms 가 녹음에 같은 크기로 있는지
import re
import wave
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

HERE = Path(__file__).resolve().parent
SR = 44100
REC_START = "17:29:33.916"  # 녹음 창 date 출력. pw-record 는 이 직후에 떴다
CHUNK = int(0.25 * SR)
HOP = int(0.01 * SR)


def sec(hms):
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-9)


rec = np.frombuffer((HERE / "pi" / "wired-mon-head.wav").read_bytes()[44:], np.int16).astype(np.float32) / 32768
wavs = {}
for f in (HERE / "pi" / "out").glob("ssafy-04-*-1-en.wav"):
    w = wave.open(str(f))
    wavs[int(f.name.split("-")[2])] = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768

# 듣는 쪽 로그: 받은 시각과 첫 소리 준비 시간 → 녹음 안에서 찾기 시작할 자리
log = (HERE / "pi" / "ssafy-03-play2.log").read_text(errors="replace").splitlines()
recv, first = {}, {}
turn = None
for line in log:
    m = re.match(r"(\d\d:\d\d:\d\d\.\d+) 발언권: grant ssafy-04 .* 발언 (\d+) ", line)
    if m:
        turn = int(m.group(2))
    m = re.match(r"(\d\d:\d\d:\d\d\.\d+) \[ssafy-04\]", line)
    if m and turn:
        recv[turn] = sec(m.group(1))
    m = re.search(r"첫 소리 준비 ([\d.]+)s .*ssafy-04-(\d+)-1-en\.wav", line)
    if m:
        first[int(m.group(2))] = float(m.group(1))


def find(x, lo, hi):
    """rec[lo:hi] 안에서 x 와 정규화 상관이 가장 큰 자리. (자리, 상관)"""
    seg = rec[lo:hi + len(x)]
    num = fftconvolve(seg, x[::-1], mode="valid")
    c2 = np.concatenate(([0.0], np.cumsum(seg.astype(np.float64) ** 2)))
    energy = c2[len(x):] - c2[:-len(x)]
    ref = np.sum(x ** 2)
    ncc = num / (np.sqrt(np.maximum(energy, 1e-12) * ref))
    ncc[energy < 1e-3 * ref] = 0  # 녹음이 0 인 자리는 분모가 0 이라 최댓값으로 잡힌다 (첫 실행에서 실제로 그랬다)
    i = int(np.argmax(ncc))
    return lo + i, float(ncc[i])


rows = []
t0 = sec(REC_START)
prev_end = 0
for t in sorted(wavs):
    if t < 5:
        continue  # 발언 4 는 녹음 전(17:12)
    x = wavs[t]
    est = int((recv[t] + first[t] - t0) * SR)
    lo = max(prev_end, est - 2 * SR)
    pos, corrs, gaps, missing, voiced_frames = None, [], [], 0, 0
    start_pos = None
    cursor = lo
    gains, gap_at = [], []
    for c in range(0, len(x), CHUNK):
        piece = x[c:c + CHUNK]
        if len(piece) < HOP * 5:
            break
        if db(piece) < -50:  # 조용한 조각은 위치를 못 잡는다. 앞 위치에서 길이만큼 민다
            if pos is not None:
                pos += len(piece)
            continue
        hi = cursor + (8 * SR if pos is None else 4 * SR)
        p, r = find(piece, cursor if pos is None else pos - int(0.02 * SR), hi)
        if pos is not None:
            gaps.append((p - pos) / SR * 1000)
            if gaps[-1] > 50:
                gap_at.append((round(c / SR, 2), int(gaps[-1])))
        else:
            start_pos = p - c  # TTS 0 초가 녹음의 어디인가
        corrs.append(r)
        # 빠진 10ms 칸
        gains.append(np.dot(rec[p:p + len(piece)], piece) / (np.dot(piece, piece) + 1e-12))  # 녹음/TTS 크기 비
        for k in range(0, len(piece) - HOP + 1, HOP):
            if db(piece[k:k + HOP]) > -40:
                voiced_frames += 1
                if db(rec[p + k:p + k + HOP]) < -60:
                    missing += 1
        pos = p + len(piece)
        cursor = pos
    prev_end = pos
    # 첫 소리: TTS 첫 유성 칸
    fv = next(k for k in range(0, len(x) - HOP, HOP) if db(x[k:k + HOP]) > db(x) - 20)
    lead = rec[start_pos - int(0.2 * SR):start_pos]
    head_tts = db(x[fv:fv + 3 * HOP])
    head_rec = db(rec[start_pos + fv:start_pos + fv + 3 * HOP])
    gain_db = 20 * np.log10(abs(float(np.median(gains))) + 1e-9)
    rows.append(dict(
        turn=t, start=round(t0 + start_pos / SR - recv[t], 2), tts_len=round(len(x) / SR, 2),
        span=round((pos - start_pos) / SR, 2), inserted_ms=int(sum(gaps)),
        gap_at=gap_at, corr_min=round(min(corrs), 3), corr_med=round(float(np.median(corrs)), 3),
        missing=f"{missing}/{voiced_frames}", lead_db=round(db(lead), 1), head_tts_db=round(head_tts, 1),
        head_rec_db=round(head_rec, 1), gain_db=round(gain_db, 1),
    ))

for r in rows:
    print(r)
