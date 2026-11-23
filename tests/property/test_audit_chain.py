"""Property tests for the hash-chained audit log (S53)."""

from __future__ import annotations

from typing import Any

from hypothesis import given
from hypothesis import strategies as st

from clinic_rag.domain.audit import chain_hash, verify_chain

json_scalars = st.none() | st.booleans() | st.integers() | st.text(max_size=20)
json_values = st.recursive(
    json_scalars,
    lambda children: (
        st.lists(children, max_size=3) | st.dictionaries(st.text(max_size=8), children, max_size=3)
    ),
    max_leaves=8,
)


@st.composite
def audit_rows(draw: st.DrawFn) -> list[dict[str, Any]]:
    count = draw(st.integers(min_value=0, max_value=6))
    rows: list[dict[str, Any]] = []
    previous = "0" * 64
    for index in range(count):
        row: dict[str, Any] = {
            "seq": index + 1,
            "ts": f"2026-11-22T00:00:0{index}Z",
            "actor": draw(st.text(min_size=1, max_size=8)),
            "event": draw(st.sampled_from(["ingest.document", "query.answered", "auth.login"])),
            "subject": draw(st.text(max_size=10)),
            "data": draw(json_values),
            "prev_hash": previous,
        }
        row["hash"] = chain_hash(previous, row)
        previous = row["hash"]
        rows.append(row)
    return rows


@given(rows=audit_rows())
def test_any_generated_chain_verifies(rows: list[dict[str, Any]]) -> None:
    status = verify_chain(rows)
    assert status.ok is True
    assert status.events == len(rows)
    assert status.first_bad_seq is None


@given(
    rows=audit_rows(),
    field=st.sampled_from(["actor", "event", "subject", "data", "hash", "prev_hash"]),
    new_value=json_values,
)
def test_flipping_any_field_breaks_the_chain_at_that_row(
    rows: list[dict[str, Any]], field: str, new_value: Any
) -> None:
    if not rows:
        return
    index = len(rows) // 2
    original = rows[index][field]
    if new_value == original:
        new_value = f"{original}-tampered"
    rows[index][field] = new_value
    status = verify_chain(rows)
    assert status.ok is False
    assert status.first_bad_seq == rows[index]["seq"]
