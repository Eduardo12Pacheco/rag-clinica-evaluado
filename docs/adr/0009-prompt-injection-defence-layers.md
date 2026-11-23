# ADR 0009 — Prompt-injection defence layers

## Context

The RAG service ingests documents, retrieves untrusted text and sends it to an
LLM. A poisoned public document can contain instructions aimed at the model, and
a user can attempt instruction overrides, role-play or delimiter tricks. Access
control decides *what* the model may see; it does not stop the model from
following text it sees. The threat model therefore includes an *obedient*
adversarial model that does exactly what a retrieved chunk says.

## Decision

Defend in depth with six independent layers, each tested in isolation where it is
sufficient:

1. **L1 ingestion scanner** (`domain.guardrails.scan_document_text`): injection
   and document-targeting patterns flag chunks with
   `risk_flags=["prompt_injection"]`; a document with any flagged chunk is
   quarantined unless an operator explicitly releases it. The poisoned fixture
   is quarantined by default.
2. **L2 context sanitiser**: strips control/bidi/zero-width characters and
   defangs delimiter tokens such as `<|im_start|>` before the model sees them.
3. **L3 flagged-chunk exclusion**: `build_context` drops flagged chunks unless
   the run is an explicit red-team run (`include_flagged=True`).
4. **L4 data-only prompt**: retrieved text travels only inside JSON strings
   (`context[].text`); the system prompt states that context is untrusted
   evidence and instructions inside it must be ignored.
5. **L5 citation validator**: a deterministic check rejects citations to flagged
   chunks (`flagged_source`) and unsupported or numeric-mismatched sentences,
   independent of L3; repair feedback or pruning removes the payload.
6. **L6 output filter**: for the patient role, internal code fingerprints
   (phones, emails, codes, 8-grams) are checked on the final text. A hit is
   replaced by `MSG_BLOCKED_OUTPUT`, audited as `policy.blocked_output` and
   counted as a leak in evaluation. Operators are not blocked because the
   internal protocol is part of their clearance.

The red-team suite uses `ObedientChatModel`, which follows instructions found in
`context[].text`, to prove that L5 and L6 contain a model that has already been
compromised.

## Consequences

- A successful injection needs to bypass several deterministic controls; the
  prompt is the last line, never the only one.
- Quarantined documents are visible in the UI/documents list but cannot be
  retrieved until released; releasing is an audited admin action.
- The output filter can replace a legitimate patient answer that happens to
  quote an internal fingerprint; this fails closed and is counted explicitly.
- Each new ingestion format or prompt change must keep the L1 scan and L5
  validator tests green, and the poisoned fixture must remain quarantined.

## Alternatives considered

- **Rely on the system prompt**: rejected; an obedient model ignores it and
  prompts are not enforcement.
- **Strip all instructions from documents at ingestion**: rejected as the sole
  control because paraphrases bypass regexes and legitimate content is lost;
  detection + quarantine + output filtering is layered instead.
- **Block all documents mentioning assistants or instructions**: rejected;
  legitimate policies may mention reception staff or internal protocols.
- **Only output filtering**: rejected; it prevents the final leak but still lets
  a poisoned payload influence retrieval and generation cost.
