# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""공개 주소 미리보기 확인 (S15P31E111-181). 화면은 800x480, 패널은 1280x720 창에서 본다.

마우스 클릭은 page.mouse 로 실제 좌표를 누른다. 스크립트 스크롤이나 force 클릭을 쓰지 않는다.
결과: <out>/verify.json, <out>/shots_800x480/, <out>/panel/
"""
import asyncio
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

BASE = "https://k15e111.p.ssafy.io"
OUT = Path(sys.argv[1])
ROOT = ".kiosk-frame__screen--full"
JOIN = {"V1": ".setup-screen__row--action", "V2": ".v2-setup__row--action"}
# 상태마다 화면에 반드시 보여야 할 글. 서버가 보낸 값이 화면까지 왔는지 본다
EXPECT = {
    "참여자 발언 중": "오늘 작업은 오른쪽부터 시작합니다.",
    "참여자 수신 중": "모니터를 잘 보세요.",
    "진행자 대기열 2명": "ssafy-03",
    "진행자 참여자 수신": "출구는 어디에 있나요",
    "진행자 본인 발언": "진행자 공지입니다.",
}


def post_state(name):
    url = f"{BASE}/__state?name={urllib.parse.quote(name)}"
    with urllib.request.urlopen(urllib.request.Request(url, method="POST"), timeout=10) as r:
        return r.status


def get_names():
    with urllib.request.urlopen(f"{BASE}/__names", timeout=10) as r:
        return json.load(r)["names"]


def watch(page, log):
    page.on("pageerror", lambda e: log["pageErrors"].append(str(e)))
    page.on("requestfailed", lambda r: log["failedRequests"].append(r.url))
    page.on("console", lambda m: log["consoleErrors"].append(m.text) if m.type == "error" else None)
    page.on("response", lambda r: log["badResponses"].append([r.status, r.url]) if r.status >= 400 else None)

    def on_ws(ws):
        entry = {"url": ws.url, "received": 0, "sent": [], "types": {}, "closed": False}
        log["websockets"].append(entry)

        def received(payload):
            entry["received"] += 1
            kind = json.loads(payload)["type"]
            entry["types"][kind] = entry["types"].get(kind, 0) + 1

        ws.on("framereceived", received)
        ws.on("framesent", lambda p: entry["sent"].append(json.loads(p)["type"]))
        ws.on("close", lambda _: entry.__setitem__("closed", True))

    page.on("websocket", on_ws)


def new_log():
    return {"pageErrors": [], "failedRequests": [], "consoleErrors": [], "badResponses": [], "websockets": []}


async def root_size(frame):
    return await frame.evaluate(
        """(root) => { const e = document.querySelector(root);
        return { client: [e.clientWidth, e.clientHeight], scroll: [e.scrollWidth, e.scrollHeight],
                 inner: [innerWidth, innerHeight], doc: document.documentElement.scrollHeight }; }""",
        ROOT,
    )


async def direct(browser, version, path, names, out):
    """화면 앱 하나를 800x480 창으로 곧바로 본다."""
    log = new_log()
    ctx = await browser.new_context(viewport={"width": 800, "height": 480}, device_scale_factor=1)
    page = await ctx.new_page()
    watch(page, log)
    post_state("참여자 대기")
    await page.goto(BASE + path, wait_until="networkidle")
    await page.wait_for_timeout(500)
    setup = await root_size(page)
    await page.screenshot(path=out / f"{version}_800x480_00_설정.png")

    row = page.locator(JOIN[version]).first
    box = await row.bounding_box()
    reachable = box["y"] + box["height"] <= 480
    await page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    await page.wait_for_timeout(300)
    joined = await row.count() == 0

    states = {}
    for i, name in enumerate(names, 1):
        post_state(name)
        await page.wait_for_timeout(1500 if "끊김" in name else 500)
        shot = out / f"{version}_800x480_{i:02d}_{name.replace(' ', '_')}.png"
        await page.screenshot(path=shot)
        text = await page.locator("body").inner_text()
        size = await root_size(page)
        states[name] = {
            "file": shot.name,
            "sha": hashlib.sha256(shot.read_bytes()).hexdigest()[:12],
            "rootScrollHeight": size["scroll"][1],
            "clientHeight": size["client"][1],
            "inner": size["inner"],
            "expected": EXPECT.get(name),
            "expectedShown": EXPECT[name] in text if name in EXPECT else None,
            "text": " ".join(text.split())[:160],
        }
        if "끊김" in name:
            post_state("참여자 대기")
            await page.wait_for_timeout(1300)
    await ctx.close()
    return {"setup": setup, "joinBox": box, "joinReachableWithoutScroll": reachable, "joined": joined,
            "states": states, "log": log}


async def panel(browser, names, out):
    """패널을 1280x720 창으로 보고, 실제 마우스로 입장과 상태 전환을 누른다."""
    log = new_log()
    ctx = await browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
    page = await ctx.new_page()
    watch(page, log)
    post_state("참여자 대기")
    await page.goto(BASE + "/__panel", wait_until="networkidle")
    await page.wait_for_timeout(700)
    body = await page.locator("body").inner_text()
    result = {
        "title": await page.locator("h1").inner_text(),
        "saysFake": "전부 가짜" in body,
        "saysCondition": "800×480" in body and "Pi 에서 직접 재지 않았습니다" in body,
        "buttons": await page.locator("#states button").count(),
        "frames": {},
    }
    frames = {"V1": page.frame_locator('iframe[title="V1"]'), "V2": page.frame_locator('iframe[title="V2"]')}
    for version in frames:
        handle = page.locator(f'iframe[title="{version}"]')
        rect = await handle.bounding_box()
        frame = await (await handle.element_handle()).content_frame()
        inside = await root_size(frame)
        row = await frame.locator(JOIN[version]).first.evaluate(
            "(e) => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }"
        )
        # 프레임 안 좌표를 줄인 비율대로 바꿔 실제로 누른다
        scale_x, scale_y = rect["width"] / 800, rect["height"] / 480
        visible_bottom = row[1] + row[3] <= 480
        x = rect["x"] + (row[0] + row[2] / 2) * scale_x
        y = rect["y"] + (row[1] + row[3] / 2) * scale_y
        await page.mouse.click(x, y)
        await page.wait_for_timeout(300)
        result["frames"][version] = {
            "rect": rect,
            "inner": inside["inner"],
            "setupRootScrollHeight": inside["scroll"][1],
            "joinRow": row,
            "joinInsideFrame": visible_bottom,
            "joinedByMouse": await frame.locator(JOIN[version]).count() == 0,
        }
    await page.screenshot(path=out / "panel_00_입장_뒤.png", full_page=True)

    result["transitions"] = {}
    for i, name in enumerate(names, 1):
        button = page.locator("#states button", has_text=name).first
        await button.click()
        await page.wait_for_timeout(1500 if "끊김" in name else 600)
        shot = out / f"panel_{i:02d}_{name.replace(' ', '_')}.png"
        await page.screenshot(path=shot, full_page=True)
        v1 = await (await page.locator('iframe[title="V1"]').element_handle()).content_frame()
        v2 = await (await page.locator('iframe[title="V2"]').element_handle()).content_frame()
        v1_text = " ".join((await v1.locator("body").inner_text()).split())
        v2_text = " ".join((await v2.locator("body").inner_text()).split())
        want = EXPECT.get(name)
        result["transitions"][name] = {
            "buttonOn": await button.get_attribute("class") == "on",
            "v1": v1_text[:100],
            "v2": v2_text[:100],
            "expected": want,
            "v1Shown": want in v1_text if want else None,
            "v2Shown": want in v2_text if want else None,
        }
    # 다시 열면 지금 상태 버튼이 켜져 있어야 한다
    await page.reload(wait_until="networkidle")
    await page.wait_for_timeout(400)
    on = page.locator("#states button.on")
    result["afterReloadOn"] = await on.inner_text() if await on.count() else None
    result["log"] = log
    await ctx.close()
    return result


async def main():
    names = get_names()
    (OUT / "shots_800x480").mkdir(parents=True, exist_ok=True)
    (OUT / "panel").mkdir(parents=True, exist_ok=True)
    report = {"names": names}
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        report["chromium"] = browser.version
        report["V1"] = await direct(browser, "V1", "/", names, OUT / "shots_800x480")
        report["V2"] = await direct(browser, "V2", "/v2.html", names, OUT / "shots_800x480")
        report["panel"] = await panel(browser, names, OUT / "panel")
        await browser.close()
    post_state("참여자 대기")
    (OUT / "verify.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    # 짧은 요약
    print("chromium", report["chromium"], "상태 수", len(names))
    for version in ("V1", "V2"):
        d = report[version]
        print(f"\n[{version} 800x480] 설정 뿌리 {d['setup']['scroll']} 입장 줄 프레임 안 {d['joinReachableWithoutScroll']}, 마우스 입장 {d['joined']}")
        print(" 오류:", {k: d["log"][k] for k in ("pageErrors", "failedRequests", "consoleErrors", "badResponses")})
        for w in d["log"]["websockets"]:
            print(" ws:", w["url"], "받음", w["received"], w["types"], "보냄", w["sent"], "닫힘", w["closed"])
        for name, s in d["states"].items():
            print(f"  {name}: 뿌리 {s['rootScrollHeight']}/{s['clientHeight']} 창 {s['inner']} 기대글 {s['expectedShown']} sha {s['sha']}")
    pn = report["panel"]
    print("\n[패널]", pn["title"], "| 가짜 표시", pn["saysFake"], "| 조건 표시", pn["saysCondition"], "| 버튼", pn["buttons"], "| 다시 열면 켜진 버튼", pn["afterReloadOn"])
    for version, f in pn["frames"].items():
        print(f" {version}: 표시 크기 {f['rect']['width']:.1f}x{f['rect']['height']:.1f} 안쪽 창 {f['inner']} 입장 줄 프레임 안 {f['joinInsideFrame']} 마우스 입장 {f['joinedByMouse']}")
    print(" 오류:", {k: pn["log"][k] for k in ("pageErrors", "failedRequests", "consoleErrors", "badResponses")})
    for w in pn["log"]["websockets"]:
        print(" ws:", w["url"], "받음", w["received"], "보냄", w["sent"], "닫힘", w["closed"])
    for name, t in pn["transitions"].items():
        print(f"  {name}: 버튼 {t['buttonOn']} V1글 {t['v1Shown']} V2글 {t['v2Shown']} | V1: {t['v1'][:50]} | V2: {t['v2'][:50]}")


asyncio.run(main())
