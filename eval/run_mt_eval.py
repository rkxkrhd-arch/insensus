#!/usr/bin/env python3
"""run_mt_eval.py — MT 평가 하네스 (텍스트 문장 기준). 버전마다 보고서를 git 에 남긴다.

대상: litert-lm serve 의 OpenAI 호환 API (/v1/chat/completions, 기본 http://127.0.0.1:9379)
      → 모델 래퍼(IF-A02) 구현과 무관하게 지금 돌릴 수 있다. 래퍼가 나오면 --backend wrapper 를 추가한다.
지표: chrF(문자 n-gram F2, sacrebleu 있으면 그 값 우선), TTFT·완료 시간 p50/p90, 출력 tok/s,
      형식 위반(F-02-R4: 머리말·JSON·따옴표·원문 반복·빈 출력) 건수
출력: eval/reports/mt-<날짜>-<git>.md + .json, eval/reports/README.md 추이 표에 한 줄 추가

사용:
  python eval/run_mt_eval.py                                  # 기본 데이터·프롬프트, 서버 127.0.0.1:9379
  python eval/run_mt_eval.py --server http://192.168.30.94:9379 --label pi-03
  python eval/run_mt_eval.py --dry-run                        # 모델 없이 파이프라인만 (CI 용, 추이 표에 안 넣음)
  python eval/run_mt_eval.py --data eval/data/mt_v0.jsonl --prompt eval/prompts/mt_v1.txt --runs 1 --limit 5
노트북에서 Pi 모델 쓰기:  ssh -L 9379:127.0.0.1:9379 ssafy-03@<ip>   뒤에 기본값 그대로
의존성: 표준 라이브러리만. (선택) pip install sacrebleu
"""
import argparse, datetime, json, os, pathlib, platform, re, statistics, subprocess, sys, time, urllib.request, urllib.error

HERE = pathlib.Path(__file__).resolve().parent
LANG_NAME = {"ko": "Korean", "en": "English", "ja": "Japanese", "zh": "Chinese"}

# ---------------- chrF (sacrebleu 없을 때 대체: char n-gram 1..6, beta=2, 공백 제외) ----------------
def chrf_simple(hyp, ref, n_max=6, beta=2.0):
    def grams(s, n):
        s = re.sub(r"\s+", "", s); d = {}
        for i in range(len(s) - n + 1):
            g = s[i:i+n]; d[g] = d.get(g, 0) + 1
        return d
    precs, recs = [], []
    for n in range(1, n_max + 1):
        h, r = grams(hyp, n), grams(ref, n)
        if not h or not r:
            precs.append(0.0); recs.append(0.0); continue
        common = sum(min(c, r.get(g, 0)) for g, c in h.items())
        precs.append(common / max(1, sum(h.values()))); recs.append(common / max(1, sum(r.values())))
    p, r = sum(precs) / n_max, sum(recs) / n_max
    if p + r == 0: return 0.0
    b2 = beta * beta
    return 100.0 * (1 + b2) * p * r / (b2 * p + r)

def chrf(hyp, ref):
    try:
        from sacrebleu.metrics import CHRF
        return CHRF().sentence_score(hyp, [ref]).score, "sacrebleu"
    except Exception:
        return chrf_simple(hyp, ref), "simple"

# ---------------- 형식 위반 검사 (F-02-R4, R11) ----------------
def violations(hyp, src):
    v = []
    h = hyp.strip()
    if not h: v.append("empty"); return v
    if h[0] in "{[" or h.startswith("```"): v.append("json/markdown")
    if h[0] in "\"'“‘" and h[-1] in "\"'”’": v.append("quoted")
    if re.match(r"^(translation|번역|output|answer|sure|here)\s*[:：]", h, re.I) or re.match(r"^(sure|here is|here's)", h, re.I): v.append("preamble")
    if h.strip(".。!?") == src.strip(".。!?"): v.append("echo")
    if len(h) > 3 * max(1, len(src)): v.append("too_long")
    if "\n" in h and len(h.splitlines()) > 2: v.append("multiline")
    return v

# ---------------- 번역 호출 ----------------
def build_prompt(template, item):
    gl = ""
    if item.get("glossary"):
        gl = "\n" + "\n".join(f"- {g['src']} → {g['tgt']}" for g in item["glossary"])
    return (template.replace("{src_lang}", LANG_NAME.get(item["src_lang"], item["src_lang"]))
                    .replace("{tgt_lang}", LANG_NAME.get(item["tgt_lang"], item["tgt_lang"]))
                    .replace("{glossary}", gl).replace("{text}", item["src"]))

