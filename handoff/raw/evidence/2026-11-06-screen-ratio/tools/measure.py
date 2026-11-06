# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""화면 앱 넘침 측정. 저장소·단말을 건드리지 않는다. server_copy.py 를 자기 포트로 띄워 5199 상태를 흔들지 않는다."""
import asyncio, json, os, subprocess, sys, time, urllib.parse, urllib.request, pathlib
from playwright.async_api import async_playwright
HERE = pathlib.Path(__file__).parent; OUT = HERE.parent
SP = "/tmp/claude-1000/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10/scratchpad"
PORT = 5298; B = f"http://localhost:{PORT}"
JS = r"""
() => {
  const root = document.querySelector('.kiosk-frame__screen');
  const iw = innerWidth, ih = innerHeight, T = 1;
  const de = document.documentElement;
  function clipOf(el) {
    let r = {l:0,t:0,r:iw,b:ih}, scrollable=false;
    for (let a = el; a; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
        const q = a.getBoundingClientRect();
        r.l=Math.max(r.l,q.left); r.t=Math.max(r.t,q.top); r.r=Math.min(r.r,q.right); r.b=Math.min(r.b,q.bottom);
        if (cs.overflowY==='auto'||cs.overflowY==='scroll') scrollable=true;
      }
    }
    return {r, scrollable};
  }
  const name = el => (el.className && typeof el.className==='string') ? el.className.split(' ').filter(Boolean)[0] : el.tagName.toLowerCase();
  const over = (q,c) => Math.max(c.t-q.top, q.bottom-c.b, c.l-q.left, q.right-c.r, 0);
  const texts=[], boxes=[], inner=[], covered=[], wraps=[];
  let nText=0;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const n = w.currentNode, s = n.textContent.trim();
    if (!s) continue;
    const p = n.parentElement, cs = getComputedStyle(p);
    if (cs.visibility==='hidden'||cs.display==='none') continue;
    const rg = document.createRange(); rg.selectNodeContents(n);
    const rects = [...rg.getClientRects()].filter(q=>q.width>0&&q.height>0);
    if (!rects.length) continue;
    nText++;
    const {r:c, scrollable} = clipOf(p);
    let px=0, area=0, hid=0;
    for (const q of rects) {
      px=Math.max(px,over(q,c));
      const a=q.width*q.height; area+=a;
      const vw=Math.max(0,Math.min(q.right,c.r)-Math.max(q.left,c.l)), vh=Math.max(0,Math.min(q.bottom,c.b)-Math.max(q.top,c.t));
      hid+=a-vw*vh;
    }
    if (px>T) texts.push({cls:name(p), text:s.slice(0,24), px:+px.toFixed(1), hiddenPct:Math.round(100*hid/area), scrollable});
    const vertical = cs.writingMode.startsWith('vertical');
    const lines = new Set(rects.map(q=>Math.round(vertical?q.left:q.top))).size;
    if (lines>1) wraps.push({cls:name(p), text:s.slice(0,24), lines, short:s.length<=12});
    // 다른 요소에 가림: 글줄 위 세 점을 찍어 본다 (clip 안쪽만)
    let cov=false;
    for (const q of rects) for (const f of [.1,.5,.9]) {
      const x=q.left+q.width*f, y=q.top+q.height/2;
      if (x<c.l||x>c.r||y<c.t||y>c.b) continue;
      const hit=document.elementFromPoint(x,y);
      if (hit && !(hit===p||hit.contains(p)||p.contains(hit))) { cov=name(hit); }
    }
    if (cov) covered.push({cls:name(p), text:s.slice(0,24), by:cov});
  }
  for (const el of root.querySelectorAll('*')) {
    const q=el.getBoundingClientRect(); if(!q.width||!q.height) continue;
    const cs=getComputedStyle(el), {r:c,scrollable}=clipOf(el.parentElement);
    const px=over(q,c);
    const action = el.tagName==='BUTTON' || cs.cursor==='pointer';
    if (px>T) boxes.push({cls:name(el), px:+px.toFixed(1), action, scrollable, invisible:(q.top>=c.b||q.bottom<=c.t||q.left>=c.r||q.right<=c.l)});
    if ((el.scrollHeight>el.clientHeight+1||el.scrollWidth>el.clientWidth+1)&&(cs.overflowX!=='visible'||cs.overflowY!=='visible'))
      inner.push({cls:name(el), sh:el.scrollHeight, ch:el.clientHeight, sw:el.scrollWidth, cw:el.clientWidth, ov:cs.overflowY});
  }
  const q=root.getBoundingClientRect();
  return {iw,ih,dpr:devicePixelRatio, screen:root.firstElementChild?name(root.firstElementChild):null,
    rootCls:root.className, doc:{sh:de.scrollHeight,ch:de.clientHeight,sw:de.scrollWidth,cw:de.clientWidth},
    root:{w:q.width,h:q.height,sh:root.scrollHeight,ch:root.clientHeight,sw:root.scrollWidth,cw:root.clientWidth,scrollTop:root.scrollTop},
    nText,texts,boxes,inner,covered,wraps,
    fonts:[...document.fonts].map(f=>[f.family,f.weight,f.status]), notoCheck:document.fonts.check('16px "Noto Sans KR"','가')};
}"""
JOIN = """()=>{const e=document.querySelector('.setup-screen__row--action,.v2-setup__row--action'); if(e){e.click();return true} return false}"""
COND = {
 "480x320":      dict(vp=(480,320), dsf=1),      # 미리보기, 그리고 -69 방법① (KMS 480x320 고정)일 때의 단말
 "800x480":      dict(vp=(800,480), dsf=1),      # 기록상 지금 단말 (HDMI 800x480, 배율 플래그 없음)
 "480x288@1.667":dict(vp=(480,288), dsf=800/480),# -69 방법② 폭을 480 에 맞춘 배율
 "533x320@1.5":  dict(vp=(533,320), dsf=1.5),    # -69 방법② 높이를 320 에 맞춘 배율
 "800x533@0.6":  dict(vp=(800,533), dsf=0.6),    # 제안 후보: KMS 480x320 + 배율 0.6 (가로세로 같은 비율)
}
def setst(n): urllib.request.urlopen(B+"/__state?name="+urllib.parse.quote(n)).read()
async def fonts_used(ctx, pg):
    c=await ctx.new_cdp_session(pg); await c.send("DOM.enable"); await c.send("CSS.enable")
    d=await c.send("DOM.getDocument",{"depth":-1})
    ids=(await c.send("DOM.querySelectorAll",{"nodeId":d["root"]["nodeId"],"selector":".kiosk-frame__screen, .kiosk-frame__screen *"}))["nodeIds"]
    agg={}
    for i in ids:
        r=await c.send("CSS.getPlatformFontsForNode",{"nodeId":i})
        if not r["fonts"]: continue
        a=await c.send("DOM.getAttributes",{"nodeId":i}); at=a["attributes"]; cls=(at[at.index("class")+1].split()[0] if "class" in at else "?")
        for f in r["fonts"]:
            k=f["familyName"]+("|web" if f.get("isCustomFont") else "|system")
            e=agg.setdefault(k,{"glyphs":0,"cls":{}}); e["glyphs"]+=f["glyphCount"]; e["cls"][cls]=e["cls"].get(cls,0)+f["glyphCount"]
    await c.detach(); return agg
