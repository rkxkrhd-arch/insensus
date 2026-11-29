"""온디바이스 한↔영 통역 AI 모듈. 백엔드 ↔ 모델 래퍼 계약 v2(docs/model-wrapper-v2.md)의 "만드는 쪽".

백엔드가 쓰는 법 (같은 프로세스에서 import):

    from interp import load_config, create_transcriber, create_translator, create_synthesizer, Glossary
    from interp.errors import NotReady, WrapperError

    config = load_config("pi")                     # 또는 환경변수 INTERP_PROFILE=pi
    asr, mt, tts = create_transcriber(config), create_translator(config), create_synthesizer(config)
    for w in (asr, mt, tts):                       # 부팅 때 한 번. 백그라운드 스레드에서 돌려도 된다
        w.load()

    # 말하는 단말
    asr.start("ko", on_utterance)                  # on_utterance(Utterance(text, lang)) — 작업 스레드에서 불림
    asr.feed(pcm_block)  …                         # 16kHz·모노·int16, 20~30ms. 바로 돌아온다
    asr.stop()

    # 듣는 단말
    glossary = Glossary.load("glossary/glossary.yaml")
    for piece in mt.translate(text, "ko", "en", glossary): …   # 조각을 모아 구로 끊어 tts 에
    for pcm in tts.synthesize(clause, "en"): speaker.write(pcm)  # int16·모노·tts.samplerate
    mt.cancel(); tts.cancel()                      # 진행자가 끼어들면

모델 없이 흐름만 붙여 볼 때는 프로필 mock (전부 목 엔진).
"""
from .asr import Transcriber, create_transcriber
from .common import errors
from .common.config import Config, load_config
from .common.errors import NotReady, WrapperError
from .common.types import LANGS, SAMPLE_RATE, Lang, Utterance, other
from .mt import Glossary, Translator, create_translator
from .tts import Synthesizer, create_synthesizer

__version__ = "0.2.0"

__all__ = [
    "LANGS",
    "SAMPLE_RATE",
    "Config",
    "Glossary",
    "Lang",
    "NotReady",
    "Synthesizer",
    "Transcriber",
    "Translator",
    "Utterance",
    "WrapperError",
    "create_synthesizer",
    "create_transcriber",
    "create_translator",
    "errors",
    "load_config",
    "other",
]


def create_all(config: Config | None = None) -> tuple[Transcriber, Translator, Synthesizer]:
    """세 래퍼를 한 번에 만든다 (아직 load() 전)."""
    config = config or load_config()
    return create_transcriber(config), create_translator(config), create_synthesizer(config)
