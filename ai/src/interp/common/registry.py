"""엔진 이름 → 클래스. 무거운 라이브러리는 그 엔진을 고를 때만 import되도록 문자열로 등록한다."""
from __future__ import annotations

import importlib

from .errors import ConfigError


def load_class(registry: dict[str, str], name: str, kind: str) -> type:
    if name not in registry:
        raise ConfigError(f"알 수 없는 {kind} 엔진: {name} (가능: {', '.join(registry)})")
    module_name, _, attr = registry[name].partition(":")
    return getattr(importlib.import_module(module_name), attr)
