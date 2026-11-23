"""Robust JSON extraction from model prose and code fences (D12)."""

from __future__ import annotations

import json

import pytest

from clinic_rag.adapters.llm.json_utils import extract_json


def test_plain_json_object() -> None:
    assert extract_json('{"a": 1}') == '{"a": 1}'


def test_code_fenced_json_is_accepted() -> None:
    raw = '```json\n{"answer": "La limpieza cuesta $40.00 [1]."}\n```'
    assert extract_json(raw) == '{"answer": "La limpieza cuesta $40.00 [1]."}'


def test_leading_prose_and_trailing_prose_are_dropped() -> None:
    raw = 'Aquí está: {"a": {"b": 2}} — eso es todo.'
    assert extract_json(raw) == '{"a": {"b": 2}}'


def test_braces_inside_strings_do_not_close_the_object() -> None:
    raw = '{"text": "usa { y } y \\" comillas", "n": 1}'
    assert extract_json(raw) == raw


def test_nested_objects_and_arrays() -> None:
    raw = '{"verdicts": [{"index": 0, "supported": true}]}'
    assert extract_json(raw) == raw


@pytest.mark.parametrize(
    "raw",
    ["", "no json here", "```json\n```", "{unbalanced"],
)
def test_structurally_invalid_content_raises_value_error(raw: str) -> None:
    with pytest.raises(ValueError, match=r"JSON object|code fence"):
        extract_json(raw)


def test_balanced_but_invalid_json_is_surfaced_by_parsing() -> None:
    extracted = extract_json('{"a": }')
    with pytest.raises(ValueError, match="Expecting"):
        json.loads(extracted)


def test_escaped_backslash_before_quote_is_handled() -> None:
    raw = r'{"path": "C:\\temp\\", "ok": true}'
    assert extract_json(raw) == raw
