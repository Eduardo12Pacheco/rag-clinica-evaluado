"""Deterministic identifier helpers.

IDs are derived from content or from a stable string so two runs over the same
input produce the same chunk ids, slugs and vector table names.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_NON_ALNUM_UNDERSCORE = re.compile(r"[^a-z0-9]+")


def chunk_id(doc_id: str, version: int, ordinal: int, text: str) -> str:
    """Return ``"{doc_id}:v{version}:{ordinal:04d}:{sha1(text)[:8]}"`` (S11)."""
    digest = hashlib.sha1(text.encode("utf-8"), usedforsecurity=False).hexdigest()
    return f"{doc_id}:v{version}:{ordinal:04d}:{digest[:8]}"


def slugify(text: str) -> str:
    """Return a lowercase ASCII slug suitable for front-matter ids."""
    decomposed = unicodedata.normalize("NFKD", text)
    folded = "".join(char for char in decomposed if not unicodedata.combining(char))
    return _NON_ALNUM.sub("-", folded.lower()).strip("-")


def profile_slug(profile_id: str) -> str:
    """Return a SQLite-safe suffix for a ``vec_<slug>`` embedding profile table."""
    return _NON_ALNUM_UNDERSCORE.sub("_", profile_id.lower()).strip("_")
