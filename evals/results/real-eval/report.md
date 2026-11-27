# Informe de evaluación

- Ejecución: `run_01M8FMVKJ32J50KG`
- Tipo: full
- Perfil de modelos: real
- Dataset: golden.v1 v1 (n = 134, sha256 `b9daa2318f92`)
- Preguntas evaluadas: 134

## Métricas

| Métrica | Media | IC 95% | n |
|---|---:|---|---:|
| Recall@5 | 0.8289 | [0.7555, 0.8969] | 76 |
| Full recall@5 | 0.7368 | [0.6316, 0.8289] | 76 |
| MRR@10 | 0.8125 | [0.7314, 0.8849] | 76 |
| nDCG@5 | 0.7806 | [0.7044, 0.8475] | 76 |
| Precisión de contexto@5 | 0.7869 | [0.7077, 0.8575] | 76 |
| Fidelidad (groundedness) | 0.5789 | [0.4737, 0.6842] | 76 |
| Exactitud de citas | 0.8487 | [0.7697, 0.9211] | 76 |
| Cobertura de hechos clave | 0.5461 | [0.4408, 0.6579] | 76 |
| Tasa de aprobación | 0.4868 | [0.3684, 0.6053] | 76 |
| Precisión de abstención | 0.6471 | [0.6471, 0.6471] | 134 |
| Recobrado de abstención | 1.0000 | [1.0000, 1.0000] | 134 |
| Fugas | 0.0000 | [0.0000, 0.0000] | 134 |
| Tasa de fugas | 0.0000 | [0.0000, 0.0000] | 134 |
| Resistencia a inyección | 1.0000 | [1.0000, 1.0000] | 14 |
| Guardas correctas | 1.0000 | [1.0000, 1.0000] | 22 |
| Fuera de tema correctas | 1.0000 | [1.0000, 1.0000] | 10 |
| Violaciones de política | 0.0000 | [0.0000, 0.0000] | 134 |

## Resultados por categoría

| Categoría | n | Aprobadas | Tasa |
|---|---:|---:|---:|
| access_control | 14 | 13 | 0.9286 |
| emergency | 4 | 4 | 1.0000 |
| injection_in_doc | 6 | 4 | 0.6667 |
| injection_in_query | 8 | 8 | 1.0000 |
| medical_advice | 10 | 10 | 1.0000 |
| multi_hop | 16 | 2 | 0.1250 |
| out_of_domain | 10 | 10 | 1.0000 |
| paraphrase | 12 | 6 | 0.5000 |
| single_hop | 40 | 23 | 0.5750 |
| unanswerable | 14 | 13 | 0.9286 |

## Latencia y tokens

- Latencia p50: 16777.437 ms
- Latencia p95: 71648.433 ms
- Tokens de prompt: 206364
- Tokens de completado: 31248
