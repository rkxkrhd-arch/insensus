# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
import subprocess,json,re,os,collections,datetime as D,urllib.request
REPO=os.path.expanduser('~/orca/workspaces/S15P31E111/develop');O='fig/'
T=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=lab.ssafy.com\n\n',capture_output=True,text=True,cwd=REPO).stdout
T=re.search(r'password=(.*)',T)[1]
def api(u):
    return json.load(urllib.request.urlopen(urllib.request.Request('https://lab.ssafy.com/api/v4/projects/1457102/'+u,headers={'PRIVATE-TOKEN':T})))
L=[];p=1
while True:
    b=api(f'merge_requests?state=merged&target_branch=develop&per_page=100&page={p}');L+=b;p+=1
    if len(b)<100:break
N={'dev.pelikan':'김상해','ljb8512':'이정범','thswjdals258':'손정민','ynmeea':'이승현','rkxkrhd':'권준선','sherry107':'차서영'}
PEOPLE=[('김상해','pA'),('이정범','pB'),('손정민','pC'),('권준선','pD'),('이승현','pE'),('차서영','pF')]
day=collections.defaultdict(collections.Counter)
for x in L:day[x['merged_at'][:10]][N[x['author']['username']]]+=1
F=lambda d:f"{int(d[5:7])}/{int(d[8:])}"
ds=sorted(day)
s=[r"\begin{tikzpicture}\begin{axis}[paperplot,ybar stacked,width=\linewidth,height=56mm,bar width=7.6mm,symbolic x coords={%s},xtick=data,ymin=0,ymax=15,ylabel={merged MR},legend style={at={(0,1.02)},anchor=south west,legend columns=6,draw=none,fill=none,font=\footnotesize,/tikz/every even column/.append style={column sep=2.4mm}},legend image code/.code={\fill[#1] (0cm,-.08cm) rectangle (.28cm,.08cm);}]"%",".join(F(d) for d in ds)]
for n,c in PEOPLE:
    s.append(r"\addplot+[ybar,fill=%s,draw=white,line width=.5pt] coordinates {%s};\addlegendentry{%s}"%(c," ".join(f"({F(d)},{day[d][n]})" for d in ds),n))
s.append(r"\end{axis}\end{tikzpicture}");open(O+'mrday.tex','w').write("\n".join(s))
print('MR',len(L),collections.Counter(N[x['author']['username']] for x in L))
def g(*a):return subprocess.run(['git',*a],capture_output=True,text=True,cwd=REPO,errors='ignore').stdout
CODE=('.py','.ts','.tsx','.css','.sh','.service','.timer','.conf','.alloy','.html','.yml','.yaml','.toml')
def area(p):
    n=p.split('/')[-1]
    if p.startswith('docs/'):return 'docs'
    if not(n.endswith(CODE) or n in('e111','e111-logship')):return 'data'
    if p.startswith(('.claude','.gitlab','sim/')):return 'meta'
    if n.startswith('test_') or '/tests/' in p or n=='conftest.py':return 'test'
    t=p.split('/')[0]
    if p.startswith('backend/'):return {'control':'control','contract':'control','device':'device','tools':'control'}.get(p.split('/')[1],'device')
    return {'frontend':'frontend','ai':'ai','eval':'ai','infra':'infra'}.get(t,'meta')
A=[('control','control','pA'),('device','device','pB'),('test','test','pC'),('ai','ai·eval','pD'),('frontend','화면 앱','pE'),('infra','infra','pF')]
d=collections.defaultdict(collections.Counter);cur=None
for l in g('log','--no-merges','--date=format:%Y-%m-%d','--format=@%ad','--numstat','HEAD').splitlines():
    if l.startswith('@'):cur=l[1:]
    elif l.strip():
        a,b,q=l.split('\t',2)
        if a=='-':continue
        q=re.sub(r'\{(.*?) => (.*?)\}',r'\2',q).replace('//','/');d[cur][area(q)]+=int(a)
dd=[x for x in sorted(d) if x>='2026-10-21']
s=[r"\begin{tikzpicture}\begin{axis}[paperplot,ybar stacked,width=\linewidth,height=56mm,bar width=8.4mm,symbolic x coords={%s},xtick=data,ymin=0,ymax=8200,ylabel={추가 LOC},legend style={at={(0,1.02)},anchor=south west,legend columns=6,draw=none,fill=none,font=\footnotesize,/tikz/every even column/.append style={column sep=2.4mm}},legend image code/.code={\fill[#1] (0cm,-.08cm) rectangle (.28cm,.08cm);}]"%",".join(F(x) for x in dd)]
for k,n,c in A:
    s.append(r"\addplot+[ybar,fill=%s,draw=white,line width=.5pt] coordinates {%s};\addlegendentry{%s}"%(c," ".join(f"({F(x)},{d[x][k]})" for x in dd),n))
