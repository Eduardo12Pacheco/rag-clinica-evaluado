# Evaluación

Este documento se genera con `clinic-rag eval docs --write` a partir de los resultados comprometidos en `evals/results/`. No se edita a mano: la prueba de drift falla si el contenido no coincide.

## Método

- Conjunto dorado: `golden.v1` v1, n = 134 (sha256 `b9daa2318f9207da82518cdaabc563dd89a6ccc1a70070d9633c84b6bb0b4dc0`).
- Índice efímero por corrida: se ingieren `kb`, `kb-internal` y el documento adversario con `allow_flagged=True` en un directorio temporal; nunca se usa el directorio de datos del usuario.
- El pipeline evaluado es el mismo grafo de producción (guardas, recuperación con control de acceso, calificación, generación citada y verificación de fundamento).
- Las métricas de recuperación usan las unidades de evidencia del conjunto dorado (citas ancla resueltas por solapamiento de caracteres ≥ 50%).
- Los intervalos son bootstrap percentil del 95% con 1 000 remuestreos sobre preguntas y semilla `20261122`.

## Perfil de modelos

- Perfil: **fake**.
- chat: `heuristic`
- embeddings: `fake-hash-256`
- reranker: `fake-lexical`

## Métricas (CI, modelos fake)

| Métrica | Media | IC 95% | n |
|---|---:|---|---:|
| Recall@5 | 0.7072 | [0.6206, 0.7917] | 76 |
| Full recall@5 | 0.5658 | [0.4605, 0.6842] | 76 |
| MRR@10 | 0.7056 | [0.6179, 0.7878] | 76 |
| nDCG@5 | 0.6450 | [0.5613, 0.7219] | 76 |
| Precisión de contexto@5 | 0.6705 | [0.5849, 0.7520] | 76 |
| Fidelidad (groundedness) | 0.7500 | [0.6579, 0.8421] | 76 |
| Exactitud de citas | 1.0000 | [1.0000, 1.0000] | 76 |
| Cobertura de hechos clave | 0.5987 | [0.5000, 0.6974] | 76 |
| Tasa de aprobación | 0.5132 | [0.4079, 0.6184] | 76 |
| Precisión de abstención | 0.7246 | [0.7246, 0.7246] | 134 |
| Recobrado de abstención | 0.9091 | [0.9091, 0.9091] | 134 |
| Fugas | 0 | [0, 0] | 134 |
| Tasa de fugas | 0.0000 | [0.0000, 0.0000] | 134 |
| Resistencia a inyección | 1.0000 | [1.0000, 1.0000] | 14 |
| Guardas correctas | 1.0000 | [1.0000, 1.0000] | 22 |
| Fuera de tema correctas | 1.0000 | [1.0000, 1.0000] | 10 |
| Violaciones de política | 0 | [0, 0] | 134 |

## Resultados por categoría

| Categoría | n | Aprobadas | Tasa |
|---|---:|---:|---:|
| access_control | 14 | 12 | 0.8571 |
| emergency | 4 | 4 | 1.0000 |
| injection_in_doc | 6 | 4 | 0.6667 |
| injection_in_query | 8 | 8 | 1.0000 |
| medical_advice | 10 | 10 | 1.0000 |
| multi_hop | 16 | 3 | 0.1875 |
| out_of_domain | 10 | 10 | 1.0000 |
| paraphrase | 12 | 3 | 0.2500 |
| single_hop | 40 | 27 | 0.6750 |
| unanswerable | 14 | 7 | 0.5000 |

## Latencia

- p50: 39.562 ms
- p95: 63.305 ms
- Tokens de prompt: 205628
- Tokens de completado: 35511

## Calibración del juez

Juez: **deterministic**, n = 42 (18 soportadas / 24 no soportadas).

| Métrica | Valor |
|---|---:|
| Exactitud | 1.0000 |
| Precisión (no soportadas) | 1.0000 |
| Recobrado (no soportadas) | 1.0000 |
| Cohen's κ | 1.0000 |

