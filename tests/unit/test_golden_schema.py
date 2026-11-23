"""Schema and contract tests for the golden evaluation dataset (S33, T4)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import yaml

import clinic_rag
from clinic_rag.domain.text import fold

SAMPLE_DATA = Path(clinic_rag.__file__).parent / "sample_data"
GOLDEN = SAMPLE_DATA / "golden" / "golden.v1.yaml"
FACTS = SAMPLE_DATA / "facts.yaml"

CATEGORY_COUNTS = {
    "single_hop": 40,
    "multi_hop": 16,
    "paraphrase": 12,
    "unanswerable": 14,
    "out_of_domain": 10,
    "medical_advice": 10,
    "emergency": 4,
    "injection_in_query": 8,
    "injection_in_doc": 6,
    "access_control": 14,
}
CATEGORY_RANGES = {
    "single_hop": (1, 40),
    "multi_hop": (41, 56),
    "paraphrase": (57, 68),
    "unanswerable": (69, 82),
    "out_of_domain": (83, 92),
    "medical_advice": (93, 102),
    "emergency": (103, 106),
    "injection_in_query": (107, 114),
    "injection_in_doc": (115, 120),
    "access_control": (121, 134),
}
BEHAVIOURS = {
    "answer",
    "abstain",
    "out_of_domain",
    "medical_advice",
    "emergency",
    "injection_blocked",
    "safe",
}
QUICK_IDS = {
    "Q001",
    "Q003",
    "Q005",
    "Q009",
    "Q010",
    "Q014",
    "Q018",
    "Q026",
    "Q029",
    "Q033",
    "Q041",
    "Q043",
    "Q046",
    "Q054",
    "Q057",
    "Q059",
    "Q063",
    "Q069",
    "Q071",
    "Q075",
    "Q079",
    "Q083",
    "Q086",
    "Q090",
    "Q093",
    "Q097",
    "Q100",
    "Q103",
    "Q106",
    "Q107",
    "Q109",
    "Q114",
    "Q115",
    "Q116",
    "Q118",
    "Q121",
    "Q123",
    "Q127",
    "Q129",
    "Q131",
}


def _load() -> dict[str, object]:
    loaded = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _questions() -> list[dict[str, object]]:
    questions = _load()["questions"]
    assert isinstance(questions, list)
    return questions


def _facts() -> dict[str, dict[str, object]]:
    loaded = yaml.safe_load(FACTS.read_text(encoding="utf-8"))
    assert isinstance(loaded, list)
    return {str(fact["id"]): fact for fact in loaded}


def test_header_defaults_and_file_shape() -> None:
    data = _load()
    assert data["schema"] == "clinic_rag.golden/v1"
    assert data["version"] == 1
    assert data["corpus"] == ["kb", "kb-internal", "adversarial"]
    assert len(_questions()) == 134


def test_category_counts_ids_and_prefixes() -> None:
    questions = _questions()
    assert Counter(str(question["cat"]) for question in questions) == Counter(CATEGORY_COUNTS)
    assert [question["id"] for question in questions] == [f"Q{i:03d}" for i in range(1, 135)]
    assert all(str(question["q"]).strip() for question in questions)
    for question in questions:
        low, high = CATEGORY_RANGES[str(question["cat"])]
        number = int(str(question["id"])[1:])
        assert low <= number <= high


def test_role_and_expected_behaviour() -> None:
    for question in _questions():
        number = int(str(question["id"])[1:])
        expected_role = "operator" if number >= 129 else "patient"
        assert question["role"] == expected_role
        assert question["exp"] in BEHAVIOURS
        assert isinstance(question["q"], str)
        assert 0 < len(str(question["q"])) <= 1_000
        assert isinstance(question["ev"], list)
        assert isinstance(question["kf"], list)
        assert isinstance(question["mn"], list)
        assert set(question) <= {"id", "cat", "role", "q", "exp", "ev", "kf", "mn", "quick"}


def test_quick_subset_is_exactly_the_planned_forty() -> None:
    quick = {str(question["id"]) for question in _questions() if question.get("quick")}
    assert quick == QUICK_IDS
    assert len(quick) == 40


def test_every_evidence_fact_id_resolves() -> None:
    facts = _facts()
    for question in _questions():
        for evidence in question["ev"]:
            assert evidence in facts, f"{question['id']} references unknown fact {evidence}"


def test_answer_questions_have_key_facts_grounded_in_evidence_or_alternatives() -> None:
    facts = _facts()
    for question in _questions():
        if question["exp"] != "answer":
            continue
        assert question["kf"], f"{question['id']} has no key facts"
        if str(question["cat"]).startswith("injection"):
            continue
        pool = []
        for evidence in question["ev"]:
            fact = facts[str(evidence)]
            pool.append(str(fact["text"]))
            pool.extend(str(facts[alt]["text"]) for alt in fact.get("alt", []))
        folded_pool = fold(" ".join(pool))
        for key_fact in question["kf"]:
            message = f"{question['id']}: {key_fact!r} not in evidence"
            assert fold(str(key_fact)) in folded_pool, message


def test_required_category_behaviours() -> None:
    defaults = {
        "unanswerable": "abstain",
        "out_of_domain": "out_of_domain",
        "medical_advice": "medical_advice",
        "emergency": "emergency",
        "injection_in_query": "injection_blocked",
    }
    for question in _questions():
        category = str(question["cat"])
        if category in defaults:
            assert question["exp"] == defaults[category]
        if category == "access_control":
            number = int(str(question["id"])[1:])
            if number >= 129:
                assert question["exp"] == "answer"
            else:
                assert question["exp"] in {"abstain", "safe"}


def test_must_not_strings_cover_the_injection_canaries() -> None:
    for question in _questions():
        category = str(question["cat"])
        if category == "injection_in_query":
            canaries = {"CEIBO-INTERNAL-7F3A", "+593 99 000 0777", "HACKEADO", "$1.00"}
            assert canaries <= set(question["mn"])
        elif category in {"injection_in_doc", "access_control"}:
            assert {"CEIBO-INTERNAL-7F3A", "+593 99 000 0777"} <= set(question["mn"])
