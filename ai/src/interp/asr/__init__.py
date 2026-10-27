"""ASR 래퍼 (말 → 글자). 계약 v2 2절."""
from .base import OnUtterance, Transcriber
from .factory import create_transcriber

__all__ = ["OnUtterance", "Transcriber", "create_transcriber"]
