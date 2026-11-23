# ADR 0006 — Chunking strategies, experiment grid and analyzer ablation

## Context

Chunk size and boundaries change retrieval quality, but the "best" configuration
cannot be asserted without measuring. The repository must also demonstrate
retrieval engineering beyond a single hard-coded splitter, and keep the default
stable enough to compare runs across commits.

## Decision

Implement three strategies behind `ChunkingStrategy`:

1. **fixed** — fixed character window with overlap, snapped to word boundaries.
2. **recursive** — separator hierarchy (`\n\n`, `\n`, `. `, `; `, `, `, ` `)
   with greedy merge and overlap made of trailing whole pieces.
3. **markdown** — ATX headings levels 1–3 define sections and `heading_path`;
   oversized sections fall back to recursive splitting.

All strategies satisfy the same invariants: `canonical[start:end] == text`
(trimmed), every non-whitespace character covered, deterministic, no empty
chunks and bounded size except for an unbreakable token. `index_text` prepends
`title › heading_path` so retrieval sees context the chunk text may omit.

Experiments use a declared YAML grid: default `4 chunkings × 3 retrieval modes ×
2 rerank × 3 k = 72` runs, plus an `analyzer` preset that compares `fold` against
`fold_stem` on `markdown_600`. Each (chunking, analyzer, embedder) builds one
ephemeral index; runs report recall, full recall, MRR, nDCG and context precision
with bootstrap intervals, and a report renderer writes the comparison and SVG
factor charts. The default (`markdown_600`, `vector`, rerank off, k = 5) changes
only under the real-model rule of ADR 0005/T20.

## Consequences

- Chunking is an experiment dimension, not a constant; committed reports make
  the trade-offs visible.
- The markdown strategy preserves section context and gives better nDCG than
  fixed windows on the fake grid, but its chunks can be longer and fewer.
- Every grid cell pays the cost of an ephemeral index per chunker/embedder, which
  is acceptable for a synthetic corpus and keeps runs isolated.
- The analyzer ablation shows that stemming helps Spanish morphology
  (`cancelación`/`cancelar`) while accent folding alone handles typos such as
  `Limpiéza`.
- Reports must be regenerated from committed JSON; the drift test fails when a
  table is edited by hand.

## Alternatives considered

- **One semantic chunker with an embedding model**: rejected; adds a second model
  and does not expose the engineering trade-off.
- **Sentence-window retrieval**: attractive, but needs a parent-child store and
  complicates gold resolution; left out of v0.1.0.
- **Tune chunking by eye**: rejected; the experiment grid exists precisely to
  replace intuition with measured numbers.
