# ADR 0004 — Quote-anchored golden dataset and chunk-invariant gold

## Context

Evaluation needs gold evidence that survives chunking experiments. Storing chunk
IDs in the dataset would tie the questions to one chunker and make the grid
meaningless; storing free-text answers would make retrieval metrics subjective
and hard to reproduce. The 134 questions must also state what the agent should
do (answer, abstain, block, escalate) and which key facts must appear.

## Decision

Anchor every evidence fact to a **verbatim quote** in `facts.yaml` and reference
facts by ID in `golden.v1.yaml`:

- `facts.yaml` holds `{id, doc, text, alt}` and a contract test asserts each
  `text` appears exactly once in its document after canonicalisation.
- Each question lists `ev` (fact IDs), `kf` (key facts), `mn` (must-not strings)
  and `exp` (expected behaviour).
- For any index variant, a fact's evidence unit is the set of chunks overlapping
  ≥ 50 % of its quote span (or any `alt` quote); gold chunk IDs are resolved per
  variant at evaluation time and written into the report.
- Retrieval metrics use the resolved units; generation metrics use key-fact
  coverage, citations, groundedness, pass rate, abstention and safety counters.
- Answers compare key facts on folded text (accents and case insensitive) while
  preserving punctuation and whitespace, so `$25.00` must match literally.

## Consequences

- The same golden set evaluates `fixed_400_80`, `recursive_400_80`,
  `markdown_600` and `markdown_300` without editing gold chunk IDs.
- A test ensures every answerable question resolves to ≥ 1 unit for every
  chunking of the default grid; a fact typo fails loudly instead of silently
  lowering recall.
- Quotes must be curated once and then kept byte-identical, which makes the
  dataset more expensive to author than free-text gold.
- The 50 % overlap threshold is a heuristic; boundary chunks can be counted as
  relevant. Reports expose the resolved IDs so the choice is auditable.

## Alternatives considered

- **Chunk IDs in the dataset**: rejected; couples gold to one chunker and breaks
  the experiment grid.
- **LLM-generated gold**: rejected; non-deterministic, unauditable and circular
  when the same model is evaluated.
- **Exact-span gold only**: rejected; too brittle across chunkers and heading
  context headers.
- **Answer-only grading**: rejected; it hides whether retrieval or generation
  caused a failure.
