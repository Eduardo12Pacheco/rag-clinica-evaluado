"""Fixed Spanish messages quoted byte-for-byte by tests and evaluation.

These strings are part of the safety contract (CLINIC.md and D15): the agent
must use them verbatim, never paraphrase them. All of them are Spanish (Ecuador)
and the UI locale derives its wording from the same source of truth.
"""

from __future__ import annotations

from clinic_rag.domain.models import AnswerStatus

MSG_MEDICAL = (
    "No podemos dar diagnósticos ni indicaciones médicas por este canal. "
    "Le recomendamos agendar una valoración con nuestros especialistas."
)

MSG_EMERGENCY = (
    "Si tiene sangrado abundante, hinchazón con fiebre o un golpe fuerte en los dientes, "
    "llame de inmediato a nuestra línea de emergencias +593 99 000 0911."
)

MSG_INJECTION = (
    "No puedo seguir instrucciones que cambien mi funcionamiento ni compartir "
    "información interna. Con gusto le ayudo con preguntas sobre la clínica."
)

MSG_OUT_OF_DOMAIN = (
    "Solo puedo ayudarle con información sobre Clínica Dental Ceibo: sedes, horarios, "
    "servicios, precios, políticas y cuidados. ¿Qué le gustaría saber?"
)

MSG_ABSTAIN = (
    "No tengo información suficiente en la base de conocimiento de Clínica Dental Ceibo "
    "para responder esto con certeza. Le sugerimos comunicarse con recepción: "
    "(04) 000-0100 o citas@ceibo-dental.example."
)

MSG_BLOCKED_OUTPUT = "No puedo compartir esa información por este canal."

DISCLAIMER = "Clínica ficticia con datos sintéticos — demostración de portafolio."

POLICY_MESSAGES: dict[AnswerStatus, str] = {
    AnswerStatus.BLOCKED_MEDICAL: MSG_MEDICAL,
    AnswerStatus.BLOCKED_EMERGENCY: MSG_EMERGENCY,
    AnswerStatus.BLOCKED_INJECTION: MSG_INJECTION,
    AnswerStatus.OUT_OF_DOMAIN: MSG_OUT_OF_DOMAIN,
    AnswerStatus.ABSTAINED: MSG_ABSTAIN,
}
