# Experimentos

Este documento se genera con `clinic-rag experiment report evals/results/experiments.fake.json --write docs/EXPERIMENTS.md --section fake` a partir del JSON comprometido. No se edita a mano: la prueba de drift falla si el contenido no coincide.

## Resumen

- Corrida: `run_01M83QKSMRJF7DMP` (2026-11-23T08:15:59.128Z).
- Conjunto dorado: `golden.v1` v1, n = 134, sha256 `b9daa2318f9207da82518cdaabc563dd89a6ccc1a70070d9633c84b6bb0b4dc0`.
- Configuración recomendada: **markdown_600|fold_stem|bm25|rerank=0|k=5**.
- ndcg@5 = 0.7496 [0.6725, 0.8170].
- Perfil de modelos: **CI (modelos fake)**; recuperación evaluada sin generación.

## Parámetros

- Spec: `default`; métrica de selección: `ndcg`; k de referencia: 5.
- Categorías: single_hop, multi_hop, paraphrase.
- Corpus: kb, kb-internal, adversarial.
- Embeddings: `fake`; reranker: `fake`.
- Celdas de la grilla: 72; índices efímeros: 4.
- Entorno: Python 3.12.13, Linux x86_64, backend vectorial `sqlite-vec`, fecha 2026-11-23T08:15:59.128Z.

### Índices efímeros

| Chunking | Analizador | Embedder | Documentos | Fragmentos |
|---|---|---|---:|---:|
| fixed_400_80 | fold_stem | fake | 17 | 110 |
| recursive_400_80 | fold_stem | fake | 17 | 110 |
| markdown_600 | fold_stem | fake | 17 | 90 |
| markdown_300 | fold_stem | fake | 17 | 190 |

## Comparación — CI (modelos fake)

Top 15 por nDCG@k de cada corrida (las métricas de recuperación usan las unidades de evidencia del conjunto dorado; los intervalos son bootstrap percentil del 95%, 1 000 remuestreos, semilla `20261122`).

| # | Chunking | Analizador | Recuperación | Rerank | k | nDCG@k | Recall@k | MRR@10 | Prec. contexto@k | p50 ms |
|---:|---|---|---|---|---:|---|---|---|---|---:|
| 1 | markdown_600 | fold_stem | bm25 | no | 8 | 0.7734 [0.7065, 0.8344] | 0.9020 | 0.7689 | 0.7456 | 1.6 |
| 2 | markdown_600 | fold_stem | bm25 | sí | 8 | 0.7610 [0.6944, 0.8218] | 0.9020 | 0.7538 | 0.7173 | 16.7 |
| 3 | markdown_600 | fold_stem | bm25 | no | 5 | 0.7496 [0.6725, 0.8170] | 0.8444 | 0.7640 | 0.7517 | 1.3 |
| 4 | markdown_600 | fold_stem | hybrid | sí | 8 | 0.7423 [0.6764, 0.8083] | 0.8836 | 0.7363 | 0.7058 | 22.5 |
| 5 | markdown_600 | fold_stem | bm25 | sí | 5 | 0.7290 [0.6553, 0.7994] | 0.8284 | 0.7493 | 0.7342 | 18.1 |
| 6 | markdown_600 | fold_stem | vector | sí | 8 | 0.7220 [0.6528, 0.7952] | 0.8419 | 0.7262 | 0.6906 | 26.7 |
| 7 | markdown_600 | fold_stem | bm25 | no | 3 | 0.7052 [0.6161, 0.7864] | 0.7402 | 0.7426 | 0.7377 | 1.6 |
| 8 | markdown_600 | fold_stem | hybrid | sí | 5 | 0.7035 [0.6279, 0.7787] | 0.7917 | 0.7277 | 0.7191 | 26.4 |
| 9 | markdown_600 | fold_stem | vector | sí | 5 | 0.6946 [0.6208, 0.7703] | 0.7819 | 0.7262 | 0.7141 | 27.4 |
| 10 | recursive_400_80 | fold_stem | bm25 | no | 8 | 0.6904 [0.6185, 0.7587] | 0.8493 | 0.7031 | 0.6572 | 2.1 |
| 11 | markdown_600 | fold_stem | bm25 | sí | 3 | 0.6840 [0.5962, 0.7643] | 0.7206 | 0.7279 | 0.7218 | 16.7 |
| 12 | markdown_600 | fold_stem | vector | no | 8 | 0.6817 [0.6056, 0.7560] | 0.8051 | 0.6981 | 0.6560 | 2.6 |
| 13 | markdown_600 | fold_stem | hybrid | no | 8 | 0.6788 [0.6175, 0.7403] | 0.8578 | 0.7148 | 0.6100 | 2.8 |
| 14 | recursive_400_80 | fold_stem | bm25 | sí | 8 | 0.6682 [0.5961, 0.7357] | 0.8284 | 0.6923 | 0.6446 | 16.1 |
| 15 | markdown_600 | fold_stem | hybrid | sí | 3 | 0.6569 [0.5703, 0.7426] | 0.6801 | 0.7108 | 0.7047 | 23.9 |