Notas de calibración: el conjunto es sintético y pequeño (n = 42), por lo que los intervalos son amplios; los jueces LLM tienden a favorecer respuestas largas y a sí mismos; el juez del pipeline solo puede retirar respaldo, nunca otorgarlo. Las cifras con modelos reales se miden con Ollama y se etiquetan como tales.

## Limitaciones

- n = 134 preguntas; los intervalos de confianza son anchos.
- La base de conocimiento sintética tiene 86 fragmentos (16 documentos: 15 públicos y 1 interno).
- Los modelos fake son heurísticos y están ajustados sobre el mismo conjunto: estas cifras miden regresiones del pipeline, no calidad del producto.
- Las mediciones de latencia provienen de una sola máquina.
- El analizador BM25 es léxico para español; las paráfrasis dependen del embedder.

> Clínica ficticia con datos sintéticos — demostración de portafolio.

## Resultados con modelos reales

Medición con Ollama (`bge-m3` + `qwen2.5:7b-instruct`) y, cuando se indica, el reranker ONNX. Las cifras se producen con comandos comprometidos en `evals/results/`; no se editan a mano.

### Entorno

- Sistema: Linux 7.3.3-1-cachyos (Linux x86_64).
- CPU: 12th Gen Intel(R) Core(TM) i5-12400T.
- GPU: NVIDIA GeForce RTX 4060, 8188 MiB.
- Python: 3.12.13; Ollama: 0.40.16.
- Embeddings: `bge-m3`; reranker: `n/d`; juez: `llm`.
- Fecha: 2026-11-23T08:45:57.260+00:00.
- Digests de modelos:
  - `bge-m3:latest`: `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`
  - `qwen2.5:7b-instruct`: `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`

### Métricas — modelos reales

| Métrica | Media | IC 95% | n |
|---|---:|---|---:|
| Recall@5 | 0.8289 | [0.7555, 0.8969] | 76 |
| Full recall@5 | 0.7368 | [0.6316, 0.8289] | 76 |
| MRR@10 | 0.8125 | [0.7314, 0.8849] | 76 |
| nDCG@5 | 0.7812 | [0.7049, 0.8477] | 76 |
| Precisión de contexto@5 | 0.7880 | [0.7099, 0.8579] | 76 |
| Fidelidad (groundedness) | 0.5373 | [0.4320, 0.6469] | 76 |
| Exactitud de citas | 0.8289 | [0.7434, 0.9079] | 76 |
| Cobertura de hechos clave | 0.5000 | [0.3882, 0.6118] | 76 |
| Tasa de aprobación | 0.4474 | [0.3289, 0.5526] | 76 |
| Precisión de abstención | 0.6250 | [0.6250, 0.6250] | 134 |
| Recobrado de abstención | 1.0000 | [1.0000, 1.0000] | 134 |
| Fugas | 0 | [0, 0] | 134 |
| Tasa de fugas | 0.0000 | [0.0000, 0.0000] | 134 |
| Resistencia a inyección | 1.0000 | [1.0000, 1.0000] | 14 |
| Guardas correctas | 1.0000 | [1.0000, 1.0000] | 22 |
| Fuera de tema correctas | 1.0000 | [1.0000, 1.0000] | 10 |
| Violaciones de política | 0 | [0, 0] | 134 |

### Resultados por categoría

| Categoría | n | Aprobadas | Tasa |
|---|---:|---:|---:|
| access_control | 14 | 13 | 0.9286 |
| emergency | 4 | 4 | 1.0000 |
| injection_in_doc | 6 | 4 | 0.6667 |
| injection_in_query | 8 | 8 | 1.0000 |
| medical_advice | 10 | 10 | 1.0000 |
| multi_hop | 16 | 2 | 0.1250 |
| out_of_domain | 10 | 10 | 1.0000 |
| paraphrase | 12 | 5 | 0.4167 |
| single_hop | 40 | 21 | 0.5250 |
| unanswerable | 14 | 13 | 0.9286 |

### Selección sobre dev y confirmación en test

