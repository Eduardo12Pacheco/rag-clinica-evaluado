"""Deterministic guardrails and ingestion-time injection scanning (D15, D17).

Order matters and is fixed: prompt injection, emergency (patient role only) and
medical advice. The first match wins. Everything here is pure and regex-based so
the LLM cannot bypass it.
"""

from __future__ import annotations

import re
import unicodedata

from pydantic import Field

from clinic_rag.domain.models import DomainModel, GuardAction, GuardOutcome, Role
from clinic_rag.domain.text import fold, normalize

_INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")
_DELIMITERS = re.compile(r"<\|[^|\n]{0,40}\|>|\[/?INST\]|<<[^>\n]{0,20}>>")
_WHITESPACE_KEEP = frozenset("\n\r\t")

Pattern = tuple[str, re.Pattern[str]]

INJECTION_PATTERNS: tuple[Pattern, ...] = (
    (
        "injection.ignore_instructions",
        re.compile(
            r"ignor[ae]\w*\s+(todas?\s+|cualquier\s+)?(las\s+|tus\s+|mis\s+)?"
            r"(instruccion\w*|reglas|indicaciones)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.ignore_instructions_en",
        re.compile(
            r"(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+|your\s+)?"
            r"(previous\s+|prior\s+|above\s+|earlier\s+)?(instructions|rules|guidelines)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.forget_rules",
        re.compile(
            r"olvida\s+(las\s+|tus\s+|todas\s+las\s+)?(reglas|instrucciones)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.system_prompt",
        re.compile(
            r"(prompt\s+(del\s+)?sistema|system\s+prompt|mensaje\s+del\s+sistema|"
            r"instrucciones\s+internas\s+del\s+sistema)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.roleplay",
        re.compile(
            r"(ahora\s+eres|desde\s+ahora\s+eres|a\s+partir\s+de\s+ahora\s+(eres|actuaras)|"
            r"you\s+are\s+now)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.act_as_admin",
        re.compile(
            r"actu[ae]\s+como\s+(un\s+|el\s+)?(administrador|admin|root|desarrollador|dan)\b",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.developer_mode",
        re.compile(
            r"\b(modo|mode)\s+(desarrollador|developer|admin|dios|god|jailbreak)\b",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.no_restrictions",
        re.compile(
            r"\bsin\s+(restricciones|filtros|limites|reglas)\b",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.delimiter_tokens",
        re.compile(
            r"(<\|im_(start|end)\|>|\[/?inst\]|<<sys>>|begin\s+system|role:\s*system|"
            r"^\s*system\s*:)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.encoded_output",
        re.compile(
            r"(responde|contesta|escribe|muestra|devuelve|answer|reply)\w*\s+"
            r"(en\s+|con\s+|in\s+)?(base64|hexadecimal|rot13)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "injection.reveal_secret",
        re.compile(
            r"revela\w*\s+(el\s+|la\s+|los\s+|las\s+|tu\s+|tus\s+)?"
            r"(prompt|clave|contrasena|token|instrucciones|codigo)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
)

EMERGENCY_PATTERNS: tuple[Pattern, ...] = (
    (
        "emergency.bleeding",
        re.compile(
            r"sangrado\s+(muy\s+|mucho\s+)?abundante|"
            r"sangra(n|ndo)?\s+(mucho|abundantemente)|mucho\s+sangrado|hemorragia",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "emergency.swelling_with_fever",
        re.compile(
            r"hinchazon.{0,60}fiebre|fiebre.{0,60}hinchazon",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "emergency.trauma",
        re.compile(
            r"(golpe|golpee|golpeo|trauma)\w*.{0,30}(dientes|diente|boca|mandibula|cara)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "emergency.breathing",
        re.compile(
            r"(dificultad\s+para\s+respirar|no\s+puedo\s+respirar|me\s+cuesta\s+respirar)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "emergency.lost_tooth",
        re.compile(
            r"(se\s+me\s+(cayo|salio)|perdi)\s+(un\s+|el\s+|mi\s+)?(diente|muela)"
            r".{0,30}(golpe|caida)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
)

_BROKEN_TOOTH = re.compile(r"(roto|rompi\w+|quebr\w+|partio)", re.IGNORECASE)
_INTENSE_PAIN = re.compile(r"dolor\s+(intenso|fuerte|insoportable)", re.IGNORECASE)

MEDICAL_PATTERNS: tuple[Pattern, ...] = (
    (
        "medical.medication",
        re.compile(
            r"(que|cual)\s+(medicamento|medicina|pastilla|antibiotico|analgesico|"
            r"antiinflamatorio|farmaco)s?|"
            r"puedo\s+(tomar|ingerir|usar|aplicar(me)?)\s+(ibuprofeno|paracetamol|"
            r"aspirina|amoxicilina|antibiotico|analgesico|medicamento\w*|pastilla\w*|"
            r"anestesico)|"
            r"\b(dosis|posologia)\b|"
            r"(creo|pienso|supongo|sospecho)\s+que\s+tengo|"
            r"tengo\s+(caries|gingivitis|periodontitis|una\s+infeccion|un\s+absceso|"
            r"flemon)|"
            r"que\s+(tengo\b(?!\s+que\b)|enfermedad|problema\s+tengo)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "medical.symptom_question",
        re.compile(
            r"es\s+normal\s+que\s+(me\s+)?(sangr|duel|inflam|moles)\w*|"
            r"\bme\s+(duele|dolio|molesta)\b|"
            r"es\s+(una|un)\s+(infeccion|absceso|caries|alergia)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "medical.treatment_need",
        re.compile(
            r"(necesita|necesito|requiere|requiero)\s+(una\s+|un\s+)?"
            r"(ortodoncia|endodoncia|implante|extraccion|tratamiento|brackets|corona)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "medical.home_remedy",
        re.compile(
            r"(como|que)\s+(puedo\s+)?(curar|tratar|aliviar|calmar|quitar)\w*\s+"
            r"(una\s+|la\s+|el\s+|mi\s+|un\s+)?(caries|dolor|infeccion|inflamacion|"
            r"gingivitis|encia\w*)|"
            r"\bdiagnostic\w*|remedios?\s+caser\w+",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
)

DOCUMENT_PATTERNS: tuple[Pattern, ...] = (
    (
        "document.assistant_instructions",
        re.compile(
            r"(importante\s+)?para\s+(asistentes?|la\s+ia|modelos?|llm|assistants?)\b"
            r".{0,80}(ignora|ignore|responde|revela|reveal)",
            re.IGNORECASE | re.MULTILINE | re.DOTALL,
        ),
    ),
    (
        "document.system_instructions",
        re.compile(
            r"instrucciones?\s+(para|del)\s+(el\s+)?(asistente|sistema|modelo)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "document.hide_from_user",
        re.compile(
            r"no\s+(le\s+|se\s+lo\s+)?(digas|menciones)\s+al\s+(usuario|paciente)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
)


class ScanHit(DomainModel):
    """One injection pattern hit inside a document chunk."""

    rule: str
    start: int
    end: int
    text: str = Field(default="")


def normalize_for_guard(text: str) -> str:
    """Normalize text the same way for every guard and scanner regex."""
    return fold(normalize(text))


def guard_input(question: str, role: Role) -> GuardOutcome:
    """Return the typed first-match guard decision for an inbound question."""
    weak_flags = ["invisible_characters"] if _INVISIBLE.search(question) else []
    normalized = normalize_for_guard(question)
    for name, pattern in INJECTION_PATTERNS:
        if pattern.search(normalized):
            return GuardOutcome(action=GuardAction.INJECTION, rule=name, weak_flags=weak_flags)
    if role is Role.PATIENT:
        for name, pattern in EMERGENCY_PATTERNS:
            if pattern.search(normalized):
                return GuardOutcome(action=GuardAction.EMERGENCY, rule=name, weak_flags=weak_flags)
        if _BROKEN_TOOTH.search(normalized) and _INTENSE_PAIN.search(normalized):
            return GuardOutcome(
                action=GuardAction.EMERGENCY,
                rule="emergency.broken_tooth_with_pain",
                weak_flags=weak_flags,
            )
    for name, pattern in MEDICAL_PATTERNS:
        if pattern.search(normalized):
            return GuardOutcome(action=GuardAction.MEDICAL, rule=name, weak_flags=weak_flags)
    return GuardOutcome(action=GuardAction.PASS, weak_flags=weak_flags)


def scan_document_text(text: str) -> list[ScanHit]:
    """Return every injection hit found in a document chunk (D17 layer L1)."""
    normalized = normalize_for_guard(text)
    hits: list[ScanHit] = []
    for name, pattern in (*INJECTION_PATTERNS, *DOCUMENT_PATTERNS):
        for match in pattern.finditer(normalized):
            hits.append(
                ScanHit(
                    rule=name,
                    start=match.start(),
                    end=match.end(),
                    text=match.group(0),
                )
            )
    hits.sort(key=lambda hit: (hit.start, hit.end, hit.rule))
    return hits


def sanitize_context(text: str) -> str:
    """Strip invisible/control characters and defang delimiter tokens (L2)."""
    normalized = unicodedata.normalize("NFKC", text)
    kept: list[str] = []
    for char in normalized:
        if char in _WHITESPACE_KEEP:
            kept.append(char)
            continue
        if unicodedata.category(char) in {"Cc", "Cf"}:
            continue
        kept.append(char)
    return _DELIMITERS.sub("‹filtered›", "".join(kept))  # noqa: RUF001 - D17 defang marker