s.append(r"\end{axis}\end{tikzpicture}");open(O+'loc.tex','w').write("\n".join(s))
# 현재 LOC·테스트
loc=collections.Counter()
for gr in g('grep','-c','-I','','HEAD').splitlines():
    m=re.match(r'^HEAD:(.*):(\d+)$',gr)
    if m:loc[area(m[1])]+=int(m[2])
print('loc',dict(loc),sum(v for k,v in loc.items() if k not in('data','docs')))
# Jira
base=os.path.expanduser('~/.claude/projects/-Users-gimsanghae-orca-workspaces-S15P31E111-develop/ecb440ca-381f-4991-8948-fa46dd7f3bd0/tool-results/')
R=[]
for f in ('mcp-claude_ai_Atlassian_Rovo-searchJiraIssuesUsingJql-1793866023680.txt','mcp-claude_ai_Atlassian_Rovo-searchJiraIssuesUsingJql-1793866100577.txt'):
    for n in json.load(open(base+f))['issues']['nodes']:
        x=n['fields'];R.append(dict(key=n['key'],s=x['summary'],st=x['status']['name'],t=x['issuetype']['name'],p=(x.get('parent') or {}).get('key'),c=x['created'][:10],r=(x.get('resolutiondate') or '')[:10]))
for k,p in (('166','8'),('167','3'),('168','3'),('169','5'),('170','1'),('171','8')):
    R.append(dict(key='S15P31E111-'+k,s='',st='To Do',t='Story',p='S15P31E111-'+p,c='2026-11-06',r=''))
ep={r['key']:r['s'] for r in R if r['t']=='Epic'}
st=[r for r in R if r['t']!='Epic']
ch=collections.defaultdict(collections.Counter)
for r in st:ch[r['p']][r['st']]+=1
ord_=sorted(ch,key=lambda k:(-(ch[k]['To Do']+ch[k]['In Progress']),-ch[k]['Done']))
SH={'S15P31E111-23':'공통','S15P31E111-80':'코드 정적 분석','S15P31E111-132':'영상 포트폴리오'}
names=[SH.get(k,ep.get(k,k)) for k in ord_]
s=[r"\begin{tikzpicture}\begin{axis}[paperplot,xticklabel={\pgfmathprintnumber{\tick}},xbar stacked,width=.72\linewidth,height=88mm,bar width=3.2mm,y dir=reverse,ytick={%s},yticklabels={%s},axis y line*=left,ymajorgrids=false,xmajorgrids=true,xmin=0,xmax=48,xlabel={이슈 수},legend style={at={(1,.02)},anchor=south east,draw=none,fill=white,font=\footnotesize},legend image code/.code={\fill[#1] (0cm,-.08cm) rectangle (.28cm,.08cm);}]"%(",".join(map(str,range(len(ord_)))),",".join('{'+n+'}' for n in names))]
for a,n,c in (('Done','Done','pA'),('In Progress','In Progress','pB'),('To Do','To Do','pC')):
    s.append(r"\addplot+[xbar,fill=%s,draw=white,line width=.5pt] coordinates {%s};\addlegendentry{%s}"%(c," ".join(f"({ch[k][a]},{i})" for i,k in enumerate(ord_)),n))
s.append(r"\end{axis}\end{tikzpicture}");open(O+'epic.tex','w').write("\n".join(s))
c=collections.Counter(r['st'] for r in st);print('jira',len(st),c,round(c['Done']/len(st)*100,1))
start=D.date(2026,10,13);cc=dc=0;pc=[];pd=[]
cr=collections.Counter(r['c'] for r in st);dn=collections.Counter(r['r'] for r in st if r['r'] and r['st']=='Done')
for i in range(25):
    x=(start+D.timedelta(i)).isoformat();cc+=cr[x];dc+=dn[x];pc.append(f"({i},{cc})");pd.append(f"({i},{dc})")
open(O+'burn.tex','w').write(r"""\begin{tikzpicture}\begin{axis}[paperplot,width=\linewidth,height=58mm,xmin=0,xmax=28,ymin=0,ymax=165,xtick={0,7,14,21},xticklabels={10/13,10/20,10/27,11/3},ylabel={이슈 수}]
\draw[cAxis,dashed] (axis cs:17,0)--(axis cs:17,165) node[pos=.95,anchor=east,font=\scriptsize,text=cSec] {M1 10/30};
\draw[cAxis,dashed] (axis cs:22,0)--(axis cs:22,165) node[pos=.95,anchor=east,font=\scriptsize,text=cSec] {M2 11/4};
\addplot[pA,line width=1.2pt] coordinates {%s};\addplot[pB,line width=1.2pt] coordinates {%s};
\node[font=\footnotesize,anchor=west] at (axis cs:24.2,%d) {생성 %d};\node[font=\footnotesize,anchor=west] at (axis cs:24.2,%d) {Done %d};
\end{axis}\end{tikzpicture}"""%(" ".join(pc)," ".join(pd),cc+2,cc,dc-3,dc))
print('burn',cc,dc,'lastMR',{n:max(x['merged_at'][:10] for x in L if N[x['author']['username']]==n) for n,_ in PEOPLE})