async def run(b, ver, path, cond, names, blockfont, shots):
    cfg=COND[cond]; ctx=await b.new_context(viewport={"width":cfg["vp"][0],"height":cfg["vp"][1]},device_scale_factor=cfg["dsf"])
    pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    failed=[]; pg.on("requestfailed",lambda r:failed.append(r.url))
    if blockfont: await pg.route("**/fonts/**",lambda r:r.abort())
    res=[]
    tag=f"{ver}_{cond}"+("_nofont" if blockfont else "")
    d=OUT/"shots"/tag
    if shots: d.mkdir(parents=True,exist_ok=True)
    async def snap(idx,n):
        await pg.evaluate("document.fonts.ready.then(()=>1)")
        m=await pg.evaluate(JS); m["state"]=n; m["fontsUsed"]=await fonts_used(ctx,pg) if (shots and not blockfont) else None
        res.append(m)
        if shots: await pg.screenshot(path=str(d/f"{idx:02d}_{n.replace(' ','_')}.png"))
    setst("참여자 대기"); await pg.goto(B+path); await pg.wait_for_timeout(800)
    await snap(0,"설정")
    assert await pg.evaluate(JOIN); await pg.wait_for_timeout(300)
    for i,n in enumerate(names,1):
        setst(n); await pg.wait_for_timeout(1300 if "끊김" in n else 400)
        await snap(i,n)
        if "끊김" in n:
            setst("참여자 대기"); await pg.wait_for_timeout(150)
            await snap(i+50,"재연결 직후"+(" en" if n.startswith("E en") else "")); await pg.wait_for_timeout(1200)
    await ctx.close()
    return {"ver":ver,"cond":cond,"blockfont":blockfont,"errors":errs,"failed":failed,"states":res}