def translate_http(server, model, prompt, timeout=120):
    """OpenAI chat.completions 스트리밍. 반환: (text, ttft_s, total_s, n_chunks)"""
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "stream": True}).encode()
    req = urllib.request.Request(f"{server}/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
    t0 = time.perf_counter(); ttft = None; out = []; n = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"): continue
                data = line[5:].strip()
                if data == "[DONE]": break
                try: j = json.loads(data)
                except json.JSONDecodeError: continue
                delta = (j.get("choices") or [{}])[0].get("delta", {}).get("content")
                if delta:
                    if ttft is None: ttft = time.perf_counter() - t0
                    out.append(delta); n += 1
    except urllib.error.HTTPError as e:
        if e.code in (400, 404, 422):   # 스트리밍 미지원이면 비스트리밍 재시도
            body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}]}).encode()
            req = urllib.request.Request(f"{server}/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                j = json.load(r); txt = j["choices"][0]["message"]["content"]
                t = time.perf_counter() - t0
                return txt, t, t, 1
        raise
    total = time.perf_counter() - t0
    return "".join(out), ttft if ttft is not None else total, total, n

def translate_dry(item):
    time.sleep(0.01)
    return item["ref"], 0.05, 0.1, 3

# ---------------- 환경 기록 ----------------
def sh(cmd):
    try: return subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL, timeout=10).decode().strip()
    except Exception: return ""
def git_sha():
    return os.environ.get("CI_COMMIT_SHORT_SHA") or sh("git rev-parse --short HEAD") or "nogit"
def env_info(server):
    info = {"host": platform.node(), "os": platform.platform(), "python": platform.python_version(), "server": server,
            "git": git_sha(), "branch": os.environ.get("CI_COMMIT_REF_NAME") or sh("git rev-parse --abbrev-ref HEAD")}
    if sh("command -v vcgencmd"):
        info["temp"] = sh("vcgencmd measure_temp"); info["throttled"] = sh("vcgencmd get_throttled")
    return info
def pct(xs, p):
    if not xs: return None
    xs = sorted(xs); k = (len(xs) - 1) * p / 100; f = int(k); c = min(f + 1, len(xs) - 1)
    return round(xs[f] + (xs[c] - xs[f]) * (k - f), 3)

