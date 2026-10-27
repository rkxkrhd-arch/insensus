"""설정 로더.

config/default.yaml 위에 프로필(mock, pi, pc …)을 차례로 덮고, 마지막으로 환경변수를 덮는다.
- 프로필 선택: load_config("pi") 또는 환경변수 INTERP_PROFILE=pi (쉼표로 여러 개)
- 값 덮어쓰기: INTERP__MT__ENGINE=gemma  →  mt.engine = "gemma"
"""
from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

import yaml

from .errors import ConfigError

# ai/src/interp/common/config.py → ai/
AI_ROOT = Path(__file__).resolve().parents[3]
CONFIG_DIR = AI_ROOT / "config"
ENV_PREFIX = "INTERP__"


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _read_yaml(path: Path) -> dict:
    if not path.is_file():
        raise ConfigError(f"설정 파일이 없습니다: {path}")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _env_overrides() -> dict:
    data: dict = {}
    for key, raw in os.environ.items():
        if not key.startswith(ENV_PREFIX):
            continue
        parts = key[len(ENV_PREFIX):].lower().split("__")
        node = data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = yaml.safe_load(raw)  # 숫자·불리언·null을 알맞은 타입으로
    return data


class Config:
    """점(.)으로 이어진 경로로 값을 읽는 읽기 전용 설정."""

    def __init__(self, data: dict | None = None):
        self._data = data or {}

    def get(self, path: str, default: Any = None) -> Any:
        node: Any = self._data
        for key in path.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def require(self, path: str) -> Any:
        value = self.get(path)
        if value is None:
            raise ConfigError(f"설정 값이 필요합니다: {path}")
        return value

    def path(self, path: str, default: str | None = None) -> Path | None:
        """경로 값을 절대 경로로 돌려준다. `~` 는 홈으로, 상대 경로는 ai/ 기준으로 푼다."""
        value = self.get(path, default)
        if value is None:
            return None
        p = Path(str(value)).expanduser()
        return p if p.is_absolute() else AI_ROOT / p

    def section(self, path: str) -> Config:
        value = self.get(path, {})
        return Config(value if isinstance(value, dict) else {})

    def with_overrides(self, override: dict) -> Config:
        return Config(_merge(self._data, override))

    def as_dict(self) -> dict:
        return copy.deepcopy(self._data)


def load_config(*profiles: str) -> Config:
    data = _read_yaml(CONFIG_DIR / "default.yaml")
    if not profiles:
        profiles = tuple(p.strip() for p in os.environ.get("INTERP_PROFILE", "").split(",") if p.strip())
    for profile in profiles:
        data = _merge(data, _read_yaml(CONFIG_DIR / f"{profile}.yaml"))
    return Config(_merge(data, _env_overrides()))
