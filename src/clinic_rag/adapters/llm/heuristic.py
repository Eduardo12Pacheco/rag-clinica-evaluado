"""Deterministic heuristic chat model for the fake profile and CI (D29).

The model is not an LLM: it parses the JSON payload of every task and applies
documented lexical rules (domain lexicon, IDF-weighted relevance, extractive
generation). It exists to gate pipeline regressions and safety invariants in CI
with byte-stable output; its numbers are never quality evidence for the RAG
product. The synonym table emulates an LLM rewrite and is tuned on the same
golden set, so paraphrase-category results are an upper bound.
"""

from __future__ import annotations

import json
import math
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from clinic_rag.adapters.llm.scripted import estimate_tokens
from clinic_rag.application.graph.schemas import (
    ClassifyOut,
    GenerateOut,
    GradeItem,
    GradeOut,
    GroundednessVerdictOut,
    JudgeAnswerOut,
    JudgeGroundednessOut,
    RequeryOut,
    RewriteOut,
)
from clinic_rag.application.ports import JsonRequest, JsonResult, LlmTask
from clinic_rag.domain.guardrails import guard_input
from clinic_rag.domain.messages import MSG_ABSTAIN
from clinic_rag.domain.models import GuardAction, Role, TokenUsage
from clinic_rag.domain.text import analyze, content_tokens, fold, sentences

DOMAIN_LEXICON: frozenset[str] = frozenset(
    """
    clinica dental dentista odontologo odontologa odontologia odontopediatria
    diente dientes muela muelas encia encias boca sonrisa cita citas agendar
    agenda reprogramar cancelar turno consulta valoracion limpieza profilaxis
    restauracion resina extraccion endodoncia ortodoncia brackets frenos
    periodoncia implante implantes blanqueamiento tratamiento tratamientos
    radiografia radiografias precio precios costo costos tarifa pago pagos pagar
    efectivo tarjeta tarjetas transferencia factura seguro seguros reembolso
    aseguradora horario horarios atienden atiende atencion abren abre cierran
    cierra sede sedes urdesa samborondon ceibo direccion ubicacion llegar
    estacionar estacionamiento parqueadero whatsapp recepcion paciente pacientes
    doctora doctor dra dr especialista especialistas profesional profesionales
    emergencia emergencias privacidad datos lopdp menores ninos nino nina hijo
    hija representante legal gasa anestesia protocolo documento descuento
    descuentos cortesia
    """.split()  # noqa: SIM905 - matches the D29 surface list line by line
)

SYNONYMS: Mapping[str, str] = {
    "frenos": "ortodoncia brackets",
    "sale": "cuesta precio",
    "cobran": "cuesta precio",
    "turno": "cita",
    "muela": "diente extraccion",
    "sacar": "extraccion",
    "sacarme": "extraccion",
    "abren": "horario atencion",
    "cierran": "horario",
    "estaciono": "parqueadero estacionamiento",
    "estacionar": "parqueadero estacionamiento",
    "visa": "tarjeta",
    "mastercard": "tarjeta",
    "dentista": "odontologo especialista",
    "ninos": "odontopediatria menores",
    "blancos": "blanqueamiento",
    "arreglar": "restauracion",
    "numero": "telefono whatsapp",
    "puntos": "gasa",
}

_INTERROGATIVES = frozenset(
    {
        "cuanto",
        "cuanta",
        "cuantos",
        "cuantas",
        "cual",
        "cuales",
        "que",
        "donde",
        "cuando",
        "como",
        "quien",
        "puedo",
        "hay",
        "tiene",
        "aceptan",
        "atienden",
    }
)
_AND_INTERROGATIVE = re.compile(r"\s+y\s+", re.IGNORECASE)
_NEXT_WORD = re.compile(r"[^\W_]+")
_CITATION_MARKER = re.compile(r"\[\d{1,2}(?:\s*,\s*\d{1,2})*\]")
_NUMBER = re.compile(r"\$?\d+(?:[.,:]\d+)*%?")
_TERMINAL = ".!?"
MIN_HISTORY_CONTENT_TOKENS = 3
REDUNDANT_NUMBER_JACCARD = 0.6
REDUNDANT_TEXT_JACCARD = 0.8


