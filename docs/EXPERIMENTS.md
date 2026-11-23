# Experimentos

Este documento se genera con `clinic-rag experiment report evals/results/experiments.fake.json --write docs/EXPERIMENTS.md --section fake` a partir del JSON comprometido. No se edita a mano: la prueba de drift falla si el contenido no coincide.

## Resumen

- Corrida: `run_01M8378TX1S2WG9T` (2026-11-23T03:30:22.753Z).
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
- Entorno: Python 3.12.13, Linux x86_64, backend vectorial `sqlite-vec`, fecha 2026-11-23T03:30:22.753Z.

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
| 1 | markdown_600 | fold_stem | bm25 | no | 8 | 0.7734 [0.7065, 0.8344] | 0.9020 | 0.7689 | 0.7456 | 1.2 |
| 2 | markdown_600 | fold_stem | bm25 | sí | 8 | 0.7610 [0.6944, 0.8218] | 0.9020 | 0.7538 | 0.7173 | 16.6 |
| 3 | markdown_600 | fold_stem | bm25 | no | 5 | 0.7496 [0.6725, 0.8170] | 0.8444 | 0.7640 | 0.7517 | 1.2 |
| 4 | markdown_600 | fold_stem | hybrid | sí | 8 | 0.7423 [0.6764, 0.8083] | 0.8836 | 0.7363 | 0.7058 | 15.7 |
| 5 | markdown_600 | fold_stem | bm25 | sí | 5 | 0.7290 [0.6553, 0.7994] | 0.8284 | 0.7493 | 0.7342 | 16.8 |
| 6 | markdown_600 | fold_stem | vector | sí | 8 | 0.7220 [0.6528, 0.7952] | 0.8419 | 0.7262 | 0.6906 | 17.1 |
| 7 | markdown_600 | fold_stem | bm25 | no | 3 | 0.7052 [0.6161, 0.7864] | 0.7402 | 0.7426 | 0.7377 | 1.1 |
| 8 | markdown_600 | fold_stem | hybrid | sí | 5 | 0.7035 [0.6279, 0.7787] | 0.7917 | 0.7277 | 0.7191 | 15.2 |
| 9 | markdown_600 | fold_stem | vector | sí | 5 | 0.6946 [0.6208, 0.7703] | 0.7819 | 0.7262 | 0.7141 | 17.2 |
| 10 | recursive_400_80 | fold_stem | bm25 | no | 8 | 0.6904 [0.6185, 0.7587] | 0.8493 | 0.7031 | 0.6572 | 1.1 |
| 11 | markdown_600 | fold_stem | bm25 | sí | 3 | 0.6840 [0.5962, 0.7643] | 0.7206 | 0.7279 | 0.7218 | 16.8 |
| 12 | markdown_600 | fold_stem | vector | no | 8 | 0.6817 [0.6056, 0.7560] | 0.8051 | 0.6981 | 0.6560 | 1.9 |
| 13 | markdown_600 | fold_stem | hybrid | no | 8 | 0.6788 [0.6175, 0.7403] | 0.8578 | 0.7148 | 0.6100 | 2.1 |
| 14 | recursive_400_80 | fold_stem | bm25 | sí | 8 | 0.6682 [0.5961, 0.7357] | 0.8284 | 0.6923 | 0.6446 | 15.2 |
| 15 | markdown_600 | fold_stem | hybrid | sí | 3 | 0.6569 [0.5703, 0.7426] | 0.6801 | 0.7108 | 0.7047 | 15.8 |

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
- La base de conocimiento sintética ronda los 100-150 fragmentos.
- Las mediciones de latencia provienen de una sola máquina.

> Clínica ficticia con datos sintéticos — demostración de portafolio.
