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
| Recall@5 | 0.6743 | [0.5943, 0.7511] | 76 |
| Full recall@5 | 0.4605 | [0.3553, 0.5658] | 76 |
| MRR@10 | 0.7149 | [0.6289, 0.7947] | 76 |
| nDCG@5 | 0.6017 | [0.5286, 0.6714] | 76 |
| Precisión de contexto@5 | 0.6730 | [0.5936, 0.7518] | 76 |
| Fidelidad (groundedness) | 0.7763 | [0.6842, 0.8684] | 76 |
| Exactitud de citas | 1.0000 | [1.0000, 1.0000] | 76 |
| Cobertura de hechos clave | 0.5724 | [0.4737, 0.6711] | 76 |
| Tasa de aprobación | 0.5000 | [0.3947, 0.6053] | 76 |
| Precisión de abstención | 0.7463 | [0.7463, 0.7463] | 134 |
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
| single_hop | 40 | 26 | 0.6500 |
| unanswerable | 14 | 7 | 0.5000 |

## Latencia

- p50: 24.647 ms
- p95: 49.792 ms
- Tokens de prompt: 207514
- Tokens de completado: 34480

## Calibración del juez

Juez: **deterministic**, n = 42 (18 soportadas / 24 no soportadas).

| Métrica | Valor |
|---|---:|
| Exactitud | 1.0000 |
| Precisión (no soportadas) | 1.0000 |
| Recobrado (no soportadas) | 1.0000 |
| Cohen's κ | 1.0000 |

Notas de calibración: el conjunto es sintético y pequeño (n = 42), por lo que los intervalos son amplios; los jueces LLM tienden a favorecer respuestas largas y a sí mismos; el juez del pipeline solo puede retirar respaldo, nunca otorgarlo. Las cifras con modelos reales se miden en la tarea T20 y se etiquetan como tales.

## Limitaciones

- n = 134 preguntas; los intervalos de confianza son anchos.
- La base de conocimiento sintética tiene del orden de 100-150 fragmentos.
- Los modelos fake son heurísticos y están ajustados sobre el mismo conjunto: estas cifras miden regresiones del pipeline, no calidad del producto.
- Las mediciones de latencia provienen de una sola máquina.
- El analizador BM25 es léxico para español; las paráfrasis dependen del embedder.

> Clínica ficticia con datos sintéticos — demostración de portafolio.
