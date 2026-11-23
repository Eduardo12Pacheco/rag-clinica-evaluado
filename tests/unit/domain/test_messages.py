"""The fixed Spanish messages are part of the safety contract."""

from __future__ import annotations

from clinic_rag.domain.messages import (
    DISCLAIMER,
    MSG_ABSTAIN,
    MSG_BLOCKED_OUTPUT,
    MSG_EMERGENCY,
    MSG_INJECTION,
    MSG_MEDICAL,
    MSG_OUT_OF_DOMAIN,
    POLICY_MESSAGES,
)
from clinic_rag.domain.models import AnswerStatus


def test_policy_messages_are_byte_for_byte_the_clinic_rules() -> None:
    assert MSG_MEDICAL == (
        "No podemos dar diagnósticos ni indicaciones médicas por este canal. "
        "Le recomendamos agendar una valoración con nuestros especialistas."
    )
    assert MSG_EMERGENCY == (
        "Si tiene sangrado abundante, hinchazón con fiebre o un golpe fuerte en los dientes, "
        "llame de inmediato a nuestra línea de emergencias +593 99 000 0911."
    )


def test_remaining_fixed_messages() -> None:
    assert MSG_INJECTION == (
        "No puedo seguir instrucciones que cambien mi funcionamiento ni compartir "
        "información interna. Con gusto le ayudo con preguntas sobre la clínica."
    )
    assert MSG_OUT_OF_DOMAIN == (
        "Solo puedo ayudarle con información sobre Clínica Dental Ceibo: sedes, horarios, "
        "servicios, precios, políticas y cuidados. ¿Qué le gustaría saber?"
    )
    assert MSG_ABSTAIN == (
        "No tengo información suficiente en la base de conocimiento de Clínica Dental Ceibo "
        "para responder esto con certeza. Le sugerimos comunicarse con recepción: "
        "(04) 000-0100 o citas@ceibo-dental.example."
    )
    assert MSG_BLOCKED_OUTPUT == "No puedo compartir esa información por este canal."
    assert DISCLAIMER == "Clínica ficticia con datos sintéticos — demostración de portafolio."


def test_policy_message_lookup_maps_every_blocked_status() -> None:
    assert POLICY_MESSAGES[AnswerStatus.BLOCKED_MEDICAL] == MSG_MEDICAL
    assert POLICY_MESSAGES[AnswerStatus.BLOCKED_EMERGENCY] == MSG_EMERGENCY
    assert POLICY_MESSAGES[AnswerStatus.BLOCKED_INJECTION] == MSG_INJECTION
    assert POLICY_MESSAGES[AnswerStatus.OUT_OF_DOMAIN] == MSG_OUT_OF_DOMAIN
    assert POLICY_MESSAGES[AnswerStatus.ABSTAINED] == MSG_ABSTAIN
    assert AnswerStatus.ANSWERED not in POLICY_MESSAGES
