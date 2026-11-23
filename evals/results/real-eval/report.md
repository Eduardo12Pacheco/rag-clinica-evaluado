# Informe de evaluación

- Ejecución: `run_01M83SANKEG5HS0G`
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
| nDCG@5 | 0.7812 | [0.7049, 0.8477] | 76 |
| Precisión de contexto@5 | 0.7880 | [0.7099, 0.8579] | 76 |
| Fidelidad (groundedness) | 0.5373 | [0.4320, 0.6469] | 76 |
| Exactitud de citas | 0.8289 | [0.7434, 0.9079] | 76 |
| Cobertura de hechos clave | 0.5000 | [0.3882, 0.6118] | 76 |
| Tasa de aprobación | 0.4474 | [0.3289, 0.5526] | 76 |
| Precisión de abstención | 0.6250 | [0.6250, 0.6250] | 134 |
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
| paraphrase | 12 | 5 | 0.4167 |
| single_hop | 40 | 21 | 0.5250 |
| unanswerable | 14 | 13 | 0.9286 |

## Latencia y tokens

- Latencia p50: 14467.525 ms
- Latencia p95: 44484.509 ms
- Tokens de prompt: 208757
- Tokens de completado: 31662
