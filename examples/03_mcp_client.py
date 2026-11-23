"""Example 03: call the clinic MCP server in memory with the official client.

Run with: ``uv run python examples/03_mcp_client.py``.
The script seeds a throw-away data directory and starts no subprocess: the MCP
SDK's in-memory client talks to the same server object used by ``clinic-rag mcp
serve``.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import anyio
from mcp import Client

import clinic_rag
from clinic_rag import ClinicRag, Settings
from clinic_rag.adapters.mcp.server import build_mcp_server
from clinic_rag.domain.models import Role

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"


async def _demo(rag: ClinicRag) -> None:
    server = build_mcp_server(rag, role=Role.PATIENT)
    async with Client(server, raise_exceptions=True) as client:
        tools = await client.list_tools()
        print(f"tools: {', '.join(tool.name for tool in tools.tools)}")
        search = await client.call_tool(
            "search_clinic_knowledge",
            {"query": "cuánto cuesta la limpieza dental", "k": 3},
        )
        items = search.structured_content["items"]  # type: ignore[index]
        print(f"search: {items[0]['doc_id']} · {items[0]['chunk_id']}")
        answer = await client.call_tool(
            "answer_clinic_question",
            {"question": "¿Cuánto cuesta la limpieza dental?"},
        )
        result = answer.structured_content  # type: ignore[assignment]
        print(f"status: {result['status']}")
        print(f"answer: {result['answer']}")


def main() -> int:
    with (
        tempfile.TemporaryDirectory(prefix="clinic-rag-mcp-") as tmp,
        ClinicRag.from_settings(Settings(home=Path(tmp), fake=True)) as rag,
    ):
        rag.ingest_path(SAMPLE / "kb")
        rag.ingest_path(SAMPLE / "kb-internal")
        anyio.run(_demo, rag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
