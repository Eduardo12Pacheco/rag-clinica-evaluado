# ADR 0005 — Fake vs real models and the CI gate

## Context

The product must run offline, deterministically and without API keys in CI, but
retrieval and generation quality can only be claimed from real models. The
evaluation harness therefore needs two profiles over the same pipeline: a
deterministic fake profile that gates regressions, and real Ollama/OpenAI runs
whose numbers are reported separately. A fake model tuned on the same golden set
must never be presented as quality evidence.

## Decision

Use two clearly labelled model profiles:

1. **Fake profile (CI).** `FakeEmbeddings` (256-dimensional deterministic hash
   vectors) and `HeuristicChatModel` (lexical classify/rewrite/grade/extractive
   generate) implement the production ports. Generation copies sentences from
   the cited context verbatim, so the deterministic citation validator can be
   exercised without network access. The fake profile gates the build on
   retrieval metrics and on absolute safety invariants (zero leaks, zero access
   violations, policy sentences exact), not on absolute answer quality.
2. **Real profile (local measurement).** Ollama `bge-m3` + `qwen2.5:7b-instruct`
   (optional OpenAI adapters) produce the committed real-model numbers, with
   environment metadata and bootstrap confidence intervals.
3. **Tuning happens once.** `HeuristicConfig.tau_rel` was tuned against gold
   relevance on the answerable categories with the default `markdown_600`
   chunker and frozen at the best F1 (ties toward the higher threshold):

   | tau_rel | precision | recall | F1 | tp | fp | fn |
   |---|---|---|---|---|---|---|
   | 0.30 | 0.3021 | 0.8529 | 0.4462 | 58 | 134 | 10 |
   | 0.35 | 0.3056 | 0.8088 | 0.4435 | 55 | 125 | 13 |
   | 0.40 | 0.3110 | 0.7500 | 0.4397 | 51 | 113 | 17 |
   | 0.45 | 0.3379 | 0.7206 | 0.4601 | 49 | 96 | 19 |
   | **0.50** | **0.3636** | **0.6471** | **0.4656** | **44** | **77** | **24** |
   | 0.55 | 0.3838 | 0.5588 | 0.4551 | 38 | 61 | 30 |
   | 0.60 | 0.3956 | 0.5294 | 0.4528 | 36 | 55 | 32 |

   The script is `scripts/tune_tau_rel.py`; re-running it is reproducible and
   the value must not be re-tuned silently.
4. **The synonym table is an explicit fake.** It emulates an LLM rewrite, so
   paraphrase-category fake numbers are an upper bound by construction. Reports
   label fake numbers "CI (fake models)" and real numbers "real models".

## Consequences

- CI is offline, deterministic and fast, and every safety invariant is exercised
  by the same graph code used in production.
- Fake retrieval/generation numbers are comparable across commits (regression
  signal) but cannot be quoted as product quality.
- Any change to the fake algorithms or to `tau_rel` requires re-running the
  tuning script and recording the new table; the real baseline stays the
  authority for defaults.
- Real-model availability (Ollama image, GPU) never blocks the unit/integration
  suite.

## Alternatives considered

- **Only real models in CI**: rejected; requires network, a GPU or slow CPU
  inference and is non-deterministic.
- **Only fake models everywhere**: rejected; would make quality claims that no
  committed command supports.
- **A recorded/mock HTTP model in CI**: rejected for the graph; it would test the
  transport, not the agent loop, and quality gates need full traces.
