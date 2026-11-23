"""Best-effort extraction of the first JSON object from a model answer."""

from __future__ import annotations

_FENCE = "```"


def _strip_code_fence(text: str) -> str:
    source = text.strip()
    if not source.startswith(_FENCE):
        return source
    newline = source.find("\n")
    if newline < 0:
        raise ValueError("The model answer contains an empty code fence.")
    source = source[newline + 1 :].strip()
    if source.endswith(_FENCE):
        source = source[: -len(_FENCE)].strip()
    return source


def _object_bounds(source: str) -> tuple[int, int]:
    start = source.find("{")
    if start < 0:
        raise ValueError("The model answer contains no JSON object.")
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(source)):
        char = source[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return start, index + 1
    raise ValueError("The model answer contains an unbalanced JSON object.")


def extract_json(text: str) -> str:
    """Return the first balanced JSON object found in ``text``.

    Models sometimes wrap JSON in a code fence or add a short sentence before
    it. Braces inside strings and escaped quotes are tracked so the object is
    cut at its real closing brace, not at the first ``}``.
    """
    if not isinstance(text, str):
        raise ValueError("The model answer is not text.")
    source = _strip_code_fence(text)
    start, end = _object_bounds(source)
    return source[start:end]