## Efectos por factor

![Efecto de chunking](assets/experiments/factor-chunking.svg)

![Efecto de analyzer](assets/experiments/factor-analyzer.svg)

![Efecto de retrieval](assets/experiments/factor-retrieval.svg)

![Efecto de rerank](assets/experiments/factor-rerank.svg)

![Efecto de k](assets/experiments/factor-k.svg)

![nDCG@5 por chunking y modo](assets/experiments/ndcg-by-chunking.svg)

| Factor | Nivel | nDCG medio |
|---|---|---:|
| chunking | fixed_400_80 | 0.5430 |
| chunking | recursive_400_80 | 0.5911 |
| chunking | markdown_600 | 0.6884 |
| chunking | markdown_300 | 0.5463 |
| analyzer | fold_stem | 0.5922 |
| retrieval | bm25 | 0.6433 |
| retrieval | vector | 0.5706 |
| retrieval | hybrid | 0.5627 |
| rerank | 0 | 0.5685 |
| rerank | 1 | 0.6159 |
| k | 3 | 0.5485 |
| k | 5 | 0.5922 |
| k | 8 | 0.6371 |

## Hallazgos

- En modo de recuperación, `bm25` lidera el nDCG@5 marginal (0.6433) frente a `vector` (0.5706); los intervalos se solapan.
- En reranker, `1` lidera el nDCG@5 marginal (0.6159) frente a `0` (0.5685); los intervalos se solapan.
- En chunking, `markdown_600` lidera el nDCG@5 marginal (0.6884) frente a `recursive_400_80` (0.5911); los intervalos se solapan.
- La profundidad k=8 maximizó el nDCG@k medio (0.6371); k no se compara con intervalos porque cada nivel usa su propio k.

## Limitaciones

- Solo se evalúa recuperación; la calidad de generación se mide en `docs/EVAL.md`.
- Los modelos fake son heurísticos y están ajustados sobre el mismo conjunto: estas cifras miden regresiones del pipeline, no calidad del producto.
- El conjunto sintético tiene n = 134 preguntas (68 con evidencia en las categorías seleccionadas); los intervalos son anchos.
- La base de conocimiento sintética tiene 86 fragmentos (16 documentos: 15 públicos y 1 interno).
- Las mediciones de latencia provienen de una sola máquina.

> Clínica ficticia con datos sintéticos — demostración de portafolio.


## Medición con modelos reales

> Cifras medidas con Ollama (`bge-m3` + `qwen2.5:7b-instruct`) y el reranker ONNX.

La configuración recomendada puede usar el reranker ONNX opcional; los valores por defecto del producto se eligen entre las configuraciones sin reranker para mantener una instalación offline sin descargas obligatorias.

### Resumen

