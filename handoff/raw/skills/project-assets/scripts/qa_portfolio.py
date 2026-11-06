#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""회사 전용 포트폴리오 최종 검수: HTML -> PDF 렌더 + Playwright 자동 점검.

사용:
    python3 ~/.claude/skills/project-assets/scripts/qa_portfolio.py <설정.json> [PNG 저장 폴더]

설정 파일 형식은 같은 폴더의 qa-config.example.json 을 본다. 상대 경로는 설정 파일이 있는 폴더 기준이다.

동작 원칙
- 창 폭은 인쇄 본문 폭(A4 210mm - 좌우 여백)에 맞춘다. 화면 폭(794px)으로 재면 인쇄 줄바꿈을 재현하지 못한다.
- 웹 글꼴이 늦게 오면 대체 글꼴로 찍혀 쪽수가 늘어난다. 그래서 글꼴 로드를 확인하고, 실패하면 최대 3번 다시 연다.
- PDF는 임시 파일(<이름>.검수중.pdf)로 먼저 만든다. 모든 항목이 PASS일 때만 제출본을 바꾼다.
  FAIL이면 제출본은 그대로 두고 임시 파일 경로를 알려 준다.
"""
import asyncio, json, os, pathlib, re, sys

import fitz  # PyMuPDF
from playwright.async_api import async_playwright

if len(sys.argv) < 2:
    sys.exit(__doc__)
CFG_PATH = pathlib.Path(sys.argv[1]).resolve()
CFG = json.loads(CFG_PATH.read_text())
BASE = CFG_PATH.parent
def P(x): return (BASE / x).resolve()

SRC, OUT = P(CFG['html']), P(CFG['pdf'])
TMP = OUT.with_name(OUT.stem + '.검수중.pdf')
PNG = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else '/tmp/jaso-portfolio-qa'); PNG.mkdir(parents=True, exist_ok=True)
PAGES = CFG.get('pages', 5)
MARGIN_MM = CFG.get('page_margin_mm', 14)
WIDTH_PX = round((210 - 2 * MARGIN_MM) / 25.4 * 96)          # 14mm 여백이면 688px
FONT_RE = CFG.get('font_family_regex', 'Pretendard')
FONT_CHECK = CFG.get('font_check', '700 16px "Pretendard Variable"')
IMAGES = set(CFG.get('images', []))
PALETTE = {c.lower() for c in CFG.get('palette', [])}
FORBIDDEN = CFG.get('forbidden', [])

fails = []
def check(ok, msg):
    print(('PASS ' if ok else 'FAIL ') + msg)
    if not ok: fails.append(msg)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': WIDTH_PX, 'height': 1000})

        # 1. 웹 글꼴
        font_ok = False
        for attempt in range(3):
            await pg.goto(SRC.as_uri(), wait_until='networkidle')
            await pg.emulate_media(media='print')
            font_ok = await pg.evaluate("""async ([re_, chk]) => { await document.fonts.ready;
                const f=[...document.fonts].filter(x=>new RegExp(re_).test(x.family));
                return f.length>0 && f.some(x=>x.status==='loaded') && document.fonts.check(chk); }""", [FONT_RE, FONT_CHECK])
            if font_ok: break
            print(f'글꼴 미로드, 다시 연다 ({attempt+1}/3)')
        check(font_ok, f'웹 글꼴 로드 ({FONT_RE})')

        # 2. 이미지(증명사진, 회사 로고 등)
        imgs = await pg.evaluate("[...document.querySelectorAll('img')].map(i=>[i.getAttribute('src'), i.naturalWidth])")
        for src, nw in imgs: check(nw > 0, f'이미지 로드 {src} (naturalWidth={nw})')
        have = {s for s, _ in imgs}
        check(IMAGES <= have, f'필수 이미지 {sorted(IMAGES)} 모두 있음 (있는 것 {sorted(have)})')

        # 3. 우대 띠: 동그라미 높이, 칸 높이, 답 2줄 이내
        r = await pg.evaluate("""(()=>{ const cells=[...document.querySelectorAll('.pref > div')];
            return cells.map(c=>{const a=c.querySelector('.a'), i=a&&a.querySelector('i'), sp=a&&a.querySelector('span');
              if(!a||!i||!sp) return null; const lh=parseFloat(getComputedStyle(a).lineHeight);
              return {cellH:c.getBoundingClientRect().height, dotY:i.getBoundingClientRect().top,
                      lines:Math.round(sp.getBoundingClientRect().height/lh), text:sp.textContent};});})()""")
        if not r:
            print('SKIP 우대 띠(.pref)가 없다')
        else:
            check(all(r), '우대 띠 칸마다 .a > i 와 .a > span 이 있음')
            r = [x for x in r if x]
            ys = [round(x['dotY'], 1) for x in r]; hs = [round(x['cellH'], 1) for x in r]
            check(max(ys) - min(ys) < 0.6, f'우대 띠 동그라미 높이 일치 {ys}')
            check(max(hs) - min(hs) < 0.6, f'우대 띠 칸 높이 일치 {hs}')
            for x in r: check(x['lines'] <= 2, f"우대 답 2줄 이내: {x['lines']}줄 「{x['text']}」")

        # 4. 가로 넘침
        ov = await pg.evaluate("""(()=>{const W=document.documentElement.clientWidth; const out=[];
            document.querySelectorAll('body *').forEach(e=>{const b=e.getBoundingClientRect();
              if(b.width>0 && b.right>W+1) out.push(e.tagName+'.'+e.className+' '+Math.round(b.right))});
            return out.slice(0,10);})()""")
        check(len(ov) == 0, f'가로 넘침 요소 {ov}')

        # 5. 칸 안 글자 잘림
        clip = await pg.evaluate("""(()=>{const out=[];
            document.querySelectorAll('td, .next, .clead, .what, .kt, .pref .q, .pref .a, .hook dt, .hook dd').forEach(e=>{
              if(e.scrollWidth>e.clientWidth+1) out.push((e.className||e.tagName)+': '+e.textContent.trim().slice(0,30));});
            return out;})()""")
        check(len(clip) == 0, f'칸 안 글자 잘림 {clip}')

        # 6. 출처 괄호만 다음 줄로 떨어진 곳
        lone = await pg.evaluate("""(()=>{const out=[];
            document.querySelectorAll('.kt span, .src').forEach(sp=>{
              let prev=sp.previousSibling; while(prev && prev.nodeType===3 && !prev.textContent.trim()) prev=prev.previousSibling;
              if(!prev || prev.nodeType!==3) return;
              const t=prev.textContent.replace(/\\s+$/,''); if(!t.length) return;
              const r=document.createRange(); r.setStart(prev, t.length-1); r.setEnd(prev, t.length);
              const a=r.getBoundingClientRect(), b=sp.getClientRects()[0];
              if(b && Math.abs(a.top-b.top)>3) out.push(sp.textContent);});
            return out;})()""")
        check(len(lone) == 0, f'출처 괄호만 홀로 떨어진 줄 {lone}')

        await pg.pdf(path=str(TMP), format='A4', print_background=True, prefer_css_page_size=True)
        await b.close()

    # 7. 쪽수, 금지 문자열, 색
    d = fitz.open(str(TMP)); check(len(d) == PAGES, f'PDF 쪽수 {len(d)} (기대 {PAGES})')
    text = '\n'.join(pg.get_text() for pg in d)
    for pat, name in FORBIDDEN:
        hits = re.findall(pat, text); check(not hits, f'{name} 0건 (찾음 {len(hits)}: {hits[:3]})')
    if PALETTE:
        used = {c.lower() for c in re.findall(r'#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b', SRC.read_text())}
        check(used <= PALETTE, f'CI 밖 색 {sorted(used - PALETTE)}')
    for i, pg in enumerate(d): pg.get_pixmap(dpi=110).save(str(PNG / f'page-{i+1}.png'))
    d.close()

    if fails:
        print('제출본을 바꾸지 않았다. 검수 실패 판:', TMP)
    else:
        os.replace(TMP, OUT)
        print('PDF', OUT.stat().st_size, 'bytes /', PAGES, 'pages ->', OUT)
    print('PNG', PNG)
    print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL')
    sys.exit(1 if fails else 0)

asyncio.run(main())
