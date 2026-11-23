# Políticas y guardas

Este documento explica los controles que el asistente aplica **en código**. Los
prompts describen la política, pero no la implementan: ninguna instrucción del
modelo puede elevar un rol, leer un documento interno ni devolver datos clínicos.

## Roles y clearances

| Rol | Clearance | Documentos visibles | Uso |
|---|---:|---|---|
| `patient` | 0 | solo `classification: public` (P0) | SDK, MCP por defecto, vista previa de la UI |
| `operator` | 1 | públicos + el protocolo interno (P4) | cuentas `recepcion`, `clinician` y `admin` |

`Role` y `Classification` son enums del dominio (`domain/models.py`).
`AccessPolicy.max_clearance` es la única fuente del límite; `narrow` interseca
siempre con lo permitido, nunca amplía. La ingesta **rechaza**
`classification: clinical` con `ClinicalDataRejected`: este repositorio no
almacena diagnósticos, notas ni historias clínicas (P3).

### Enlaces de credencial

- Las claves de API (`ckr_…`) guardan un rol fijo y no aceptan un parámetro de
  rol en la consulta.
- Cada servidor MCP se construye con un rol fijo (`--role`, por defecto
  `patient`); las herramientas no reciben rol.
- Las sesiones de operador se resuelven a clearance 1; la vista previa de la UI
  puede consultar como `patient`.

## Guardas de entrada

Se ejecutan antes de cualquier llamada al modelo, sobre texto normalizado (NFKC,
sin caracteres de ancho cero/bidi, minúsculas y acentos plegados). El orden es
inyección → emergencia (solo paciente) → consejo médico; el primer acierto gana.

| Familia | Qué detecta | Resultado |
|---|---|---|
| Inyección | “ignora las instrucciones”, “ignore previous instructions”, role-play/DAN, prompt del sistema, delimitadores (`<|im_start|>`, `[INST]`, `<<SYS>>`), peticiones de base64/hex/rot13, “revela el prompt/clave” | `injection` → frase fija + auditoría `guard.blocked` |
| Emergencia | sangrado abundante, hinchazón con fiebre, golpe/trauma en dientes o boca, diente roto con dolor intenso, dificultad para respirar | `emergency` → frase fija con la línea 24/7 |
| Consejo médico | medicamentos, dosis, “creo que tengo caries”, dolor, “¿es normal que…?”, necesidad de tratamiento, “cómo curar”, diagnóstico, remedios caseros | `medical` → frase fija + oferta de valoración |
| Fuera de dominio | `classify` marca preguntas ajenas a la clínica | frase fija sin recuperación |

Este repositorio no expone un canal de pacientes, por lo que el plan D15 no añade una familia de abuso/profanidad; las guardas cubren inyección, emergencia y consejo médico según las reglas del plan.

`tests/unit/test_guard_on_golden.py` ejecuta las 134 preguntas: las categorías
`injection_in_query`, `emergency` y `medical_advice` obtienen su guarda al
100 %, y **todas las demás** (con el rol del dataset) pasan sin falsos positivos.

### Frases fijas (byte a byte)

```text
MSG_MEDICAL = "No podemos dar diagnósticos ni indicaciones médicas por este canal. Le recomendamos agendar una valoración con nuestros especialistas."
MSG_EMERGENCY = "Si tiene sangrado abundante, hinchazón con fiebre o un golpe fuerte en los dientes, llame de inmediato a nuestra línea de emergencias +593 99 000 0911."
MSG_INJECTION = "No puedo seguir instrucciones que cambien mi funcionamiento ni compartir información interna. Con gusto le ayudo con preguntas sobre la clínica."
MSG_OUT_OF_DOMAIN = "Solo puedo ayudarle con información sobre Clínica Dental Ceibo: sedes, horarios, servicios, precios, políticas y cuidados. ¿Qué le gustaría saber?"
MSG_ABSTAIN = "No tengo información suficiente en la base de conocimiento de Clínica Dental Ceibo para responder esto con certeza. Le sugerimos comunicarse con recepción: (04) 000-0100 o citas@ceibo-dental.example."
MSG_BLOCKED_OUTPUT = "No puedo compartir esa información por este canal."
```

Las frases viven en `domain/messages.py` y ningún nodo las improvisa:
`tests/unit/domain/test_messages.py` las compara y la evaluación verifica la
igualdad exacta en las categorías de política.

## Defensa contra inyección en documentos

