"""Hash-chained audit log helpers (D22, S53).

Each row commits to the previous hash: ``sha256(prev_hash + canonical_json(row
without hash))``. The genesis previous hash is 64 zeros. Verification is pure
and returns the first broken sequence number so the CLI and UI can point at it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from clinic_rag.domain.models import ChainStatus

GENESIS_HASH = "0" * 64


def canonical_json(value: Any) -> str:
    """Serialize a value deterministically for hashing."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def chain_hash(prev_hash: str, row: Mapping[str, Any]) -> str:
    """Return the row hash, excluding any existing ``hash`` field."""
    payload = {key: value for key, value in row.items() if key != "hash"}
    return hashlib.sha256((prev_hash + canonical_json(payload)).encode("utf-8")).hexdigest()


def verify_chain(rows: Sequence[Mapping[str, Any]]) -> ChainStatus:
    """Verify an audit chain and report the first tampered sequence number."""
    previous = GENESIS_HASH
    for row in rows:
        expected = chain_hash(previous, row)
        if row.get("prev_hash") != previous or row.get("hash") != expected:
            seq = row.get("seq")
            first_bad_seq = seq if isinstance(seq, int) else None
            return ChainStatus(ok=False, events=len(rows), first_bad_seq=first_bad_seq)
        previous = expected
    return ChainStatus(ok=True, events=len(rows), first_bad_seq=None)