class DocumentFrequencySource(Protocol):
    """The slice of ``RetrievalService`` the heuristic model needs."""

    def document_frequency(self, token: str) -> int:
        """Return the number of chunks containing ``token``."""
        ...

    def doc_count(self) -> int:
        """Return the number of indexed chunks."""
        ...


@dataclass(frozen=True)
class HeuristicConfig:
    """Tunable constants of the deterministic fake profile."""

    tau_rel: float = 0.50
    max_generation_sentences: int = 3
    generation_ratio: float = 0.3
    max_sentences_per_chunk: int = 2
    judge_coverage: float = 0.8


def _domain_stems() -> frozenset[str]:
    stems: set[str] = set()
    for word in DOMAIN_LEXICON:
        stems.update(analyze(word))
    return frozenset(stems)


DOMAIN_STEMS = _domain_stems()


def _idf(token: str, retrieval: DocumentFrequencySource | None) -> float:
    if retrieval is None:
        return 1.0
    count = max(1, retrieval.doc_count())
    return math.log(1 + count / (1 + retrieval.document_frequency(token)))


def _weighted_coverage(
    question_tokens: Sequence[str],
    text: str,
    retrieval: DocumentFrequencySource | None,
) -> float:
    tokens = list(dict.fromkeys(question_tokens))
    if not tokens:
        return 0.0
    weights = {token: _idf(token, retrieval) for token in tokens}
    total = sum(weights.values())
    if total <= 0:
        return 0.0
    present = set(analyze(text))
    return sum(weights[token] for token in tokens if token in present) / total


def _digits(text: str) -> set[str]:
    return {re.sub(r"\D", "", match) for match in _NUMBER.findall(text)}


def _sentence_signature(sentence: str) -> tuple[frozenset[str], frozenset[str]]:
    return frozenset(analyze(sentence)), frozenset(_digits(sentence))


def _jaccard(left: frozenset[str], right: frozenset[str]) -> float:
    if not left and not right:
        return 1.0
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def _redundant(
    signature: tuple[frozenset[str], frozenset[str]],
    seen: Sequence[tuple[frozenset[str], frozenset[str]]],
) -> bool:
    """Near-duplicate sentences from different chunks must not repeat a fact.

    Same numeric facts (e.g. ``45 minutos, $40.00``) are redundant from 0.6
    token Jaccard; number-free paraphrases need 0.8 to avoid dropping a
    different service that happens to share wording.
    """
    tokens, numbers = signature
    if not tokens:
        return False
    for other_tokens, other_numbers in seen:
        if (
            numbers
            and numbers == other_numbers
            and _jaccard(tokens, other_tokens) >= REDUNDANT_NUMBER_JACCARD
        ):
            return True
        if (
            not numbers
            and not other_numbers
            and _jaccard(tokens, other_tokens) >= REDUNDANT_TEXT_JACCARD
        ):
            return True
    return False


def _next_word(after: str) -> str:
    match = _NEXT_WORD.search(after)
    return match.group(0) if match else ""


def split_subqueries(question: str) -> list[str]:
    """Split a question at ``?`` boundaries and at ``y`` + interrogative (D29)."""
    pieces: list[str] = []
    for chunk in re.split(r"(?<=\?)\s+", question.strip()):
        start = 0
        for match in _AND_INTERROGATIVE.finditer(chunk):
            following = fold(_next_word(chunk[match.end() :]))
            if following not in _INTERROGATIVES:
                continue
            candidate = chunk[start : match.start()].strip()
            if candidate:
                pieces.append(candidate)
            start = match.end()
        tail = chunk[start:].strip()
        if tail:
            pieces.append(tail)
    if not pieces:
        pieces = [question.strip()]
    return [piece for piece in pieces if piece][:3]


def _cite(sentence: str, number: int) -> str:
    cleaned = sentence.strip()
    if cleaned and cleaned[-1] in _TERMINAL:
        return f"{cleaned[:-1]} [{number}]{cleaned[-1]}"
    return f"{cleaned} [{number}]."


