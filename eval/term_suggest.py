#!/usr/bin/env python3
"""term_suggest.py — 발화 확인 화면(D-98) 후보 H2: 잘못 알아들었을 만한 곳에만 밑줄, 용어집 후보 2~3개 (S15P31E111-118).

질문: STT 글에서 용어를 잘못 알아들은 곳을 짚고, 정답을 후보 3개 안에 넣을 수 있나. 그동안 정상 낱말에는 얼마나 잘못 밑줄을 치나.
방법: 들은 글의 구간(어절 앞부분 = 조사 떼기, 다음 어절까지 붙이기)과 용어마다 거리를 잰다. 거리 = 편집 거리 ÷ 긴 쪽 길이 (0~1)
      가장 가까운 용어가 기준값 θ 이하이면 밑줄. 그 구간에서 가까운 용어 3개(θ + CAND_SLACK 안)가 후보. 용어와 똑같으면 밑줄 없음
  syllable  글자 편집 거리 (한글은 음절, 영어는 글자)                         — 기준선
  jamo      자모 편집 거리 (한글을 초성·중성·종성으로 푼다). 영어는 syllable 과 같다
  phone     발음 기반. 한글: 연음·받침 대표음을 적용하고 예사·된·거센소리를 한 기호로, 비슷한 소리끼리 바꾸는 값 0.5
            영어: 유·무성 자음을 한 기호로, 겹글자·끝 묵음 e 정리, 모음끼리 바꾸는 값 0.5 (발음 사전 없이 철자 규칙만)
지표: 밑줄 재현(잘못 알아들은 곳에 밑줄), 정답 1등·3개 안, 거짓 밑줄(정상 낱말 비율, 정상 문장 중 밑줄 뜬 비율), 문장 하나 처리 시간
입력: eval/data/suggest_v0.jsonl (시험 문장), ai/glossary/glossary.yaml + eval/data/suggest_terms_v0.jsonl (용어)
출력: eval/reports/term-suggest-run-<날짜>-<git>.md + .json (측정 원본). 바퀴마다의 결론은 term-suggest-<날짜>.md 에 사람이 적는다

사용:
  python eval/term_suggest.py
  python eval/term_suggest.py --no-extra-terms            # 진짜 용어집이 glossary.yaml 에 들어온 뒤
  python eval/term_suggest.py --thetas 0.2 0.3 --pad 300
의존성: 표준 라이브러리만. glossary.yaml 은 "- 키: 값" 목록 모양만 읽는다 (PyYAML 안 씀)
"""
import argparse, datetime, json, pathlib, platform, random, re, statistics, sys, time

from run_mt_eval import git_sha, pct, sh

HERE = pathlib.Path(__file__).resolve().parent
GLOSSARY = HERE.parent / "ai" / "glossary" / "glossary.yaml"

# ---------------- 기준값 (모두 의견. 근거는 보고서 표) ----------------
THETAS = [0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5]
CAND_SLACK = 0.2        # 후보는 θ + 이만큼 안의 용어만. 너무 먼 용어를 다이얼에 띄우지 않는다
MAX_CANDS = 3           # 다이얼 후보 2~3개 (Jira S15P31E111-118 배경)
CLEAN_FALSE_MAX = 0.10  # 운영점: 정상 문장 10개 중 1개까지만 거짓 밑줄을 참는다
AUTO_STEPS = [0.0, 0.05, 0.1, 0.15]   # 자동 보정 띠 상한 후보 (5절)
AUTO_MARGIN = 0.15      # 자동 보정은 1등이 2등보다 이만큼 이상 가까울 때만
PAD_SIZES = [300, 1000] # 처리 시간: 용어집이 이만큼 커지면. 늘린 용어는 실제 용어 음절을 이어 붙인 가짜라 시간에만 쓴다
TIME_REPEAT = 3

# ---------------- 한글 풀기 ----------------
CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
JONG = ["", *"ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"]

