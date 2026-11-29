# 콘솔에 찍는 글이 윈도에서 예외를 일으키지 않는지 본다 (S15P31E111-147)
#
# 돌려 보기
#   .venv\Scripts\python -m pytest backend\device\tests\test_console_text.py -q
#
# 왜 파일을 따로 뺐나
#   이건 한 모듈의 규칙이 아니라 **device/ 전부에 걸리는 규칙**이다. audio_out 의 시험에
#   끼워 넣으면 audio_out 만 보게 되는데, 그러면 「고칠 것이 거기뿐」이 아니라
#   「거기만 봤다」가 된다 — 시험이 덮는 범위를 고칠 자리에 맞춰 좁힌 꼴이다.
#   (MR !66 리뷰 2026-10-31 에서 audio_in·audio_out 둘을 고치고 gpio_led 를 남겨 뒀다가
#    되돌린 자리다. 세 번째가 있었다는 것을 범위를 넓히고 나서야 봤다.)
#
# ⚠️ print 만 본다. 로그는 핸들러가 받아서 처리하므로 같은 규칙이 아니다.

import ast
from pathlib import Path

import pytest

DEVICE_DIR = Path(__file__).resolve().parents[1]
MODULES = sorted(p for p in DEVICE_DIR.glob("*.py") if p.name != "__init__.py")

# 윈도 콘솔의 기본 코드 페이지. 파이썬이 여기로 내보내다 못 찍는 글자를 만나면
# UnicodeEncodeError 로 **프로그램이 통째로 멈춘다.**
CONSOLE_ENCODING = "cp949"


def _print_literals(tree: ast.AST):
    """print(...) 안에 든 글자 조각을 (줄 번호, 글) 로 내놓는다. f-string 안엣것도 센다."""
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "print"):
            continue
        for 조각 in ast.walk(node):
            if isinstance(조각, ast.Constant) and isinstance(조각.value, str):
                yield 조각.lineno, 조각.value


@pytest.mark.parametrize("module", MODULES, ids=lambda p: p.name)
def test_print_하는_글을_윈도_콘솔이_찍을_수_있다(module: Path):
    # ⚠️ 진짜 윈도 콘솔에서는 예외가 안 난다. **출력을 파이프나 파일로 돌릴 때** 난다 —
    # 그래서 손으로 돌려 보는 동안에는 멀쩡해 보인다 (MR !66 리뷰 2026-10-31).
    # 걸린 것: ⚠️(U+26A0) · em dash(U+2014). 둘 다 글을 꾸미려고 넣은 글자다.
    못_찍는_것 = []
    for 줄, 글 in _print_literals(ast.parse(module.read_text(encoding="utf-8"))):
        나쁜_글자 = sorted({c for c in 글 if not _찍히나(c)})
        if 나쁜_글자:
            보임 = " ".join(f"{c!r}(U+{ord(c):04X})" for c in 나쁜_글자)
            못_찍는_것.append(f"  {module.name}:{줄}  {보임}  in {글[:50]!r}")
    assert not 못_찍는_것, (
        f"{CONSOLE_ENCODING} 로 못 찍는 글자가 print 에 있다. 윈도에서 여기서 멈춘다:\n"
        + "\n".join(못_찍는_것)
    )


def _찍히나(글자: str) -> bool:
    try:
        글자.encode(CONSOLE_ENCODING)
    except UnicodeEncodeError:
        return False
    return True


def test_볼_모듈을_실제로_찾았다():
    # ⚠️ glob 이 빈 손으로 돌아오면 위 시험이 **아무것도 안 보고 통과한다.**
    # 「0 은 결과가 아니라 질문이다」 (CLAUDE.md 9절).
    이름 = {p.name for p in MODULES}
    assert {"audio_in.py", "audio_out.py", "gpio_in.py", "gpio_led.py", "log_gate.py"} <= 이름
