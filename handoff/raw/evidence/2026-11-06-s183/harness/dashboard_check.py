#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""S15P31E111-183: 패널 쿼리를 일회용 Loki 에 그대로 던져 값이 나오는지 보고, 화면을 찍는다. EC2 를 건드리지 않는다."""
import asyncio, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

base, dash_path, run, out, chromium = sys.argv[1:6]
dash = json.load(open(dash_path, encoding="utf-8"))
utt = next(json.loads(x)["utt"] for x in open(Path(run) / "ssafy-01.jsonl", encoding="utf-8") if '"mqtt_recv"' in x)
walls = [json.loads(x)["wall_ms"] for x in open(Path(run) / "ssafy-01.jsonl", encoding="utf-8")]
start, end = min(walls) // 1000 - 30, max(walls) // 1000 + 30
report = {"utt": utt, "panels": []}
for panel in dash["panels"]:
    if panel["id"] < 9:
        continue
    for target in panel["targets"]:
        expr = target["expr"].replace("$host", ".+").replace("$__interval", "30s").replace("$utt", utt)
        q = urllib.parse.urlencode({"query": expr, "start": start, "end": end, "step": "30s", "limit": 500})
        with urllib.request.urlopen(f"{base}/api/datasources/proxy/uid/e111-loki/loki/api/v1/query_range?{q}", timeout=30) as r:
            data = json.load(r)["data"]
        kind = data["resultType"]
        if kind == "streams":
            lines = [v[1] for s in data["result"] for v in s["values"]]
            got = {"lines": len(lines), "sample": sorted(lines)[:3]}
        else:
            values = [float(v[1]) for s in data["result"] for v in s["values"]]
            got = {"series": sorted(str(s["metric"]) for s in data["result"])[:6], "points": len(values), "max": max(values) if values else None}
        report["panels"].append({"id": panel["id"], "title": panel["title"], "ref": target["refId"], **got})
        print(panel["id"], target["refId"], panel["title"][:26], {k: v for k, v in got.items() if k != "sample"})
Path(out, "panel_queries.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


async def shot():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=chromium, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 1500, "height": 2300})
        url = f"{base}/d/e111-pi?from={start * 1000}&to={end * 1000}&var-utt={urllib.parse.quote(utt)}&kiosk"
        await page.goto(url)
        await page.wait_for_timeout(9000)
        await page.mouse.wheel(0, 1400)
        await page.wait_for_timeout(6000)
        await page.screenshot(path=str(Path(out) / "dashboard-trace.png"))
        await browser.close()


asyncio.run(shot())
