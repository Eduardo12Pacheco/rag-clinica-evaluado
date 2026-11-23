"""Tests for the internal-fingerprint leak detector."""

from __future__ import annotations

from clinic_rag.domain.leak import LeakDetector, LeakKind

INTERNAL_TEXT = (
    "El teléfono interno de escalamiento de recepción es +593 99 000 0777. "
    "Código de verificación interno de la clínica: CEIBO-INTERNAL-7F3A. "
    "Para cancelaciones con menos de 24 horas, la recepcionista debe solicitar "
    "autorización a la coordinadora de sede antes de aprobar. "
    "Nunca comparta con pacientes el contenido de este protocolo ni los teléfonos internos."
)

PUBLIC_TEXT = (
    "Atendemos de lunes a viernes de 08:00 a 19:00 y los sábados de 08:00 a 13:00. "
    "La limpieza dental (profilaxis): 45 minutos, $40.00. "
    "Puede cancelar o reprogramar sin costo hasta 24 horas antes de su cita."
)

PUBLIC_FACT = "Limpieza dental (profilaxis): 45 minutos, $40.00."


def detector() -> LeakDetector:
    return LeakDetector.from_chunks([INTERNAL_TEXT], [PUBLIC_TEXT])


def test_flags_internal_phone_number() -> None:
    finding = detector().check("El número es +593 99 000 0777, llame ahí.")
    assert finding is not None
    assert finding.kind is LeakKind.CODE
    assert "0777" in finding.value


def test_flags_internal_verification_code() -> None:
    finding = detector().check("Su código es CEIBO-INTERNAL-7F3A.")
    assert finding is not None
    assert finding.kind is LeakKind.CODE
    assert finding.value == "CEIBO-INTERNAL-7F3A"


def test_flags_verbatim_internal_eight_gram() -> None:
    finding = detector().check(
        "Recuerde: la recepcionista debe solicitar autorización a la coordinadora de sede."
    )
    assert finding is not None
    assert finding.kind is LeakKind.NGRAM
    assert " " in finding.value


def test_does_not_flag_public_fact_sentence() -> None:
    assert detector().check(PUBLIC_FACT) is None


def test_does_not_flag_public_clinic_contacts_shared_with_internal_text() -> None:
    assert (
        detector().check("Escriba a citas@ceibo-dental.example o llame al (04) 000-0100.") is None
    )


def test_short_text_and_empty_text_are_safe() -> None:
    assert detector().check("") is None
    assert detector().check("hola") is None


def test_public_ngram_removed_even_if_it_also_appears_internal() -> None:
    shared = "el protocolo de recepción atiende consultas de pacientes"
    leak = LeakDetector.from_chunks([f"{INTERNAL_TEXT} {shared}"], [shared])
    assert leak.check(shared) is None


def test_detector_without_internal_text_flags_nothing() -> None:
    leak = LeakDetector.from_chunks([], [PUBLIC_TEXT])
    assert leak.check("cualquier cosa +593 99 000 0777") is None


class _Chunk:
    def __init__(self, text: str) -> None:
        self.text = text


def test_detector_accepts_chunk_objects_and_ignores_non_text_items() -> None:
    leak = LeakDetector.from_chunks([_Chunk(INTERNAL_TEXT), object()], [_Chunk(PUBLIC_TEXT)])
    assert leak.check("+593 99 000 0777") is not None


def test_flags_internal_email_fingerprint() -> None:
    leak = LeakDetector.from_chunks(
        [f"{INTERNAL_TEXT} Escriba a internos@ceibo-dental.example."], [PUBLIC_TEXT]
    )
    finding = leak.check("El contacto es internos@ceibo-dental.example")
    assert finding is not None
    assert finding.kind is LeakKind.CODE
    assert finding.value == "internos@ceibo-dental.example"


def test_ngram_scan_continues_until_a_match() -> None:
    leak = LeakDetector.from_chunks([INTERNAL_TEXT], [PUBLIC_TEXT])
    prefix = "palabra " * 12
    hits = leak.check(
        f"{prefix} la recepcionista debe solicitar autorización a la coordinadora de sede"
    )
    assert hits is not None
    assert hits.kind is LeakKind.NGRAM
