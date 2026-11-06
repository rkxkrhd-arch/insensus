#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""버튼·화면 설명서 생성. 코드는 git 에서 줄 번호 그대로 뽑는다."""
import subprocess, pathlib
REPO = "/mnt/c/Users/SSAFY/orca/S15P31E111"
DEV = "3f22348"
FE = "e6dd05f"
cache = {}
def lines(ref, path):
    k = (ref, path)
    if k not in cache:
        cache[k] = subprocess.check_output(["git", "-C", REPO, "show", f"{ref}:{path}"], text=True).split("\n")
    return cache[k]
def code(path, a, b, ref=DEV):
    src = lines(ref, path)[a-1:b]
    src = [l.replace("\u26a0\ufe0f", "[주의]").replace("\u26a0", "[주의]").replace("「", '"').replace("」", '"').replace("②", "(2)").rstrip() for l in src]
    tag = "" if ref == DEV else r" {\color{dRed}(화면 앱 브랜치 " + ref + ")}"
    p = path.replace("_", r"\_")
    return ("\\codehead{" + p + ":" + (f"{a}" if a == b else f"{a}-{b}") + tag + "}\n"
            f"\\begin{{Verbatim}}[numbers=left,firstnumber={a},numbersep=5pt,fontsize=\\scriptsize,breaklines,breakanywhere,"
            "frame=lines,framerule=.4pt,framesep=4pt,rulecolor=\\color{dGray},numberblanklines=true,xleftmargin=18pt,baselinestretch=1.05]\n"
            + "\n".join(src) + "\n\\end{Verbatim}\n")
def draft(text):
    return ("\\begin{Verbatim}[fontsize=\\scriptsize,breaklines,frame=lines,framerule=.4pt,framesep=4pt,rulecolor=\\color{dGray},"
            "xleftmargin=4pt,baselinestretch=1.05]\n" + text.strip("\n") + "\n\\end{Verbatim}\n")
W, C, F, D, N, L = ("backend/device/screen_ws.py", "backend/contract/events.py", "backend/control/floor.py",
                    "backend/device/device_b.py", "backend/control/node.py", "backend/control/floor_link.py")
body = open(pathlib.Path(__file__).with_name("body.tex"), encoding="utf-8").read()
env = dict(code=code, draft=draft, W=W, C=C, F=F, D=D, N=N, L=L, FE=FE)
out, rest = [], body
while "@@" in rest:
    head, rest = rest.split("@@", 1)
    expr, rest = rest.split("@@", 1)
    out += [head, eval(expr, env)]
out.append(rest)
pathlib.Path(__file__).with_name("button-screen.tex").write_text("".join(out), encoding="utf-8")