# ---------------- main ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "data" / "mt_v0.jsonl"))
    ap.add_argument("--prompt", default=str(HERE / "prompts" / "mt_v1.txt"))
    ap.add_argument("--server", default=os.environ.get("E111_LLM", "http://127.0.0.1:9379"))
    ap.add_argument("--model", default="gemma4-e2b")
    ap.add_argument("--runs", type=int, default=1, help="문장당 반복 (지연 분산 보려면 3)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--label", default="", help="어디서 돌렸는지 (pi-03, laptop, ci)")
    ap.add_argument("--out", default=str(HERE / "reports"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    items = [json.loads(l) for l in open(a.data, encoding="utf-8") if l.strip() and not l.startswith("#")]
    if a.limit: items = items[:a.limit]
    template = open(a.prompt, encoding="utf-8").read()
    prompt_id = pathlib.Path(a.prompt).stem
    outdir = pathlib.Path(a.out); outdir.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now()
    env = env_info("dry-run" if a.dry_run else a.server); env["label"] = a.label or ("dry" if a.dry_run else "")
    stamp = f"{now:%Y%m%d-%H%M}-{env['git']}" + ("-dry" if a.dry_run else "")
    print(f"[{stamp}] {len(items)}문장 × {a.runs}회, prompt={prompt_id}, server={env['server']}", file=sys.stderr)

    rows = []; metric_src = "simple"
    for it in items:
        prompt = build_prompt(template, it)
        for run in range(a.runs):
            try:
                if a.dry_run: hyp, ttft, total, n = translate_dry(it)
                else: hyp, ttft, total, n = translate_http(a.server, a.model, prompt)
                err = ""
            except Exception as e:
                hyp, ttft, total, n, err = "", None, None, 0, f"{type(e).__name__}: {e}"
            score, metric_src = chrf(hyp.strip(), it["ref"]) if hyp else (0.0, metric_src)
            v = violations(hyp, it["src"]) if not err else ["error"]
            out_chars = len(hyp.strip())
            rows.append({"id": it["id"], "dir": f"{it['src_lang']}→{it['tgt_lang']}", "run": run, "src": it["src"], "ref": it["ref"],
                         "hyp": hyp.strip(), "chrf": round(score, 1), "ttft_s": None if ttft is None else round(ttft, 3),
                         "total_s": None if total is None else round(total, 3),
                         "out_cps": None if not total else round(out_chars / total, 1), "chunks": n, "violations": v, "error": err})
            print(f"  {it['id']} chrF={score:5.1f} ttft={ttft} total={total} {' '.join(v)} {err}", file=sys.stderr)

    # ---- 집계 ----
    dirs = sorted({r["dir"] for r in rows}); summary = {}
    for d in dirs + ["all"]:
        rs = [r for r in rows if d == "all" or r["dir"] == d]
        ok = [r for r in rs if not r["error"]]
        summary[d] = {"n": len(rs), "errors": len(rs) - len(ok),
                      "chrf_mean": round(statistics.mean([r["chrf"] for r in ok]), 1) if ok else None,
                      "chrf_min": min([r["chrf"] for r in ok], default=None),
                      "ttft_p50": pct([r["ttft_s"] for r in ok if r["ttft_s"] is not None], 50),
                      "ttft_p90": pct([r["ttft_s"] for r in ok if r["ttft_s"] is not None], 90),
                      "total_p50": pct([r["total_s"] for r in ok if r["total_s"] is not None], 50),
                      "total_p90": pct([r["total_s"] for r in ok if r["total_s"] is not None], 90),
                      "total_max": max([r["total_s"] for r in ok if r["total_s"] is not None], default=None),
                      "out_cps_mean": round(statistics.mean([r["out_cps"] for r in ok if r["out_cps"]]), 1) if any(r["out_cps"] for r in ok) else None,
                      "violations": sum(1 for r in ok if r["violations"])}
    result = {"stamp": stamp, "time": now.isoformat(timespec="seconds"), "env": env, "model": a.model, "prompt": prompt_id,
              "data": pathlib.Path(a.data).name, "runs": a.runs, "metric": metric_src, "dry_run": a.dry_run,
              "summary": summary, "rows": rows}
    (outdir / f"mt-{stamp}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- 마크다운 보고서 ----
    S = summary["all"]
    md = [f"# MT 평가 보고서 — {stamp}", "",
          "| 항목 | 값 |", "|---|---|",
          f"| 일시 | {result['time']} |", f"| 커밋 / 브랜치 | `{env['git']}` / {env.get('branch','')} |",
          f"| 실행 위치 | {env['label'] or env['host']} ({env['os']}) |", f"| 서버 / 모델 | {env['server']} / {a.model} |",
          f"| 프롬프트 | `{prompt_id}` |", f"| 데이터 | `{result['data']}` ({len(items)}문장 × {a.runs}회) |",
          f"| chrF 계산 | {metric_src} |"]
    if "temp" in env: md.append(f"| Pi 온도 / throttled | {env['temp']} / {env['throttled']} |")
    if a.dry_run: md.append("| **DRY RUN** | 모델 없이 파이프라인 검증. 수치 의미 없음 |")
    md += ["", "## 요약", "", "| 방향 | n | 오류 | chrF 평균 | chrF 최저 | TTFT p50/p90 (s) | 완료 p50/p90/max (s) | 출력 chars/s | 형식 위반 |", "|---|---|---|---|---|---|---|---|---|"]
    for d in dirs + ["all"]:
        s = summary[d]
        md.append(f"| {d} | {s['n']} | {s['errors']} | {s['chrf_mean']} | {s['chrf_min']} | {s['ttft_p50']}/{s['ttft_p90']} | {s['total_p50']}/{s['total_p90']}/{s['total_max']} | {s['out_cps_mean']} | {s['violations']} |")
    md += ["", "목표(SRS): 번역 경로 말 끝→첫 음성 P50 ≤ 2.0초(N-02-R2, 이 표의 TTFT·완료는 그중 MT 구간), 형식 위반 0건(F-02-AC4), 128토큰 초과 시 TTFT 급증 주의(ai-spec §9)", "",
           "## 문장별", "", "| id | 방향 | chrF | TTFT | 완료 | 위반 | 원문 | 참조 | 출력 |", "|---|---|---|---|---|---|---|---|---|"]
    esc = lambda s: (s or "").replace("|", "\\|").replace("\n", " ")
    for r in rows:
        md.append(f"| {r['id']}{'' if a.runs==1 else '/'+str(r['run'])} | {r['dir']} | {r['chrf']} | {r['ttft_s']} | {r['total_s']} | {' '.join(r['violations'])}{' '+esc(r['error']) if r['error'] else ''} | {esc(r['src'])} | {esc(r['ref'])} | {esc(r['hyp'])} |")
    md_path = outdir / f"mt-{stamp}.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    # ---- 추이 표 (dry-run 은 제외) ----
    trend = outdir / "README.md"
    if not trend.exists():
        trend.write_text("# MT 평가 추이\n\n버전(커밋)마다 한 줄. 생성: `eval/run_mt_eval.py`. 보고서 파일은 같은 폴더.\n\n"
                         "| 일시 | 커밋 | 위치 | 프롬프트 | 데이터 | ko→en chrF | en→ko chrF | TTFT p50 | 완료 p50 | 위반 | 보고서 |\n|---|---|---|---|---|---|---|---|---|---|---|\n", encoding="utf-8")
    if not a.dry_run:
        g = lambda d, k: summary.get(d, {}).get(k, "-")
        with open(trend, "a", encoding="utf-8") as f:
            f.write(f"| {now:%Y-%m-%d %H:%M} | `{env['git']}` | {env['label'] or env['host']} | {prompt_id} | {result['data']} | {g('ko→en','chrf_mean')} | {g('en→ko','chrf_mean')} | {S['ttft_p50']} | {S['total_p50']} | {S['violations']} | [{md_path.name}]({md_path.name}) |\n")
    print(f"→ {md_path}\n→ {outdir / ('mt-' + stamp + '.json')}" + ("" if a.dry_run else f"\n→ 추이: {trend}"), file=sys.stderr)
    print(json.dumps(S, ensure_ascii=False))
    return 0 if S["errors"] == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
