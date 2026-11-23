"""Example 03: MCP client placeholder (replaced by the real client in T14).

Run with: ``uv run python examples/03_mcp_client.py``.
"""

from __future__ import annotations


def main() -> int:
    print("MCP client example: available after the MCP server task (T14).")
    print(
        "The server will expose: search_clinic_knowledge, answer_clinic_question, list_documents."
    )
    print("Until then, use the SDK (example 01) or the CLI: clinic-rag mcp config")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