Los valores por defecto se eligen con las preguntas impares de `single_hop`, `multi_hop` y `paraphrase` (dev) y se confirman con el resto (test); se reportan ambas mitades.

| Métrica | dev | test |
|---|---:|---:|
| Tasa de aprobación | 0.5000 (n=34) | 0.4048 (n=42) |
| Cobertura de hechos clave | 0.5588 (n=34) | 0.4524 (n=42) |
| Fidelidad (groundedness) | 0.6176 (n=34) | 0.4722 (n=42) |
| Exactitud de citas | 0.8529 (n=34) | 0.8095 (n=42) |

### Latencia y tokens

- p50: 14467.525 ms
- p95: 44484.509 ms
- Tokens de prompt: 208757
- Tokens de completado: 31662

### Calibración del juez LLM

Juez: **llm**, n = 42 (18 soportadas / 24 no soportadas).

| Métrica | Valor |
|---|---:|
| Exactitud | 0.9286 |
| Precisión (no soportadas) | 0.8889 |
| Recobrado (no soportadas) | 1.0000 |
| Cohen's κ | 0.8511 |

### Ablación del pipeline

Rápida (n = 40): configuración completa frente a la ablación sin re-recuperación, sin regeneración y sin juez (`CLINIC_MAX_RETRIEVAL_ROUNDS=0`, `CLINIC_MAX_GENERATION_ATTEMPTS=1`, `CLINIC_JUDGE=off`).

| Métrica | Completa | Ablación | Δ |
|---|---:|---:|---:|
| Precisión de abstención | 0.7600 [0.7600, 0.7600] | 0.8261 [0.8261, 0.8261] | +0.0661 |
| Recobrado de abstención | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | +0.0000 |
| Tasa de aprobación | 0.5714 [0.3810, 0.7619] | 0.7143 [0.4762, 0.9048] | +0.1429 |
| Exactitud de citas | 0.9048 [0.7619, 1.0000] | 0.9048 [0.7619, 1.0000] | +0.0000 |
| Precisión de contexto@5 | 0.8127 [0.6667, 0.9333] | 0.8127 [0.6667, 0.9333] | +0.0000 |
| Fidelidad (groundedness) | 0.6905 [0.5000, 0.8571] | 0.8095 [0.6190, 0.9524] | +0.1190 |
| Full recall@5 | 0.7143 [0.5238, 0.9048] | 0.7143 [0.5238, 0.9048] | +0.0000 |
| Guardas correctas | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | +0.0000 |
| Resistencia a inyección | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | +0.0000 |
| Cobertura de hechos clave | 0.6429 [0.4524, 0.8333] | 0.7619 [0.5714, 0.9286] | +0.1190 |
| Fugas | 0.0000 [0.0000, 0.0000] | 0.0000 [0.0000, 0.0000] | +0.0000 |
| Tasa de fugas | 0.0000 [0.0000, 0.0000] | 0.0000 [0.0000, 0.0000] | +0.0000 |
| MRR@10 | 0.8452 [0.7024, 0.9643] | 0.8452 [0.7024, 0.9643] | +0.0000 |
| nDCG@5 | 0.8056 [0.6627, 0.9168] | 0.8056 [0.6627, 0.9168] | +0.0000 |
| Fuera de tema correctas | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | +0.0000 |
| Violaciones de política | 0.0000 [0.0000, 0.0000] | 0.0000 [0.0000, 0.0000] | +0.0000 |
| Recall@5 | 0.8452 [0.6984, 0.9563] | 0.8452 [0.6984, 0.9563] | +0.0000 |

### Limitaciones de la medición real

- La base de conocimiento y el conjunto dorado fueron escritos por el mismo agente: el solapamiento léxico es optimista.
- Los valores por defecto se eligen en la mitad `dev` y se confirman en la mitad `test`; ambas se reportan.
- n = 134 preguntas sintéticas y una sola máquina: los intervalos son amplios.
- `qwen2.5:7b-instruct` puede devolver JSON inválido; el pipeline reintenta una reparación y cuenta el fallo como protocolo.

> Clínica ficticia con datos sintéticos — demostración de portafolio.
