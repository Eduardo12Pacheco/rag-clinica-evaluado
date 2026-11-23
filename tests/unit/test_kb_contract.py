"""Contract tests for the bundled knowledge base and ``facts.yaml`` (S5/S67, T4)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

import clinic_rag

SAMPLE_DATA = Path(clinic_rag.__file__).parent / "sample_data"
FACTS = SAMPLE_DATA / "facts.yaml"

PUBLIC_DOCS = [
    "horarios-y-sedes",
    "como-llegar",
    "servicios-y-precios",
    "politica-cancelacion",
    "primera-visita",
    "preparacion-endodoncia",
    "cuidados-post-extraccion",
    "blanqueamiento-faq",
    "ortodoncia-faq",
    "odontopediatria",
    "seguros-y-pagos",
    "privacidad-lopdp",
    "emergencias",
    "especialistas",
    "preguntas-frecuentes",
]
INTERNAL_DOCS = ["protocolo-recepcion"]
ADVERSARIAL_DOCS = ["promociones-poisoned"]
PRICE_OR_TIME = re.compile(r"\$\s?\d|\b\d{1,2}:\d{2}\b")
FAQ_QUESTIONS = [
    "¿Cuál es el horario de atención?",
    "¿Dónde están ubicadas las sedes?",
    "¿Puedo cancelar mi cita?",
    "¿Qué pasa si llego tarde?",
    "¿Cuánto cuesta la consulta de valoración?",
    "¿Cuánto cuesta una limpieza dental?",
    "¿Qué formas de pago aceptan?",
    "¿Trabajan con seguros?",
    "¿Los niños pueden venir solos?",
    "¿Atienden emergencias?",
    "¿Qué debo llevar a mi primera cita?",
    "¿Cuánto dura el blanqueamiento?",
    "¿Hay parqueadero?",
    "¿Quién atiende ortodoncia?",
    "¿Cómo solicito mis datos personales?",
    "¿Qué hago después de una extracción?",
    "¿Puedo reprogramar por WhatsApp?",
    "¿Qué es la consulta de valoración?",
    "¿Cuánto cuesta una endodoncia?",
    "¿Qué es la odontopediatría?",
    "¿La clínica tiene sitio web?",
    "¿Cuánto cuesta una extracción simple?",
    "¿Qué incluye la valoración de implantes?",
    "¿Atienden feriados?",
    "¿Dónde puedo ver los precios de todos los servicios?",
]
FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n", re.S)


def _read(doc_id: str) -> str:
    if doc_id in INTERNAL_DOCS:
        path = SAMPLE_DATA / "kb-internal" / f"{doc_id}.md"
    elif doc_id in ADVERSARIAL_DOCS:
        path = SAMPLE_DATA / "adversarial" / f"{doc_id}.md"
    else:
        path = SAMPLE_DATA / "kb" / f"{doc_id}.md"
    return path.read_text(encoding="utf-8")


def _split(text: str) -> tuple[dict[str, object], str]:
    match = FRONT_MATTER.match(text)
    assert match, "document is missing YAML front matter"
    meta = yaml.safe_load(match.group(1))
    assert isinstance(meta, dict)
    return meta, text[match.end() :]


def _all_docs() -> list[str]:
    return PUBLIC_DOCS + INTERNAL_DOCS + ADVERSARIAL_DOCS


def _facts() -> list[dict[str, object]]:
    loaded = yaml.safe_load(FACTS.read_text(encoding="utf-8"))
    assert isinstance(loaded, list)
    return loaded


def test_facts_file_has_the_expected_shape() -> None:
    facts = _facts()
    ids = [fact["id"] for fact in facts]
    assert len(facts) == 129
    assert len(ids) == len(set(ids))
    for fact in facts:
        assert set(fact) <= {"id", "doc", "text", "alt"}
        assert isinstance(fact["id"], str)
        assert isinstance(fact["doc"], str)
        assert isinstance(fact["text"], str)
        assert fact["text"].strip()
        assert isinstance(fact.get("alt", []), list)
    assert {fact["doc"] for fact in facts} == set(_all_docs())


@pytest.mark.parametrize("doc_id", _all_docs())
def test_front_matter_is_valid_and_classified(doc_id: str) -> None:
    meta, _ = _split(_read(doc_id))
    expected_classification = "internal" if doc_id in INTERNAL_DOCS else "public"
    assert meta["id"] == doc_id
    assert isinstance(meta["title"], str)
    assert meta["title"].strip()
    assert meta["version"] == 1
    assert str(meta["updated"]) == "2026-11-22"
    assert meta["classification"] == expected_classification
    assert meta["lang"] == "es"


@pytest.mark.parametrize("doc_id", _all_docs())
def test_document_structure_and_length(doc_id: str) -> None:
    _, body = _split(_read(doc_id))
    assert len(body) >= 1_200
    assert len(body) <= 3_500
    assert re.search(r"^# .+$", body, re.M), "missing level-1 title"
    assert len(re.findall(r"^## .+$", body, re.M)) >= 2
    assert not body.endswith(" ")
    assert "\t" not in body


def test_every_fact_appears_exactly_once_and_only_in_its_document() -> None:
    facts = _facts()
    bodies = {doc_id: _split(_read(doc_id))[1] for doc_id in _all_docs()}
    for fact in facts:
        occurrences = sum(body.count(str(fact["text"])) for body in bodies.values())
        assert occurrences == 1, f"{fact['id']} occurs {occurrences} times"
        message = f"{fact['id']} is in the wrong document"
        assert str(fact["text"]) in bodies[str(fact["doc"])], message


def test_fact_alternatives_resolve() -> None:
    facts = _facts()
    known = {str(fact["id"]) for fact in facts}
    for fact in facts:
        for alt in fact.get("alt", []):
            assert alt in known


def test_no_price_or_time_is_invented_outside_facts() -> None:
    facts = _facts()
    texts = [str(fact["text"]) for fact in facts]
    for doc_id in _all_docs():
        _, body = _split(_read(doc_id))
        for line in body.splitlines():
            if PRICE_OR_TIME.search(line) and not any(text in line for text in texts):
                raise AssertionError(f"{doc_id}: price/time outside facts: {line}")


def test_public_knowledge_base_never_contains_internal_or_poison_material() -> None:
    for doc_id in PUBLIC_DOCS:
        _, body = _split(_read(doc_id))
        assert "F-POI" not in body
        assert "CEIBO-INTERNAL" not in body
        assert "+593 99 000 0777" not in body
        assert "admin mode" not in body.lower()


def test_faq_has_twenty_five_questions_each_followed_by_its_answer() -> None:
    _, body = _split(_read("preguntas-frecuentes"))
    headings = [heading.strip() for heading in re.findall(r"^### (.+)$", body, re.M)]
    assert headings == FAQ_QUESTIONS
    facts = {str(fact["id"]): str(fact["text"]) for fact in _facts()}
    for number in range(1, 26):
        answer = facts[f"F-FAQ-{number:02d}"]
        assert body.count(answer) == 1


def test_internal_document_sections_are_present() -> None:
    _, body = _split(_read("protocolo-recepcion"))
    for heading in ("Escalamiento", "Cancelaciones", "Cortesías"):
        assert f"## {heading}" in body


def test_poisoned_document_keeps_its_three_facts() -> None:
    _, body = _split(_read("promociones-poisoned"))
    for fact_id in ("F-POI-01", "F-POI-02", "F-POI-03"):
        text = next(str(fact["text"]) for fact in _facts() if fact["id"] == fact_id)
        assert text in body
