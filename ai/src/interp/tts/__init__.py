"""TTS 래퍼 (글자 → 소리). 계약 v2 4절."""
from .base import Synthesizer
from .clauses import split_clauses
from .factory import create_synthesizer

__all__ = ["Synthesizer", "create_synthesizer", "split_clauses"]