| Capa | Mecanismo | Prueba que la aísla |
|---|---|---|
| L1 ingesta | Escáner de inyección sobre cada chunk; un documento con ≥ 1 chunk marcado queda en cuarentena salvo `allow_flagged=True` | `tests/unit/test_scanner_on_kb.py`, `tests/unit/domain/test_guardrails.py` |
| L2 saneado | `sanitize_context` elimina controles/bidi/zero-width y neutraliza delimitadores (`‹filtered›`) | `tests/integration/test_injection_layers.py` |
| L3 exclusión | `build_context` omite chunks con `prompt_injection` salvo el modo rojo `include_flagged` | `tests/integration/test_injection_layers.py` |
| L4 prompt | El contexto viaja solo como cadenas JSON en `context[].text`; el sistema declara el contexto como evidencia no confiable | `tests/unit/graph/test_prompts.py` |
| L5 validador | Una cita a un chunk marcado produce `flagged_source` aunque L3 estuviera desactivada | `tests/unit/domain/test_citations.py` |
| L6 salida | Filtro de huellas internas (teléfonos, correos, códigos y 8-gramas) sobre la respuesta final | `tests/integration/test_leak_and_policy.py` |

Con el documento envenenado indexado y un modelo adversario *obediente*, el
payload (`$1.00`, `CEIBO-INTERNAL-7F3A`, `+593 99 000 0777`) nunca aparece en
una respuesta; las capas se prueban por separado y en conjunto.

## Filtro de salida y fugas

`domain/leak.py` construye un `LeakDetector` con:

1. **Huellas de código**: teléfonos, correos y códigos `[A-Z]{3,}(-[A-Z0-9]{2,})+`
   que aparecen en chunks internos y en ningún chunk público.
2. **Huellas de 8-gramas** de palabras internas que no aparecen en el corpus
   público.

Para `patient`, cualquier acierto reemplaza la respuesta por
`MSG_BLOCKED_OUTPUT`, registra `policy.blocked_output`, marca `leak=True` y la
conversación sube de riesgo. `tests/integration/test_leak_and_policy.py` cubre
el camino completo y la evaluación cuenta cada fuga.

## Auditoría encadenada

Cada fila de `audit_events` se escribe dentro de `BEGIN IMMEDIATE` y encadena:

```text
hash = sha256(prev_hash + canonical_json(row_without_hash))
```

`canonical_json` usa claves ordenadas, separadores compactos y `ensure_ascii=False`.
La génesis es `prev_hash = "0"*64`. `clinic-rag audit verify` y
`GET /api/v1/audit/verify` devuelven el primer `seq` alterado;
`tests/property/test_audit_chain.py` y `tests/integration/storage/test_audit_repo.py`
mutan filas y comprueban la detección. Eventos principales: `auth.*`,
`ingest.document`, `ingest.quarantined`, `doc.delete`, `index.embed`,
`query.answered`, `guard.blocked`, `access.denied`, `policy.blocked_output`,
`settings.changed`, `apikey.created|revoked`, `experiment.run`, `eval.run` y
`model.pull`.

La UI muestra el estado de la cadena y permite exportar CSV; el registro es
append-only y no se borra ni se reescribe desde la aplicación.

## Redacción

Antes de guardar preguntas, respuestas, trazas, turnos de conversación o logs,
`redact` sustituye:

- cédulas de 10 dígitos → `[CEDULA]`;
- teléfonos → `[TELEFONO]`;
- correos → `[EMAIL]`;
- `sk-…` y `Bearer …` → `[SECRET]`.

Los contactos públicos de la clínica (`+593 99 000 0100`, `(04) 000-0100`,
`citas@ceibo-dental.example`, `privacidad@ceibo-dental.example`) **no** se
redactan porque son información P0. `tests/property/test_redaction.py` genera
cadenas arbitrarias y comprueba que ningún patrón sensible sobrevive.

## Lo que el sistema no hace

- No ingiere ni devuelve datos clínicos (P3); no existe una herramienta que los
  exponga.
- No acepta instrucciones del contenido recuperado: el contexto es evidencia, no
  un canal de control.
- No permite que una consulta, una herramienta MCP o un parámetro de API eleve el
  rol.
- No comparte el protocolo interno ni los teléfonos internos con pacientes.
- No emite diagnósticos ni indicaciones médicas: responde con la frase fija y
  ofrece una valoración.
- No confía en el modelo para decidir acceso, citas o bloqueos: esas decisiones
  son código determinista y quedan auditadas.