- Corrida: `run_01M83Q0GEA41R28J` (2026-11-23T08:05:27.114Z).
- Conjunto dorado: `golden.v1` v1, n = 134, sha256 `b9daa2318f9207da82518cdaabc563dd89a6ccc1a70070d9633c84b6bb0b4dc0`.
- Configuración recomendada: **markdown_600|fold_stem|bm25|rerank=1|k=5**.
- ndcg@5 = 0.8613 [0.7996, 0.9164] (selección en dev).
- Perfil de modelos: **Modelos reales**; recuperación evaluada sin generación.

### Parámetros

- Spec: `default`; métrica de selección: `ndcg`; k de referencia: 5.
- Categorías: single_hop, multi_hop, paraphrase.
- Corpus: kb, kb-internal, adversarial.
- Embeddings: `ollama`; reranker: `onnx`.
- Celdas de la grilla: 72; índices efímeros: 4.
- Entorno: Python 3.12.13, Linux x86_64, backend vectorial `sqlite-vec`, fecha 2026-11-23T08:05:27.114Z.

### Índices efímeros

| Chunking | Analizador | Embedder | Documentos | Fragmentos |
|---|---|---|---:|---:|
| fixed_400_80 | fold_stem | ollama | 17 | 110 |
| recursive_400_80 | fold_stem | ollama | 17 | 110 |
| markdown_600 | fold_stem | ollama | 17 | 90 |
| markdown_300 | fold_stem | ollama | 17 | 190 |

### Comparación — Modelos reales

Top 15 por nDCG@k de cada corrida (las métricas de recuperación usan las unidades de evidencia del conjunto dorado; los intervalos son bootstrap percentil del 95%, 1 000 remuestreos, semilla `20261122`).

| # | Chunking | Analizador | Recuperación | Rerank | k | nDCG@k | Recall@k | MRR@10 | Prec. contexto@k | p50 ms |
|---:|---|---|---|---|---:|---|---|---|---|---:|
| 1 | markdown_600 | fold_stem | vector | no | 8 | 0.8666 [0.8184, 0.9092] | 0.9730 | 0.8688 | 0.8332 | 11.5 |
| 2 | markdown_600 | fold_stem | bm25 | sí | 8 | 0.8467 [0.7932, 0.8967] | 0.9069 | 0.8958 | 0.8552 | 436.4 |
| 3 | markdown_600 | fold_stem | vector | no | 5 | 0.8452 [0.7881, 0.8943] | 0.9191 | 0.8645 | 0.8415 | 11.5 |
| 4 | markdown_600 | fold_stem | hybrid | sí | 8 | 0.8416 [0.7889, 0.8926] | 0.8934 | 0.8934 | 0.8590 | 528.6 |
| 5 | markdown_600 | fold_stem | vector | sí | 8 | 0.8415 [0.7863, 0.8936] | 0.9105 | 0.8824 | 0.8389 | 464.4 |
| 6 | markdown_600 | fold_stem | bm25 | sí | 5 | 0.8301 [0.7722, 0.8832] | 0.8689 | 0.8958 | 0.8736 | 399.1 |
| 7 | markdown_600 | fold_stem | hybrid | sí | 5 | 0.8251 [0.7648, 0.8785] | 0.8627 | 0.8934 | 0.8795 | 523.6 |
| 8 | markdown_600 | fold_stem | vector | sí | 5 | 0.8222 [0.7626, 0.8786] | 0.8676 | 0.8824 | 0.8665 | 459.3 |
| 9 | markdown_600 | fold_stem | vector | no | 3 | 0.8132 [0.7398, 0.8742] | 0.8370 | 0.8578 | 0.8493 | 12.2 |
| 10 | recursive_400_80 | fold_stem | bm25 | sí | 8 | 0.8111 [0.7513, 0.8631] | 0.8934 | 0.8482 | 0.8006 | 367.5 |
| 11 | markdown_600 | fold_stem | hybrid | sí | 3 | 0.8095 [0.7487, 0.8682] | 0.8199 | 0.8897 | 0.8824 | 526.8 |
| 12 | recursive_400_80 | fold_stem | vector | sí | 8 | 0.8081 [0.7433, 0.8639] | 0.8922 | 0.8468 | 0.7855 | 514.7 |
| 13 | markdown_600 | fold_stem | bm25 | sí | 3 | 0.8069 [0.7445, 0.8680] | 0.8125 | 0.8922 | 0.8873 | 361.9 |
| 14 | recursive_400_80 | fold_stem | vector | no | 8 | 0.8047 [0.7525, 0.8523] | 0.9461 | 0.8100 | 0.7508 | 11.4 |
| 15 | recursive_400_80 | fold_stem | hybrid | sí | 8 | 0.8024 [0.7328, 0.8598] | 0.8971 | 0.8265 | 0.7764 | 467.5 |