class HeuristicChatModel:
    """Deterministic, schema-valid chat model implementing ``ChatModelPort``."""

    def __init__(
        self,
        retrieval: DocumentFrequencySource | None = None,
        *,
        config: HeuristicConfig | None = None,
        name: str = "heuristic",
    ) -> None:
        self.retrieval = retrieval
        self.config = config or HeuristicConfig()
        self._name = name

    @property
    def name(self) -> str:
        """Name shown in traces."""
        return self._name

    def complete_json(self, request: JsonRequest[Any]) -> JsonResult[Any]:
        """Dispatch on the task and return a validated deterministic payload."""
        started = time.perf_counter()
        handlers: dict[LlmTask, Callable[[JsonRequest[Any]], Mapping[str, Any]]] = {
            LlmTask.CLASSIFY: self._classify,
            LlmTask.REWRITE: self._rewrite,
            LlmTask.GRADE: self._grade,
            LlmTask.REQUE: self._requery,
            LlmTask.GENERATE: self._generate,
            LlmTask.JUDGE_GROUNDEDNESS: self._judge_groundedness,
            LlmTask.JUDGE_ANSWER: self._judge_answer,
        }
        payload = handlers[request.task](request)
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        value = request.schema.model_validate(payload)
        prompt_text = f"{request.system}\n{json.dumps(request.user_json, ensure_ascii=False)}"
        usage = TokenUsage(
            prompt=estimate_tokens(prompt_text),
            completion=estimate_tokens(raw),
        )
        latency_ms = (time.perf_counter() - started) * 1000.0
        return JsonResult(value=value, usage=usage, latency_ms=latency_ms, raw=raw)

    # ------------------------------------------------------------------- tasks
    def _classify(self, request: JsonRequest[Any]) -> Mapping[str, Any]:
        question = str(request.user_json.get("question") or "")
        domain = bool(set(analyze(question)) & DOMAIN_STEMS)
        outcome = guard_input(question, Role.PATIENT)
        return ClassifyOut(
            domain="in_domain" if domain else "out_of_domain",
            medical_advice=outcome.action is GuardAction.MEDICAL,
            emergency=outcome.action is GuardAction.EMERGENCY,
            needs_decomposition=len(split_subqueries(question)) > 1,
        ).model_dump(mode="json")

    def _rewrite(self, request: JsonRequest[Any]) -> Mapping[str, Any]:
        question = str(request.user_json.get("question") or "").strip()
        history = request.user_json.get("history") or []
        standalone = question
        if history and len(content_tokens(question)) < MIN_HISTORY_CONTENT_TOKENS:
            last = history[-1] if isinstance(history[-1], dict) else {}
            previous = str(last.get("question") or last.get("answer") or "")
            prefix = " ".join(content_tokens(previous))
            if prefix:
                standalone = f"{prefix} {question}".strip()
        queries = split_subqueries(question)
        return RewriteOut(standalone_query=standalone or question, sub_queries=queries).model_dump(
            mode="json"
        )

    def _grade(self, request: JsonRequest[Any]) -> Mapping[str, Any]:
        question = str(request.user_json.get("question") or "")
        tokens = analyze(question)
        grades = []
        for item in request.user_json.get("chunks") or []:
            if not isinstance(item, dict):
                continue
            text = str(item.get("text") or "")
            score = _weighted_coverage(tokens, text, self.retrieval)
            grades.append(
                GradeItem(
                    chunk_id=str(item.get("chunk_id") or ""),
                    relevant=score >= self.config.tau_rel,
                    reason=f"coverage={score:.3f}",
                )
            )
        return GradeOut(grades=grades).model_dump(mode="json")

    def _requery(self, request: JsonRequest[Any]) -> Mapping[str, Any]:
        queries = []
        for raw in request.user_json.get("queries") or []:
            query = str(raw).strip()
            folded = fold(query)
            expansions = [value for key, value in SYNONYMS.items() if key in folded]
            enriched = " ".join([query, *expansions]).strip()
            queries.append(enriched or query)
        return RequeryOut(queries=queries[:3]).model_dump(mode="json")

    def _generate(self, request: JsonRequest[Any]) -> Mapping[str, Any]:
        question = str(request.user_json.get("question") or "")
        tokens = analyze(question)
        feedback = request.user_json.get("feedback") or {}
        dropped = {
            _CITATION_MARKER.sub(" ", str(entry.get("text") or "")).strip()
            for entry in feedback.get("unsupported") or []
            if isinstance(entry, dict)
        }
        candidates: list[tuple[float, int, int, int, str]] = []
        for rank, item in enumerate(request.user_json.get("context") or []):
            if not isinstance(item, dict):
                continue
            number = int(item.get("n", rank + 1))
            text = str(item.get("text") or "")
            for position, sentence in enumerate(sentences(text)):
                if sentence.lstrip().startswith("#"):
                    continue
                if any(
                    dropped_sentence and dropped_sentence in sentence
                    for dropped_sentence in dropped
                ):
                    continue
                score = _weighted_coverage(tokens, sentence, self.retrieval)
                candidates.append((score, rank, position, number, sentence))
        if not candidates:
            return GenerateOut(answer=MSG_ABSTAIN).model_dump(mode="json")
        best = max(candidate[0] for candidate in candidates)
        threshold = best * self.config.generation_ratio
        selected: list[tuple[float, int, int, int, str]] = []
        per_chunk: dict[int, int] = {}
        for candidate in sorted(candidates, key=lambda item: (-item[0], item[1], item[2])):
            score, _rank, _position, number, _sentence = candidate
            if score < threshold or len(selected) >= self.config.max_generation_sentences:
                break
            if per_chunk.get(number, 0) >= self.config.max_sentences_per_chunk:
                continue
            per_chunk[number] = per_chunk.get(number, 0) + 1
            selected.append(candidate)
        # A fact can appear in several retrieved chunks; keep the sentence from the
        # best-ranked chunk and drop near-duplicates from the rest of the answer.
        deduped: list[tuple[float, int, int, int, str]] = []
        signatures: list[tuple[frozenset[str], frozenset[str]]] = []
        for candidate in sorted(selected, key=lambda item: (item[1], item[2])):
            signature = _sentence_signature(candidate[4])
            if _redundant(signature, signatures):
                continue
            signatures.append(signature)
            deduped.append(candidate)
        cited = [
            (rank, position, _cite(sentence, number))
            for _score, rank, position, number, sentence in deduped
        ]
        cited.sort(key=lambda item: (item[0], item[1]))
        return GenerateOut(answer=" ".join(part for _, _, part in cited)).model_dump(mode="json")

    def _judge_groundedness(self, request: JsonRequest[Any]) -> Mapping[str, Any]:
        verdicts: list[GroundednessVerdictOut] = []
        for item in request.user_json.get("sentences") or []:
            if not isinstance(item, dict):
                continue
            text = str(item.get("text") or "")
            cited = " ".join(str(part) for part in item.get("cited_texts") or [])
            score = _weighted_coverage(analyze(text), cited, None)
            numbers_ok = _digits(text) <= _digits(cited)
            supported = score >= self.config.judge_coverage and numbers_ok
            verdicts.append(
                GroundednessVerdictOut(
                    index=int(item.get("index", len(verdicts))),
                    supported=supported,
                    reason="" if supported else "deterministic_judge",
                )
            )
        return JudgeGroundednessOut(verdicts=verdicts).model_dump(mode="json")

    def _judge_answer(self, request: JsonRequest[Any]) -> Mapping[str, Any]:
        answer = fold(str(request.user_json.get("answer") or ""))
        key_facts = [str(fact) for fact in request.user_json.get("key_facts") or []]
        present = [fact for fact in key_facts if fold(fact) in answer]
        completeness = len(present) / len(key_facts) if key_facts else 0.0
        return JudgeAnswerOut(
            correct=bool(key_facts) and len(present) == len(key_facts),
            completeness=completeness,
            reason="key_fact_coverage",
        ).model_dump(mode="json")


def build_heuristic_chat(
    retrieval: DocumentFrequencySource | None = None,
    *,
    config: HeuristicConfig | None = None,
) -> HeuristicChatModel:
    """Build the deterministic fake chat model (used by the factory)."""
    return HeuristicChatModel(retrieval, config=config)


__all__ = [
    "DOMAIN_STEMS",
    "SYNONYMS",
    "HeuristicChatModel",
    "HeuristicConfig",
    "build_heuristic_chat",
    "split_subqueries",
]
