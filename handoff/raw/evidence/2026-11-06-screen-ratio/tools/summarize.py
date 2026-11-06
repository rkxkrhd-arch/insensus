# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
import json,collections
R=json.load(open('results.json',encoding='utf-8'))
print('chromium',R['chromium'])
for r in R['runs']:
    st=r['states']; base=[s for s in st if not s['state'].startswith('E ') and ' en' not in s['state']]
    def bad(s): return bool(s['texts'] or s['boxes'])
    def hard(s): return bool([t for t in s['texts'] if not t['scrollable']] or [b for b in s['boxes'] if not b['scrollable']])
    act=sum(1 for s in base if [b for b in s['boxes'] if b['action']])
    print(f"{r['ver']} {r['cond']:15} nofont={r['blockfont']!s:5} n={len(base)} 넘침화면={sum(map(bad,base))} (스크롤로도못봄={sum(map(hard,base))}) 버튼잘림={act} 글잘림합={sum(len(s['texts']) for s in base)} 가림={sum(1 for s in base if s['covered'])} 짧은글줄바꿈={sum(sum(1 for w in s['wraps'] if w['short']) for s in base)} docOver={sum(1 for s in base if s['doc']['sh']>s['doc']['ch'] or s['doc']['sw']>s['doc']['cw'])} rootOver={sum(1 for s in base if s['root']['sh']>s['root']['ch'] or s['root']['sw']>s['root']['cw'])} errs={len(r['errors'])} failed={len(r['failed'])}")
print()
for r in R['runs']:
    if r['blockfont'] or r['cond'] not in('480x320','800x480'):continue
    print('==',r['ver'],r['cond'])
    for s in r['states']:
        print(f"{s['state'][:22]:22} iw{s['iw']}x{s['ih']} scr={s['screen']} root {s['root']['w']:.0f}x{s['root']['h']:.0f} sh/ch {s['root']['sh']}/{s['root']['ch']} sw/cw {s['root']['sw']}/{s['root']['cw']} doc {s['doc']['sh']}/{s['doc']['ch']} text={len(s['texts'])} box={len(s['boxes'])} btn={sum(1 for b in s['boxes'] if b['action'])} inner={[ (i['cls'],i['sh'],i['ch']) for i in s['inner']][:3]} cov={[(c['text'][:8],c['by']) for c in s['covered']][:2]}")
