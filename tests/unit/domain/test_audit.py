"""Tests for the hash-chained audit log helpers."""

from __future__ import annotations

import json
from typing import Any

from clinic_rag.domain.audit import canonical_json, chain_hash, verify_chain


def build_rows(n: int = 3) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    prev = "0" * 64
    for index in range(n):
        row: dict[str, Any] = {
            "seq": index + 1,
            "ts": f"2026-11-22T00:00:0{index}Z",
            "actor": "admin",
            "event": "ingest.document",
            "subject": f"doc-{index}",
            "data": {"n": index, "nested": {"a": [1, 2, 3]}},
            "prev_hash": prev,
        }
        digest = chain_hash(prev, row)
        row["hash"] = digest
        prev = digest
        rows.append(row)
    return rows


def test_canonical_json_is_sorted_and_compact() -> None:
    assert canonical_json({"b": 1, "a": "ñ"}) == '{"a":"ñ","b":1}'


def test_chain_hash_is_deterministic_and_depends_on_prev() -> None:
    row = {"seq": 1, "event": "x"}
    first = chain_hash("0" * 64, row)
    assert first == chain_hash("0" * 64, row)
    assert len(first) == 64
    assert first != chain_hash("1" * 64, row)


def test_verify_accepts_a_valid_chain() -> None:
    status = verify_chain(build_rows())
    assert status.ok is True
    assert status.events == 3
    assert status.first_bad_seq is None


def test_verify_empty_chain_is_ok() -> None:
    status = verify_chain([])
    assert status.ok is True
    assert status.events == 0


def test_flipping_a_content_field_points_to_that_row() -> None:
    rows = build_rows()
    rows[1]["actor"] = "tampered"
    status = verify_chain(rows)
    assert status.ok is False
    assert status.first_bad_seq == 2


def test_flipping_the_hash_field_points_to_that_row() -> None:
    rows = build_rows()
    rows[2]["hash"] = "f" * 64
    status = verify_chain(rows)
    assert status.ok is False
    assert status.first_bad_seq == 3


def test_flipping_prev_hash_points_to_that_row() -> None:
    rows = build_rows()
    rows[0]["prev_hash"] = "a" * 64
    status = verify_chain(rows)
    assert status.ok is False
    assert status.first_bad_seq == 1


def test_removing_a_row_breaks_the_chain_at_the_next_row() -> None:
    rows = build_rows()
    del rows[1]
    status = verify_chain(rows)
    assert status.ok is False
    assert status.first_bad_seq == 3


def test_data_is_compared_canonically() -> None:
    rows = build_rows()
    # Re-serialising the data dict with a different key order must not break the chain.
    rows[0]["data"] = json.loads(json.dumps({"nested": {"a": [1, 2, 3]}, "n": 0}))
    assert verify_chain(rows).ok is True
