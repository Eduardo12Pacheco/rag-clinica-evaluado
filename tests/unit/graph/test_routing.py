"""Pure routing decisions of the agentic graph (D14)."""

from __future__ import annotations

from clinic_rag.application.graph import routing


def _state(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "options": {"judge": "deterministic", "context_k": 5},
        "sub_queries": ["q1"],
        "retrieval_round": 0,
        "retrieved": [],
        "grades": {},
        "context": [],
        "generation_attempt": 1,
        "citation_report": {"valid": True},
        "judge_verdicts": [],
    }
    base.update(overrides)
    return base


def test_guard_and_classify_short_circuits() -> None:
    assert routing.route_after_guard(_state(guard={"action": "pass"})) == "continue"
    assert routing.route_after_guard(_state(guard={"action": "injection"})) == "policy"
    assert (
        routing.route_after_classify(_state(classification={"domain": "out_of_domain"})) == "policy"
    )
    assert routing.route_after_classify(_state(classification={"medical_advice": True})) == "policy"
    assert routing.route_after_classify(_state(error_reason="llm_protocol")) == "abstain"
    assert (
        routing.route_after_classify(_state(classification={"domain": "in_domain"}))
        == "plan_queries"
    )


def test_grade_routes_to_context_when_every_sub_query_is_covered() -> None:
    state = _state(
        retrieved=[
            {"chunk_id": "a", "source_query": "q1"},
            {"chunk_id": "b", "source_query": "q2"},
        ],
        sub_queries=["q1", "q2"],
        grades={"a": True, "b": True},
    )

    assert routing.route_after_grade(state) == "build_context"


def test_grade_re_queries_while_rounds_remain() -> None:
    state = _state(
        retrieved=[{"chunk_id": "a", "source_query": "q1"}],
        grades={"a": False},
        retrieval_round=0,
    )

    assert routing.route_after_grade(state) == "requery"


def test_grade_uses_partial_context_on_the_last_round_with_some_evidence() -> None:
    state = _state(
        retrieved=[{"chunk_id": "a", "source_query": "q1"}],
        sub_queries=["q1", "q2"],
        grades={"a": True},
        retrieval_round=2,
    )

    assert routing.route_after_grade(state) == "build_context"


def test_grade_abstains_on_the_last_round_without_evidence() -> None:
    state = _state(
        retrieved=[{"chunk_id": "a", "source_query": "q1"}],
        grades={"a": False},
        retrieval_round=2,
    )

    assert routing.route_after_grade(state) == "abstain"
    assert routing.route_after_grade(_state(error_reason="budget")) == "abstain"


def test_context_and_generation_routes() -> None:
    assert routing.route_after_context(_state(context=[])) == "abstain"
    assert routing.route_after_context(_state(context=[{"n": 1}])) == "generate"
    assert routing.route_after_generate(_state(error_reason="llm_protocol")) == "abstain"
    assert routing.route_after_generate(_state()) == "validate_citations"


def test_validation_routes_through_the_configured_judge_and_regeneration() -> None:
    judges = frozenset({"deterministic", "llm"})
    valid_llm = _state(citation_report={"valid": True}, options={"judge": "llm"})
    valid_det = _state(citation_report={"valid": True}, options={"judge": "deterministic"})
    disabled = _state(citation_report={"valid": True}, options={"judge": "off"})
    assert (
        routing.route_after_validation(valid_llm, available_judges=judges) == "judge_groundedness"
    )
    assert (
        routing.route_after_validation(valid_det, available_judges=judges) == "judge_groundedness"
    )
    assert routing.route_after_validation(valid_llm, available_judges=frozenset()) == "finalize"
    assert routing.route_after_validation(disabled, available_judges=judges) == "finalize"
    assert (
        routing.route_after_validation(
            _state(citation_report={"valid": False}, generation_attempt=1)
        )
        == "generate"
    )
    assert (
        routing.route_after_validation(
            _state(citation_report={"valid": False}, generation_attempt=2)
        )
        == "finalize"
    )


def test_judge_can_only_remove_support() -> None:
    supported = _state(judge_verdicts=[{"index": 0, "supported": True}])
    unsupported = _state(judge_verdicts=[{"index": 0, "supported": False}])

    assert routing.route_after_judge(supported) == "finalize"
    assert routing.route_after_judge(unsupported) == "generate"
    exhausted = _state(judge_verdicts=[{"index": 0, "supported": False}], generation_attempt=2)
    assert routing.route_after_judge(exhausted) == "finalize"


def test_fan_out_sends_one_packet_per_sub_query() -> None:
    sends = routing.fan_out(_state(sub_queries=["q1", "q2"], role="patient"))

    assert len(sends) == 2
    assert [send.arg["query"] for send in sends] == ["q1", "q2"]
    assert all(send.node == "retrieve_one" for send in sends)
