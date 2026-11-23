"""Compile the agentic RAG LangGraph (D13, D14, S20, S31)."""

from __future__ import annotations

from functools import partial
from typing import Any, cast

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from clinic_rag.application.graph import nodes, routing
from clinic_rag.application.graph.deps import GraphDeps
from clinic_rag.application.graph.state import RagState


def _add_node(
    graph: StateGraph[RagState, None, RagState, RagState],
    name: str,
    node: Any,
) -> None:
    """Register a node; ``Any`` bridges LangGraph's protocol-based node overloads."""
    graph.add_node(name, cast(Any, node))


def build_graph(
    deps: GraphDeps,
    *,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
) -> CompiledStateGraph[RagState, None, RagState, RagState]:
    """Build and compile the full graph with bounded loops and fan-out."""
    graph: StateGraph[RagState, None, RagState, RagState] = StateGraph(RagState)
    _add_node(graph, "intake", nodes.make_intake(deps))
    _add_node(graph, "guard_input", nodes.make_guard_input(deps))
    _add_node(graph, "respond_policy", nodes.make_respond_policy(deps))
    _add_node(graph, "classify", nodes.make_classify(deps))
    _add_node(graph, "plan_queries", nodes.make_plan_queries(deps))
    _add_node(graph, "retrieve_one", nodes.make_retrieve_one(deps))
    _add_node(graph, "grade", nodes.make_grade(deps))
    _add_node(graph, "requery", nodes.make_requery(deps))
    _add_node(graph, "build_context", nodes.make_build_context(deps))
    _add_node(graph, "generate", nodes.make_generate(deps))
    _add_node(graph, "validate_citations", nodes.make_validate_citations(deps))
    _add_node(graph, "judge_groundedness", nodes.make_judge_groundedness(deps))
    _add_node(graph, "finalize", nodes.make_finalize(deps))
    _add_node(graph, "abstain", nodes.make_abstain(deps))

    graph.add_edge(START, "intake")
    graph.add_edge("intake", "guard_input")
    graph.add_conditional_edges(
        "guard_input",
        routing.route_after_guard,
        {"policy": "respond_policy", "continue": "classify"},
    )
    graph.add_conditional_edges(
        "classify",
        routing.route_after_classify,
        {"policy": "respond_policy", "abstain": "abstain", "plan_queries": "plan_queries"},
    )
    graph.add_conditional_edges("plan_queries", routing.route_after_plan, {"abstain": "abstain"})
    graph.add_edge("retrieve_one", "grade")
    graph.add_conditional_edges(
        "grade",
        partial(routing.route_after_grade, max_rounds=deps.settings.max_retrieval_rounds),
        {"build_context": "build_context", "requery": "requery", "abstain": "abstain"},
    )
    graph.add_conditional_edges("requery", routing.route_after_requery, {"abstain": "abstain"})
    graph.add_conditional_edges(
        "build_context",
        routing.route_after_context,
        {"generate": "generate", "abstain": "abstain"},
    )
    graph.add_conditional_edges(
        "generate",
        routing.route_after_generate,
        {"validate_citations": "validate_citations", "abstain": "abstain"},
    )
    graph.add_conditional_edges(
        "validate_citations",
        partial(
            routing.route_after_validation,
            available_judges=frozenset(kind.value for kind in deps.judges),
            max_attempts=deps.settings.max_generation_attempts,
        ),
        {
            "judge_groundedness": "judge_groundedness",
            "finalize": "finalize",
            "generate": "generate",
        },
    )
    graph.add_conditional_edges(
        "judge_groundedness",
        partial(routing.route_after_judge, max_attempts=deps.settings.max_generation_attempts),
        {"finalize": "finalize", "generate": "generate"},
    )
    graph.add_edge("respond_policy", END)
    graph.add_edge("abstain", END)
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=checkpointer)


def draw_mermaid(deps: GraphDeps) -> str:
    """Return the Mermaid rendering of the compiled graph (T11 CLI uses it)."""
    return str(build_graph(deps).get_graph().draw_mermaid())


def route_names() -> dict[str, Any]:
    """Expose the routing callables for documentation and tests."""
    return {
        "guard": routing.route_after_guard,
        "classify": routing.route_after_classify,
        "plan": routing.route_after_plan,
        "grade": routing.route_after_grade,
        "requery": routing.route_after_requery,
        "context": routing.route_after_context,
        "generate": routing.route_after_generate,
        "validation": routing.route_after_validation,
        "judge": routing.route_after_judge,
    }


__all__ = ["build_graph", "draw_mermaid", "route_names"]
