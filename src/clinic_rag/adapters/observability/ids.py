"""Time-ordered run identifiers (D43)."""

from __future__ import annotations

import secrets
import time

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _encode(value: int, length: int) -> str:
    chars = ["0"] * length
    for index in range(length - 1, -1, -1):
        chars[index] = _ALPHABET[value % 32]
        value //= 32
    return "".join(chars)


class UlidLikeIds:
    """Generate ``run_`` ids: 10 time-ordered base32 chars + 6 random chars."""

    def new_run_id(self) -> str:
        """Return a new run id, sortable by creation time."""
        millis = int(time.time() * 1000)
        time_part = _encode(millis, 10)
        random_part = "".join(secrets.choice(_ALPHABET) for _ in range(6))
        return f"run_{time_part}{random_part}"


__all__ = ["UlidLikeIds"]