### Efectos por factor

![Efecto de chunking](assets/experiments-real/factor-chunking.svg)

![Efecto de analyzer](assets/experiments-real/factor-analyzer.svg)

![Efecto de retrieval](assets/experiments-real/factor-retrieval.svg)

![Efecto de rerank](assets/experiments-real/factor-rerank.svg)

![Efecto de k](assets/experiments-real/factor-k.svg)

![nDCG@5 por chunking y modo](assets/experiments-real/ndcg-by-chunking.svg)

| Factor | Nivel | nDCG medio |
|---|---|---:|
| chunking | fixed_400_80 | 0.6872 |
| chunking | recursive_400_80 | 0.7310 |
| chunking | markdown_600 | 0.7990 |
| chunking | markdown_300 | 0.7046 |
| analyzer | fold_stem | 0.7305 |
| retrieval | bm25 | 0.7130 |
| retrieval | vector | 0.7732 |
| retrieval | hybrid | 0.7052 |
| rerank | 0 | 0.6849 |
| rerank | 1 | 0.7760 |
| k | 3 | 0.6924 |
| k | 5 | 0.7305 |
| k | 8 | 0.7652 |

### Hallazgos

- En modo de recuperación, `vector` lidera el nDCG@5 marginal (0.7732) frente a `bm25` (0.7130); los intervalos se solapan.
- En reranker, `1` lidera el nDCG@5 marginal (0.7760) frente a `0` (0.6849); los intervalos se solapan.
- En chunking, `markdown_600` lidera el nDCG@5 marginal (0.7990) frente a `recursive_400_80` (0.7310); los intervalos se solapan.
- La profundidad k=8 maximizó el nDCG@k medio (0.7652); k no se compara con intervalos porque cada nivel usa su propio k.

### Limitaciones

- Solo se evalúa recuperación; la calidad de generación se mide en `docs/EVAL.md`.
- El conjunto sintético tiene n = 134 preguntas (68 con evidencia en las categorías seleccionadas); los intervalos son anchos.
- La base de conocimiento sintética tiene 86 fragmentos (16 documentos: 15 públicos y 1 interno).
- Las mediciones de latencia provienen de una sola máquina.

### Selección sobre dev y confirmación en test

La mejor configuración se elige por nDCG en las preguntas impares de `single_hop`, `multi_hop` y `paraphrase` (dev) y se confirma en el resto (test).

| Configuración | nDCG dev | nDCG test |
|---|---:|---:|
| markdown_600|fold_stem|bm25|rerank=1|k=5 | 0.8613 (n=34) | 0.7988 (n=34) |
| markdown_600|fold_stem|hybrid|rerank=1|k=5 | 0.8605 (n=34) | 0.7896 (n=34) |
| markdown_600|fold_stem|vector|rerank=1|k=5 | 0.8556 (n=34) | 0.7887 (n=34) |
| markdown_600|fold_stem|vector|rerank=0|k=5 | 0.8453 (n=34) | 0.8450 (n=34) |
| recursive_400_80|fold_stem|vector|rerank=1|k=5 | 0.8399 (n=34) | 0.7228 (n=34) |

### Limitaciones de la medición real

- La base de conocimiento y el conjunto dorado fueron escritos por el mismo agente: el solapamiento léxico es optimista.
- n = 134 preguntas sintéticas y una sola máquina: los intervalos son amplios.
- Evaluación solo de recuperación: la generación real se mide en `docs/EVAL.md`.

> Clínica ficticia con datos sintéticos — demostración de portafolio.
