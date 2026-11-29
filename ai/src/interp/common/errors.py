"""AI 모듈이 밖으로 던지는 예외.

계약 v2 5절: 백엔드는 두 가지만 처리한다.
  NotReady      기다린다. 화면에 "준비 중"
  WrapperError  그 발화를 버리고 기록에 남긴다
아래 나머지는 전부 WrapperError 의 종류라서, 백엔드는 둘만 잡으면 된다.
"""


class InterpError(Exception):
    """AI 모듈 공통 오류."""


class ConfigError(InterpError):
    """설정 값이 잘못됨 (없는 엔진 이름, 경로 누락 등). 부팅 때 바로 드러난다."""


class NotReady(InterpError):
    """모델이 아직 올라오지 않았다 (load() 전이거나 로딩 중)."""


class WrapperError(InterpError):
    """처리 실패. 백엔드는 그 발화를 버리고 로그에 남긴다."""


class ModelLoadError(WrapperError):
    """모델 파일이 없거나 불러오지 못함."""


class UnsupportedLanguageError(WrapperError):
    """계약에 없는 언어."""


class InvalidInputError(WrapperError):
    """입력 형식 오류 (빈 글자, 읽을 수 없는 소리 등)."""


class EngineError(WrapperError):
    """모델 실행 중 오류."""
