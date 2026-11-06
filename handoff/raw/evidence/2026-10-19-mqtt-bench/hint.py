# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# try.py: gemma로 문장 하나를 번역하는 함수 만들기 (2단계)
#
# 참고 코드: ~/e111/bench/mt_smoke.py
#   다른 창에서 `less ~/e111/bench/mt_smoke.py`로 열어 두고 보면서 쓰면 편하다.
# 실행:
#   cd ~/e111/gemma-translator && venv/bin/python ~/e111/mine/try.py
#
# 목표
#   - load()                        : 모델을 한 번 올리고 엔진을 돌려준다
#   - translate(engine, text, src, dst) : 번역문(글자)만 돌려준다
#   - 맨 아래에서 두 문장을 번역해 찍는다. 모델 올리기는 한 번만.
#
# 아래 TODO를 위에서부터 차례로 채운다. HINT 줄은 다 쓰고 지워도 된다.


# ─── [1] 불러오기 ───────────────────────────────────────────
# TODO: import 두 줄
# HINT: gemma 라이브러리 이름은 litert_lm.
#       mt_smoke.py 맨 위 import 중에 번역에 꼭 필요한 건 litert_lm,
#       그리고 경로를 만들 때 쓰는 os 하나뿐이다. (json, time, resource, sys는 측정용)


# ─── [2] 모델 파일 위치 ─────────────────────────────────────
# TODO: MODEL에 모델 파일 경로를 넣는다
# HINT: mt_smoke.py의 `MODEL = ...` 줄. sys.argv 부분(인자로 받기)은 빼도 된다.
#       파일 위치: ~/.litert-lm/models/gemma4-e2b/model.litertlm
#       파이썬은 `~`를 홈 폴더로 알아듣지 못한다 → os.path.expanduser("~/...")로 감싼다.
MODEL = ...


# ─── [3] 언어 코드 → 프롬프트에 쓸 영어 이름 (그대로 둔다) ──────
LANG_NAME = {"ko": "Korean", "en": "English"}


# ─── [4] 모델 올리기 ───────────────────────────────────────
def load():
    # TODO: 엔진을 만들어 return 한다
    # HINT: mt_smoke.py main() 안의 `litert_lm.Engine(MODEL, backend=...)` 줄.
    #       backend는 CPU다: litert_lm.Backend.CPU()
    #       mt_smoke.py는 `with ... as engine:`로 썼다. with 블록이 끝나면 엔진이 닫힌다.
    #       여기서는 함수가 끝난 뒤에도 엔진을 계속 써야 하니 with 없이
    #       engine = ... 으로 만들고 return engine.
    # HINT: 앞뒤에 print("모델 올리는 중"), print("다 올림")을 넣어 두면
    #       "한 번만 올라가는지" 눈으로 확인할 수 있다.
    pass


# ─── [5] 문장 하나 번역 ─────────────────────────────────────
def translate(engine, text, src, dst):
    # (1) TODO: 시스템 프롬프트 만들기
    # HINT: mt_smoke.py CASES의 "Translate Korean to English. Output only the translation."
    #       Korean / English 자리에 LANG_NAME[src], LANG_NAME[dst]를 넣는다.
    #       f-string: f"Translate {...} to {...}. ..."

    # (2) TODO: 단어 고르는 방식 정하기          ← mt_smoke.py run_case() 첫 줄
    # HINT: litert_lm.SamplerConfig(top_k=1, seed=0)  (같은 입력이면 늘 같은 출력)

    # (3) TODO: 대화 열기                       ← run_case()의 with engine.create_conversation(...)
    # HINT: with engine.create_conversation(messages=[시스템 메시지], sampler_config=(2)) as conv:
    #       시스템 메시지 만들기: litert_lm.Message.system(프롬프트)

        # (4) TODO: 문장 보내고 조각 모으기     ← run_case()의 for 두 개
        # HINT: 이 부분은 (3)의 with 블록 "안쪽"이다. 들여쓰기 주의.
        #       out = [] 를 먼저 만든다.
        #       for chunk in conv.send_message_async(text):
        #           chunk["content"] 목록을 돌면서, type이 "text"인 항목의 "text"를 out에 append
        #       처음 한 번은 for 바로 아래에 print(chunk)를 넣어서 조각이 어떻게 생겼는지 직접 본다.
        #       mt_smoke.py의 time.perf_counter(), first, last 줄은 측정용이라 안 옮긴다.

    # (5) TODO: 조각을 이어 붙여 return         ← run_case()의 result = ... 줄
    # HINT: 목록의 글자들을 이어 붙이고 앞뒤 공백을 지운다: "".join(...).strip()
    #       돌려주는 것은 번역문 글자 하나. (mt_smoke.py처럼 딕셔너리 row를 만들지 않는다)
    pass


# ─── [6] 이 파일을 직접 실행했을 때만 ──────────────────────
if __name__ == "__main__":
    # TODO:
    #   1. engine = load()  ← 딱 한 번
    #   2. print(translate(engine, "오늘 회의는 세 시에 시작합니다.", "ko", "en"))
    #   3. print(translate(engine, "Where is the exit?", "en", "ko"))
    #
    # 통과 기준
    #   - 첫 번역이 Today's meeting starts at three o'clock.  (top_k=1이라 오전 결과와 글자까지 같다)
    #   - "모델 올리는 중"이 한 번만 찍힌다
    #   - INFO:, I0000 으로 시작하는 줄은 litert_lm 내부 로그라 무시한다
    #
    # 생각해 볼 것: 대화(conv)를 문장마다 새로 여는 이유는? (힌트: 오전에 찾은 128토큰 경계)
    pass