async def shots_flow(b):
    """shots.py 처럼 Playwright click 으로 입장했을 때 root 가 스크롤되어 남는지 본다"""
    out=[]
    for ver,path,sel in (("V1","/",".setup-screen__row--action"),("V2","/v2.html",".v2-setup__row--action")):
        ctx=await b.new_context(viewport={"width":480,"height":320},device_scale_factor=2); pg=await ctx.new_page()
        setst("참여자 대기"); await pg.goto(B+path); await pg.wait_for_timeout(700)
        before=await pg.evaluate(JS); l=pg.locator(sel); rect=await l.first.bounding_box()
        await l.first.click(); 
        afterClick=await pg.evaluate("()=>{const r=document.querySelector('.kiosk-frame__screen');return {top:r.scrollTop,left:r.scrollLeft,sh:r.scrollHeight}}")
        await pg.wait_for_timeout(300); setst("참여자 대기"); await pg.wait_for_timeout(300)
        later=await pg.evaluate("()=>{const r=document.querySelector('.kiosk-frame__screen');return {top:r.scrollTop,left:r.scrollLeft,sh:r.scrollHeight,cls:r.firstElementChild.className}}")
        out.append({"ver":ver,"joinRowRectBeforeClick":rect,"afterClick":afterClick,"later":later}); await ctx.close()
    return out
async def viewport_meta(b):
    out=[]
    for mobile in (False,True):
        ctx=await b.new_context(viewport={"width":800,"height":480},is_mobile=mobile,has_touch=True); pg=await ctx.new_page()
        await pg.goto(B+"/"); await pg.wait_for_timeout(500)
        out.append({"is_mobile":mobile,"innerWidth":await pg.evaluate("innerWidth"),"innerHeight":await pg.evaluate("innerHeight")}); await ctx.close()
    return out
async def panel(b):
    out=[]
    for vp,dsf in (((1920,1080),1),((1536,864),1.25),((1280,720),1.5),((1280,720),1),((1024,640),1),((900,600),1),((1920,1080),2)):
        ctx=await b.new_context(viewport={"width":vp[0],"height":vp[1]},device_scale_factor=dsf); pg=await ctx.new_page()
        setst("참여자 대기"); await pg.goto(B+"/__panel"); await pg.wait_for_timeout(900)
        fr=[]
        for f in pg.frames[1:]:
            fr.append(await f.evaluate("()=>{const d=document.documentElement,e=frameElement,q=e.getBoundingClientRect();return {iw:innerWidth,ih:innerHeight,cw:d.clientWidth,ch:d.clientHeight,sw:d.scrollWidth,sh:d.scrollHeight,dpr:devicePixelRatio,rect:[q.left,q.top,q.width,q.height].map(v=>+v.toFixed(1)),clipBelow:Math.max(0,q.bottom-parent.innerHeight),clipRight:Math.max(0,q.right-parent.innerWidth)}}") if False else await f.evaluate("()=>{const d=document.documentElement;return {iw:innerWidth,ih:innerHeight,cw:d.clientWidth,ch:d.clientHeight,sw:d.scrollWidth,sh:d.scrollHeight,dpr:devicePixelRatio}}"))
        rects=await pg.evaluate("()=>[...document.querySelectorAll('iframe')].map(e=>{const q=e.getBoundingClientRect();return {x:q.left,y:q.top,w:q.width,h:q.height,right:q.right,bottom:q.bottom}})")
        page=await pg.evaluate("()=>({iw:innerWidth,ih:innerHeight,sw:document.documentElement.scrollWidth,sh:document.documentElement.scrollHeight})")
        out.append({"vp":vp,"dsf":dsf,"frames":fr,"iframeRects":rects,"page":page})
        if vp==(1280,720) and dsf==1: await pg.screenshot(path=str(OUT/"panel_1280x720.png"))
        await ctx.close()
    return out
async def main():
    srv=subprocess.Popen([f"{SP}/testrun/.venv/bin/python",str(HERE/"server_copy.py"),f"{SP}/febuild/frontend/dist",str(PORT)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try: urllib.request.urlopen(B+"/__names"); break
            except Exception: time.sleep(.25)
        allnames=json.load(urllib.request.urlopen(B+"/__names"))
        base=[n for n in allnames if not n.startswith("E ")]
        async with async_playwright() as p:
            b=await p.chromium.launch(); print(b.version)
            R={"chromium":b.version,"runs":[]}
            if len(sys.argv)>1 and sys.argv[1]=="extra":
                for ver,path in (("V1","/"),("V2","/v2.html")):
                    R["runs"].append(await run(b,ver,path,"800x533@0.6",allnames,False,True))
                (OUT/"tools"/"results_extra.json").write_text(json.dumps(R,ensure_ascii=False,indent=1),encoding="utf-8")
                await b.close(); return
            for ver,path in (("V1","/"),("V2","/v2.html")):
                for cond in ("480x320","800x480"):
                    R["runs"].append(await run(b,ver,path,cond,allnames,False,True))
                    R["runs"].append(await run(b,ver,path,cond,base,True,False))
                for cond in ("480x288@1.667","533x320@1.5"):
                    R["runs"].append(await run(b,ver,path,cond,base,False,False))
            R["shotsFlow"]=await shots_flow(b); R["viewportMeta"]=await viewport_meta(b); R["panel"]=await panel(b)
            await b.close()
        (OUT/"tools"/"results.json").write_text(json.dumps(R,ensure_ascii=False,indent=1),encoding="utf-8")
    finally:
        srv.terminate()
asyncio.run(main())