def hangul(s):
    """음절마다 [초성, 중성, 종성]. 한글이 아닌 글자는 [글자]."""
    out = []
    for ch in s:
        c = ord(ch) - 0xAC00
        out.append([CHO[c // 588], JUNG[c % 588 // 28], JONG[c % 28]] if 0 <= c < 11172 else [ch])
    return out

def surf(s):
    """겉모양 비교용: 소문자, 띄어쓰기·하이픈 없앰. 이것이 용어와 같으면 바르게 알아들은 것."""
    return re.sub(r"[\s\-]", "", s.lower())

# ---------------- 방법 1·2: 글자, 자모 ----------------
def key_syllable(s, lang): return list(surf(s))

def key_jamo(s, lang):
    return [j for syl in hangul(surf(s)) for j in syl if j] if lang == "ko" else list(surf(s))

# ---------------- 방법 3: 발음 ----------------
# 연음: 받침이 다음 음절 첫소리 ㅇ 자리로 넘어간다. 겹받침은 뒤 자음만, ㅎ 받침은 소리가 없어진다 (표준 발음법 제12·13·14항)
LINK = {"ㄳ": ("ㄱ", "ㅆ"), "ㄵ": ("ㄴ", "ㅈ"), "ㄶ": ("ㄴ", ""), "ㄺ": ("ㄹ", "ㄱ"), "ㄻ": ("ㄹ", "ㅁ"), "ㄼ": ("ㄹ", "ㅂ"),
        "ㄽ": ("ㄹ", "ㅆ"), "ㄾ": ("ㄹ", "ㅌ"), "ㄿ": ("ㄹ", "ㅍ"), "ㅀ": ("ㄹ", ""), "ㅄ": ("ㅂ", "ㅆ"), "ㅎ": ("", ""), "ㅇ": ("ㅇ", "")}
# 첫소리: 예사·된·거센소리를 한 기호로 (-76 예 무전기→무정낀). ㅇ 은 소리 없음
ONSET = {**dict.fromkeys("ㄱㄲㅋ", "K"), **dict.fromkeys("ㄷㄸㅌ", "T"), **dict.fromkeys("ㅂㅃㅍ", "P"), **dict.fromkeys("ㅈㅉㅊ", "C"),
         **dict.fromkeys("ㅅㅆ", "S"), "ㄴ": "N", "ㄹ": "L", "ㅁ": "M", "ㅎ": "H", "ㅇ": ""}
# 받침 대표음 7개 (제8~11항). 첫소리와 다른 기호(_)
CODA = {**dict.fromkeys("ㄱㄲㅋㄳㄺ", "K_"), **dict.fromkeys("ㄴㄵㄶ", "N_"), **dict.fromkeys("ㄷㅅㅆㅈㅊㅌㅎ", "T_"),
        **dict.fromkeys("ㄹㄼㄽㄾㅀ", "L_"), **dict.fromkeys("ㅁㄻ", "M_"), **dict.fromkeys("ㅂㅍㅄㄿ", "P_"), "ㅇ": "NG_"}

def ko_vowel(cho, jung):
    if jung in "ㅐㅔ": return "E"
    if jung == "ㅖ": return "YE" if cho in "ㅇㄹ" else "E"   # 제5항: 예·례 밖의 ㅖ 는 [ㅔ]로도 소리 낸다
    if jung == "ㅒ": return "YE"
    if jung in "ㅚㅙㅞ": return "WE"
    return jung

def key_phone_ko(s):
    syls = hangul(surf(s)); out = []
    for i, syl in enumerate(syls):
        if len(syl) == 1: out.append(syl[0]); continue
        cho, jung, jong = syl
        nxt = syls[i + 1] if i + 1 < len(syls) else None
        if jong in ("ㄴ", "ㄹ", "ㅁ", "ㅇ") and nxt and len(nxt) == 3 and nxt[0] == "ㅎ":
            nxt[0] = "ㅇ"   # 울림소리 받침 뒤 ㅎ 은 말할 때 거의 안 들린다 (전화→[저놔], 신호→[시노])
        if jong and nxt and len(nxt) == 3 and nxt[0] == "ㅇ":
            jong, move = LINK.get(jong, ("", jong))
            if move: nxt[0] = move
        out += [x for x in (ONSET[cho], ko_vowel(cho, jung), CODA.get(jong, "")) if x]
    return out

EN_DIGRAPH = [("ph", "f"), ("ck", "k"), ("sh", "S"), ("ch", "C"), ("th", "T"), ("qu", "kw"), ("wr", "r"), ("kn", "n"), ("gh", ""), ("x", "ks")]
EN_CLASS = {**dict.fromkeys("bp", "P"), **dict.fromkeys("dtT", "T"), **dict.fromkeys("gkq", "K"), **dict.fromkeys("fv", "F"),
            **dict.fromkeys("sz", "s"), **dict.fromkeys("jC", "C"), "y": "i"}

def key_phone_en(s):
    w = re.sub(r"[^a-z]", "", s.lower())
    for a, b in EN_DIGRAPH: w = w.replace(a, b)
    w = re.sub(r"c(?=[eiy])", "s", w).replace("c", "k")
    if len(w) > 2 and w[-1] == "e" and w[-2] not in "aeiou": w = w[:-1]   # 끝 묵음 e
    out = []
    for ch in w:
        x = EN_CLASS.get(ch, ch)
        if not out or out[-1] != x: out.append(x)   # 겹글자는 하나로
    return out

def key_phone(s, lang): return key_phone_ko(s) if lang == "ko" else key_phone_en(s)

# 바꾸는 값 0.5: 받침 비음끼리·파열음끼리(불파음이라 잘 안 들린다), 자주 헷갈리는 모음, 영어 모음끼리, m·n
NEAR = [("N_", "NG_"), ("N_", "M_"), ("M_", "NG_"), ("K_", "T_"), ("K_", "P_"), ("T_", "P_"),
        ("ㅓ", "ㅗ"), ("ㅗ", "ㅜ"), ("ㅜ", "ㅡ"), ("E", "YE"), ("m", "n"), *((a, b) for a in "aeiou" for b in "aeiou" if a < b)]
SUBS_PHONE = {}   # 기호 → {바꿀 기호: 값}
for _a, _b in NEAR: SUBS_PHONE.setdefault(_a, {})[_b] = SUBS_PHONE.setdefault(_b, {})[_a] = 0.5
INDELS_PHONE = {"H": 0.5}   # 첫소리 ㅎ 은 모음 사이에서 약해진다 (신호수→신오수)
INF = float("inf")

def near_classes(pairs):
    """NEAR 로 이어진 기호를 한 갈래로 묶는다 (거리 하한용)."""
    rep = {}
    def find(x):
        while rep.get(x, x) != x: x = rep[x]
        return x
    for a, b in pairs: rep[find(a)] = find(b)
    return {x: find(x) for p in pairs for x in p}

CLASS_PHONE = near_classes(NEAR)

SLOT, SLOT_BITS = {}, 64   # 기호마다 64비트 칸. 열쇠 하나에 같은 기호가 64번 넘게 나오지 않는다

def unary(key, cls):
    """기호(갈래)의 k 번째 출현을 비트 하나로. 두 값의 AND 의 비트 수 = 기호별 min(개수) 의 합."""
    u, seen = 0, {}
    for x in key:
        x = cls.get(x, x) if cls else x; i = seen.get(x, 0); seen[x] = i + 1
        u |= 1 << (SLOT.setdefault(x, len(SLOT)) * SLOT_BITS + i)
    return u

def lower_bound(n, ac, bc, ae, be, cheap, saving):
    """편집 거리 하한. 짝짓지 못한 자리는 1 이상, 같은 갈래인데 기호가 다른 짝은 0.5 이상, 같은 기호 짝만 0 이다.
    짝은 많아야 갈래 공통 개수(cc), 그중 같은 기호 짝은 많아야 기호 공통 개수(ce) → n − (cc + ce)/2.
    싸게 빼는 기호(ㅎ)는 cheap 개까지 saving 만큼 덜 든다. 갈래가 없는 방법은 cc = ce 라 n − ce 가 된다.
    ac·bc 는 갈래, ae·be 는 기호의 unary() 값."""
    return n - ((ac & bc).bit_count() + (ae & be).bit_count()) / 2 - saving * cheap

def edit(a, b, subs=None, indels=None, limit=INF, band=None):
    """편집 거리. 바꾸는 값·넣고 빼는 값은 표에 없으면 1. 값이 limit 이하이면 정확하고, 넘으면 INF 일 수 있다.
    - 줄의 최솟값은 다음 줄에서 줄지 않으므로 limit 를 넘으면 바로 INF.
    - band: |i − j| ≤ band 인 칸만 채운다. 칸 (i, j) 에는 넣고 빼기를 |i − j| 번 거쳐야 닿으므로,
      넣고 빼는 값이 모두 c 이상이면 band = limit / c 밖의 칸은 limit 를 넘는다."""
    nb = len(b); band = nb if band is None else band
    ins = [indels.get(y, 1.0) for y in b] if indels else [1.0] * nb
    prev = [0.0] + [INF] * nb
    for j in range(1, min(nb, band) + 1): prev[j] = prev[j - 1] + ins[j - 1]
    for i, x in enumerate(a, 1):
        lo, hi = max(1, i - band), min(nb, i + band)
        if lo > hi: return INF
        dx = indels.get(x, 1.0) if indels else 1.0
        near = subs.get(x, {}) if subs else {}
        cur = [INF] * (nb + 1)
        if i <= band: cur[0] = prev[0] + dx
        left = low = cur[lo - 1]
        for j in range(lo, hi + 1):   # min() 호출 대신 비교 (가장 자주 도는 곳)
            v = prev[j] + dx
            w = left + ins[j - 1]
            if w < v: v = w
            y = b[j - 1]
            w = prev[j - 1] + (0.0 if x == y else near.get(y, 1.0))
            if w < v: v = w
            cur[j] = v; left = v
            if v < low: low = v
        if low > limit: return INF
        prev = cur
    return prev[nb]

METHODS = {  # 이름: (보고서 이름, 열쇠, 바꾸는 값, 넣고 빼는 값, 넣고 빼는 값 최소, 기호 갈래) — 뒤 둘은 거리 하한으로 미리 거르는 데 쓴다
    "syllable": ("글자 편집 거리", key_syllable, None, None, 1.0, None),
    "jamo": ("자모 편집 거리", key_jamo, None, None, 1.0, None),
    "phone": ("발음 기반", key_phone, SUBS_PHONE, INDELS_PHONE, 0.5, CLASS_PHONE),
}

# ---------------- 밑줄과 후보 ----------------
WORD = re.compile(r"[^\s.,!?。！？…~\"'“”‘’()]+")

def words(text): return [(m.start(), m.end(), m.group()) for m in WORD.finditer(text)]

def spans(text, lang):
    """후보 구간 (시작, 끝, 글). ko: 어절 앞부분(조사 떼기), 다음 어절 앞부분까지 붙이기. en: 낱말 1~3개 붙이기, 끝 s 떼기."""
    ws = words(text)
    for i, (s0, e0, w0) in enumerate(ws):
        if lang == "ko":
            for n in range(2, len(w0) + 1): yield s0, s0 + n, w0[:n]
            if i + 1 < len(ws):
                s1, _, w1 = ws[i + 1]
                for n in range(1, len(w1) + 1): yield s0, s1 + n, w0 + w1[:n]
        else:
            for n in (1, 2, 3):
                if i + n > len(ws): break
                e, joined = ws[i + n - 1][1], "".join(w for _, _, w in ws[i:i + n])
                yield s0, e, joined
                if len(joined) > 3 and joined.lower().endswith("s"): yield s0, e, joined[:-1]

class Terms:
    """용어 목록 + 방법별 열쇠 길이 색인과 기호 갈래 개수. 거리 하한이 cap 을 넘는 용어는 거리를 재지 않는다."""
    def __init__(self, texts, lang):
        self.items, self.surfs = [], set()
        for t in texts:
            if t and surf(t) not in self.surfs:
                self.surfs.add(surf(t)); self.items.append({"term": t, "surf": surf(t), "keys": {m: f[1](t, lang) for m, f in METHODS.items()}})
        self.by_len = {m: {} for m in METHODS}
        for t in self.items:
            for m, (_, _, _, indels, _, cls) in METHODS.items():
                k = t["keys"][m]
                self.by_len[m].setdefault(len(k), []).append((k, t["term"], unary(k, cls), unary(k, None), sum(x in (indels or ()) for x in k)))
    def __len__(self): return len(self.items)

def nearest(k, terms, method, ratio):
    """열쇠 k 에서 거리 ≤ ratio 인 용어 [(거리, 용어)]. 거리는 반올림 전 값."""
    _, _, subs, indels, min_indel, cls = METHODS[method]
    kc, ke, kh = unary(k, cls), unary(k, None), sum(x in (indels or ()) for x in k)
    out = []
    for L, bucket in terms.by_len[method].items():
        n = max(len(k), L) or 1; lim = ratio * n
        if abs(len(k) - L) * min_indel > lim: continue   # 길이 차이만으로 넘는다
        for tk, term, tc, te, th in bucket:
            if lower_bound(n, kc, tc, ke, te, kh + th, 1 - min_indel) > lim: continue
            d = edit(k, tk, subs, indels, lim, int(lim / (1.0 if kh + th == 0 else min_indel))) / n
            if d <= ratio: out.append((d, term))
    return out

def suggest(text, lang, terms, method, theta):
    """밑줄 목록 [{start, end, heard, cands: [(거리, 용어)]}]. 가까운 구간부터, 바르게 알아들은 용어·앞 밑줄과 겹치지 않게."""
    key = METHODS[method][1]
    cap = min(1.0, theta + CAND_SLACK)
    known, props = [], []
    for s, e, span in spans(text, lang):
        if surf(span) in terms.surfs: known.append((s, e)); continue
        k = key(span, lang)
        # 밑줄 칠 곳(θ 안에 용어가 있는 곳)만 후보를 θ + CAND_SLACK 까지 찾는다. 대부분의 구간은 앞 단계에서 끝난다
        if not any(round(d, 3) <= theta for d, _ in nearest(k, terms, method, theta + 5e-4)): continue
        scored = sorted((round(d, 3), t) for d, t in nearest(k, terms, method, cap))
        props.append((scored[0][0], s - e, s, e, scored[:MAX_CANDS]))
    def blocked(s, e, top):
        """바르게 알아들은 용어 자리와 겹치면 막는다. 단 그 자리를 통째로 품고 1등 후보가 더 긴 용어이면
        막지 않는다 (concrete 는 맞게 들었고 concrete bump → concrete pump)."""
        return any(s < b and a < e and not (s <= a and b <= e and len(surf(top)) > len(surf(text[a:b]))) for a, b in known)
    taken, out = [], []
    for d, _, s, e, cands in sorted(props):
        if blocked(s, e, cands[0][1]) or any(s < b and a < e for a, b in taken): continue
        taken.append((s, e)); out.append({"start": s, "end": e, "heard": text[s:e], "cands": cands})
    return sorted(out, key=lambda u: u["start"])

# ---------------- 채점 ----------------
overlap = lambda a, b: a["start"] < b["end"] and b["start"] < a["end"]

def evaluate(cases, terms, method, theta):
    rows = []
    for c in cases:
        us = suggest(c["heard"], c["lang"], terms[c["lang"]], method, theta)
        errs = []
        for er in c["errors"]:
            s = c["heard"].find(er["heard"]); x = {**er, "start": s, "end": s + len(er["heard"])}
            hit = [u for u in us if overlap(u, x)]
            x.update(detect=bool(hit), top1=any(u["cands"][0][1] == er["term"] for u in hit),
                     top3=any(er["term"] in [t for _, t in u["cands"]] for u in hit))
            errs.append(x)
        false = [u for u in us if not any(overlap(u, x) for x in errs)]
        normal = [{"start": s, "end": e} for s, e, _ in words(c["heard"]) if not any(overlap({"start": s, "end": e}, x) for x in errs)]
        rows.append({"id": c["id"], "lang": c["lang"], "source": c["source"], "heard": c["heard"], "underlines": us, "errors": errs,
                     "false": false, "normal_words": len(normal), "false_words": sum(any(overlap(w, u) for u in false) for w in normal)})
    return rows

def summarize(rows, lang, source=None):
    rs = [r for r in rows if r["lang"] == lang and (source is None or r["source"] == source)]
    errs = [x for r in rs for x in r["errors"]]; clean = [r for r in rs if not r["errors"]]
    us = [u for r in rs for u in r["underlines"]]; nw = sum(r["normal_words"] for r in rs)
    ratio = lambda k, n: {"k": k, "n": n, "rate": round(k / n, 3) if n else None}
    return {"detect": ratio(sum(x["detect"] for x in errs), len(errs)), "top1": ratio(sum(x["top1"] for x in errs), len(errs)),
            "top3": ratio(sum(x["top3"] for x in errs), len(errs)), "false_words": ratio(sum(r["false_words"] for r in rs), nw),
            "clean_false": ratio(sum(bool(r["false"]) for r in clean), len(clean)),
            "cands_mean": round(statistics.mean(len(u["cands"]) for u in us), 2) if us else None}

def operating_point(sweep, lang):
    """정상 문장 거짓 밑줄 ≤ CLEAN_FALSE_MAX 인 θ 가운데 정답 3개 안이 가장 높은 것 (같으면 거짓 밑줄 적은 것, 작은 θ)."""
    ok = [(s["theta"], s["sum"][lang]) for s in sweep if (s["sum"][lang]["clean_false"]["rate"] or 0) <= CLEAN_FALSE_MAX]
    if not ok: return None
    return max(ok, key=lambda t: (t[1]["top3"]["rate"] or 0, -(t[1]["false_words"]["rate"] or 0), -t[0]))[0]

def auto_band(rows, lang):
    """운영점 밑줄 가운데 d1 ≤ 상한 이고 2등과 AUTO_MARGIN 이상 차이 나는 것을 자동으로 바꾼다면."""
    out = []
    for hi in AUTO_STEPS:
        good = wrong = normal = 0
        for r in (r for r in rows if r["lang"] == lang):
            for u in r["underlines"]:
                d1 = u["cands"][0][0]; d2 = u["cands"][1][0] if len(u["cands"]) > 1 else 1.0
                if d1 > hi or d2 - d1 < AUTO_MARGIN: continue
                err = next((x for x in r["errors"] if overlap(u, x)), None)
                if err is None: normal += 1
                elif u["cands"][0][1] == err["term"]: good += 1
                else: wrong += 1
        out.append({"max_d": hi, "good": good, "wrong_term": wrong, "normal_word": normal,
                    "errors": sum(len(r["errors"]) for r in rows if r["lang"] == lang)})
    return out

# ---------------- 처리 시간 ----------------
def pad_terms(terms, lang, n):
    """용어를 n 개로 늘린다. 실제 용어의 음절(영어는 세 글자 토막)을 무작위로 이어 붙인다.
    무작위 글자보다 들은 글과 기호가 많이 겹쳐서 하한으로 덜 걸러진다 → 시간이 더 나쁘게 나온다."""
    rng = random.Random(118); texts = [t["term"] for t in terms.items]; seen = {surf(t) for t in texts}
    pool = sorted({ch for s in seen for ch in s} if lang == "ko" else {s[i:i + 3] for s in seen for i in range(0, len(s), 3)})
    while len(seen) < n:
        t = "".join(rng.choice(pool) for _ in range(rng.randint(2, 5)))
        if surf(t) not in seen: seen.add(surf(t)); texts.append(t)
    return Terms(texts, lang)

def timing(cases, terms, method, theta):
    per = []
    for c in cases:
        ts = []
        for _ in range(TIME_REPEAT):
            t0 = time.perf_counter(); suggest(c["heard"], c["lang"], terms, method, theta); ts.append(time.perf_counter() - t0)
        per.append(statistics.median(ts) * 1000)
    return {"p50": pct(per, 50), "p90": pct(per, 90), "max": round(max(per), 3)}

# ---------------- 입력 ----------------
def read_jsonl(path): return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip() and not l.startswith("#")]

def read_glossary_yaml(path):
    """ai/glossary/glossary.yaml 의 "- ko: 무전기 / en: radio" 목록. 주석은 버린다."""
    items, cur = [], None
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        s = line.split("#", 1)[0].rstrip()
        if not s.strip(): continue
        if s.lstrip().startswith("- "): cur = {}; items.append(cur); s = s.lstrip()[2:]
        k, _, v = s.strip().partition(":")
        if cur is not None and v.strip(): cur[k.strip()] = v.strip().strip("'\"")
    return items

def main():
    ap = argparse.ArgumentParser(description="의심 낱말 밑줄과 용어 후보 (D-98 H2)")
    ap.add_argument("--data", default=str(HERE / "data" / "suggest_v0.jsonl"))
    ap.add_argument("--glossary", default=str(GLOSSARY))
    ap.add_argument("--extra-terms", default=str(HERE / "data" / "suggest_terms_v0.jsonl"))
    ap.add_argument("--no-extra-terms", action="store_true", help="glossary.yaml 만 쓴다")
    ap.add_argument("--thetas", type=float, nargs="+", default=THETAS, help="밑줄 기준값 θ")
    ap.add_argument("--pad", type=int, nargs="*", default=PAD_SIZES, help="처리 시간을 잴 용어 수")
    ap.add_argument("--out", default=str(HERE / "reports"))
    a = ap.parse_args()

    cases = read_jsonl(a.data)
    for c in cases:
        for er in c["errors"]:
            if er["heard"] not in c["heard"]: sys.exit(f"{c['id']}: '{er['heard']}' 가 heard 에 없다")
    items = [{**i, "source": "ai/glossary/glossary.yaml"} for i in read_glossary_yaml(a.glossary)]
    if not a.no_extra_terms: items += read_jsonl(a.extra_terms)
    langs = sorted({c["lang"] for c in cases}, key=["ko", "en"].index)
    terms = {L: Terms([i.get(L) for i in items], L) for L in langs}
    for c in cases:
        for er in c["errors"]:
            if er["term"] not in [t["term"] for t in terms[c["lang"]].items]: sys.exit(f"{c['id']}: 용어 '{er['term']}' 가 용어집에 없다")

    sweep = []
    for m in METHODS:
        for th in a.thetas:
            rows = evaluate(cases, terms, m, th)
            sweep.append({"method": m, "theta": th, "sum": {L: summarize(rows, L) for L in langs}, "rows": rows})
    op = {m: {L: operating_point([s for s in sweep if s["method"] == m], L) for L in langs} for m in METHODS}
    at = lambda m, L: next((s for s in sweep if s["method"] == m and s["theta"] == op[m][L]), None)
    best = max(METHODS, key=lambda m: (statistics.mean((at(m, L)["sum"][L]["top3"]["rate"] or 0) if at(m, L) else 0 for L in langs),
                                       -statistics.mean((at(m, L)["sum"][L]["false_words"]["rate"] or 0) if at(m, L) else 1 for L in langs)))

    observed = {m: {L: summarize(at(m, L)["rows"], L, "관측") if at(m, L) else None for L in langs} for m in METHODS}
    types = {}
    for L in langs:
        if not at(best, L): continue
        for r in (r for r in at(best, L)["rows"] if r["lang"] == L):
            for x in r["errors"]:
                t = types.setdefault(x["type"], {"n": 0, "top3": 0, "ids": []}); t["n"] += 1; t["top3"] += x["top3"]
                if not x["top3"]: t["ids"].append(r["id"])
    autos = {m: {L: auto_band(at(m, L)["rows"], L) if at(m, L) else None for L in langs} for m in METHODS}
    sizes = {L: [len(terms[L])] + [n for n in a.pad if n > len(terms[L])] for L in langs}
    times = {m: {L: {n: timing([c for c in cases if c["lang"] == L], terms[L] if n == len(terms[L]) else pad_terms(terms[L], L, n),
                               m, op[m][L] or a.thetas[0]) for n in sizes[L]} for L in langs} for m in METHODS}

    now = datetime.datetime.now()
    env = {"git": git_sha(), "branch": sh("git rev-parse --abbrev-ref HEAD"), "host": platform.node(), "python": platform.python_version(),
           "cpu": sh("grep -m1 'model name' /proc/cpuinfo").split(":", 1)[-1].strip() or platform.processor()}
    stamp = f"{now:%Y%m%d-%H%M}-{env['git']}"
    inputs = {"data": pathlib.Path(a.data).name, "glossary": a.glossary, "extra_terms": None if a.no_extra_terms else pathlib.Path(a.extra_terms).name,
              "terms": {L: len(terms[L]) for L in langs}, "thetas": a.thetas, "cand_slack": CAND_SLACK, "max_cands": MAX_CANDS,
              "clean_false_max": CLEAN_FALSE_MAX, "auto_margin": AUTO_MARGIN, "time_repeat": TIME_REPEAT}
    result = {"stamp": stamp, "time": now.isoformat(timespec="seconds"), "env": env, "inputs": inputs, "best": best, "operating": op,
              "sweep": [{k: v for k, v in s.items() if k != "rows"} for s in sweep], "observed": observed, "types": types,
              "auto_band": autos, "timing_ms": times,
              "rows": {m: {L: [r for r in at(m, L)["rows"] if r["lang"] == L] if at(m, L) else None for L in langs} for m in METHODS}}
    outdir = pathlib.Path(a.out); outdir.mkdir(parents=True, exist_ok=True)
    (outdir / f"term-suggest-run-{stamp}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- 마크다운 보고서 ----
    name = lambda m: METHODS[m][0]
    fr = lambda r: f"{r['k']}/{r['n']} ({r['rate'] * 100:.0f}%)" if r["n"] else "—"
    n_err = {L: sum(len(c["errors"]) for c in cases if c["lang"] == L) for L in langs}
    n_obs = {L: sum(len(c["errors"]) for c in cases if c["lang"] == L and c["source"] == "관측") for L in langs}
    n_clean = {L: sum(1 for c in cases if c["lang"] == L and not c["errors"]) for L in langs}
    md = [f"# 의심 낱말 밑줄과 용어 후보 — {stamp}", "",
          "| 항목 | 값 |", "|---|---|",
          f"| 일시 | {result['time']} |", f"| 커밋 / 브랜치 | `{env['git']}` / {env['branch']} |",
          f"| 시험 세트 | `{inputs['data']}` — " + " · ".join(f"{L}: 오인식 {n_err[L]}곳(관측 {n_obs[L]}), 정상 문장 {n_clean[L]}" for L in langs) + " |",
          f"| 용어 | `ai/glossary/glossary.yaml`" + ("" if a.no_extra_terms else f" + `{inputs['extra_terms']}`") + " — "
          + " · ".join(f"{L} {len(terms[L])}개" for L in langs) + " |",
          f"| 기계 | {env['host']} · {env['cpu']} · Python {env['python']} |",
          f"| 생성 | `eval/term_suggest.py` |", "",
          "## 운영점 요약", "",
          f"운영점 = 정상 문장 중 거짓 밑줄이 뜬 비율 ≤ {CLEAN_FALSE_MAX * 100:.0f}% 인 θ 가운데 「정답 3개 안」이 가장 높은 것. "
          f"후보는 θ + {CAND_SLACK:g} 안의 용어 최대 {MAX_CANDS}개.", "",
          "| 언어 | 방법 | θ | 밑줄 재현 | 정답 1등 | 정답 3개 안 | 거짓 밑줄 (정상 낱말) | 거짓 밑줄 (정상 문장) | 후보 평균 | 처리 p50 / p90 ms |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for L in langs:
        for m in METHODS:
            s = at(m, L)
            if not s: md.append(f"| {L} | {name(m)} | 없음 | | | | | | | |"); continue
            S, T = s["sum"][L], times[m][L][len(terms[L])]
            md.append(f"| {L} | {name(m)}{' ★' if m == best else ''} | {op[m][L]:g} | {fr(S['detect'])} | {fr(S['top1'])} | {fr(S['top3'])} | "
                      f"{fr(S['false_words'])} | {fr(S['clean_false'])} | {S['cands_mean'] or '—'} | {T['p50']:.2f} / {T['p90']:.2f} |")
    md += ["", f"★ 두 언어 평균 「정답 3개 안」이 가장 높은 방법: **{name(best)}** (`{best}`)", "",
           "## 1. 기준값 θ 바꿔 보기", ""]
    for L in langs:
        md += [f"### {L}", "", "| 방법 | θ | 밑줄 재현 | 정답 1등 | 정답 3개 안 | 거짓 밑줄 (정상 낱말) | 거짓 밑줄 (정상 문장) | 후보 평균 |",
               "|---|---|---|---|---|---|---|---|"]
        for s in sweep:
            S = s["sum"][L]; mark = " ◀" if op[s["method"]][L] == s["theta"] else ""
            md.append(f"| {name(s['method'])} | {s['theta']:g}{mark} | {fr(S['detect'])} | {fr(S['top1'])} | {fr(S['top3'])} | "
                      f"{fr(S['false_words'])} | {fr(S['clean_false'])} | {S['cands_mean'] or '—'} |")
        md.append("")
    md += ["◀ 운영점", "", "## 2. 관측 오인식만 (낱말이 Jira S15P31E111-76 실측 예)", "",
           "| 방법 | " + " | ".join(f"{L} 정답 3개 안" for L in langs) + " |", "|---" * (len(langs) + 1) + "|"]
    for m in METHODS:
        md.append(f"| {name(m)} | " + " | ".join(fr(observed[m][L]["top3"]) if observed[m][L] else "—" for L in langs) + " |")
    md += ["", f"## 3. 오류 갈래별 ({name(best)}, 운영점)", "", "| 갈래 | 정답 3개 안 | 놓친 문장 |", "|---|---|---|"]
    for t, v in sorted(types.items(), key=lambda kv: -kv[1]["n"]):
        md.append(f"| {t} | {v['top3']}/{v['n']} | {', '.join(v['ids']) or '—'} |")
    md += ["", "## 4. 처리 시간 (문장 하나, ms, p50 / p90 / 최대)", "",
           f"이 노트북에서 순수 Python. 문장마다 {TIME_REPEAT}번 재서 가운뎃값. 용어를 늘린 열은 실제 용어의 음절(영어는 세 글자 토막)을 무작위로 이어 붙인 가짜 용어를 더한 것이라 시간만 본다. Pi 5 는 안 쟀다.", ""]
    for L in langs:
        md += [f"| {L} · 방법 | " + " | ".join(f"용어 {n}개" for n in sizes[L]) + " |", "|---" * (len(sizes[L]) + 1) + "|"]
        for m in METHODS:
            md.append(f"| {name(m)} (θ {op[m][L] or a.thetas[0]:g}) | " + " | ".join(
                f"{times[m][L][n]['p50']:.2f} / {times[m][L][n]['p90']:.2f} / {times[m][L][n]['max']:.2f}" for n in sizes[L]) + " |")
        md.append("")
    md += ["## 5. 자동 보정(-76)과 후보 제시(-118) 나누기", "",
           f"같은 거리 함수 하나를 두고 거리 띠로 나눈다는 제안(의견)의 근거 표. 운영점 밑줄 가운데 1등 거리 ≤ 상한 이고 2등과 {AUTO_MARGIN:g} 이상 차이 나는 것을 "
           "사람에게 묻지 않고 바꾼다면 몇 곳이 맞게·틀리게 바뀌나.", ""]
    for L in langs:
        md += [f"| {L} · 방법 | 1등 거리 상한 | 맞게 바꿈 | 다른 용어로 바꿈 | 정상 낱말을 바꿈 |", "|---|---|---|---|---|"]
        for m in METHODS:
            for b in autos[m][L] or []:
                md.append(f"| {name(m)} | {b['max_d']:g} | {b['good']}/{b['errors']} | {b['wrong_term']} | {b['normal_word']} |")
        md.append("")
    safe = {L: max((b["max_d"] for b in autos[best][L] or [] if b["wrong_term"] + b["normal_word"] == 0), default=None) for L in langs}
    md += [f"이 세트에서 틀린 자동 보정이 0 인 가장 큰 상한 ({name(best)}): " + " · ".join(f"{L} {safe[L]}" for L in langs)
           + f" (시험한 상한은 {max(AUTO_STEPS):g} 까지). 정상 문장이 " + " · ".join(f"{L} {n_clean[L]}개" for L in langs) + "뿐이라 0 은 「안 보였다」는 뜻이다.", ""]
    md += ["- 자동 보정이 틀리면 말한 사람이 모르는 채 틀린 용어가 번역된다. 「정상 낱말을 바꿈」은 -76 완료 조건의 「정상 단어를 용어로 잘못 바꾼 건수」와 같은 것이다.",
           "- 밑줄이 틀리면 말한 사람이 무시하면 된다. 대가는 화면을 한 번 보는 시간이다. 후보를 골라 고치면 다시 번역해서 첫 음성이 늦어진다 (MR !40, 시간 모델 4절).", "",
           f"## 6. 문장별 ({name(best)}, 운영점)", "",
           "| id | 출처 | 들은 글 | 밑줄 → 후보 (거리) | 결과 |", "|---|---|---|---|---|"]
    for L in langs:
        for r in (at(best, L)["rows"] if at(best, L) else []):
            if r["lang"] != L: continue
            ul = "<br>".join(f"**{u['heard']}** → " + ", ".join(f"{t} ({d:g})" for d, t in u["cands"]) for u in r["underlines"]) or "—"
            res = [("✓1" if x["top1"] else "✓3" if x["top3"] else "△ 밑줄만" if x["detect"] else "✗ 놓침") + f" {x['heard']}→{x['term']}" for x in r["errors"]]
            res += [f"✗ 거짓 밑줄 {u['heard']}" for u in r["false"]]
            md.append(f"| {r['id']} | {r['source']} | {r['heard']} | {ul} | {'<br>'.join(res) or '✓ 밑줄 없음'} |")
    md += ["", "## 이 보고서로 말할 수 없는 것", "",
           "- 합성 오인식은 사람이 지어낸 것이다. 발음 방법이 묶는 소리 갈래와 같은 생각으로 지어서 발음 방법에 유리하다. 2절(관측만)을 따로 본다.",
           f"- 관측 오인식은 " + " · ".join(f"{L} {n_obs[L]}곳" for L in langs) + "뿐이다. 낱말만 실측이고 앞뒤 문장은 합성이다.",
           "- 용어집 보충(`suggest_terms_v0.jsonl`)은 임시다. 진짜 용어집이 수백 개가 되면 비슷한 용어가 늘어 거짓 밑줄과 후보 순서가 바뀐다.",
           "- 영어 발음 방법은 발음 사전 없이 철자 규칙만 쓴다.",
           "- 처리 시간은 노트북 값이다. Pi 5 에서는 `python3 eval/term_suggest.py` 를 그대로 돌려 다시 잰다 (표준 라이브러리만)."]
    md_path = outdir / f"term-suggest-run-{stamp}.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"→ {md_path}\n→ {outdir / ('term-suggest-run-' + stamp + '.json')}", file=sys.stderr)
    print(json.dumps({"best": best, "operating": op}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    sys.exit(main())
