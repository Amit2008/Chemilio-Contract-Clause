# AI Usage Log

This file is intended to make the AI process visible for reviewers. It should be updated while iterating on prompts and implementation.

## Iteration 1: Initial Extraction Prompt

Goal:
Extract every substantive legal clause from contract text while preserving original wording.

Prompt:

```text
You extract clauses from legal contracts.

Outcome:
Return every substantive legal clause in the provided contract text. A clause is a section, numbered paragraph, heading-led provision, schedule provision, or standalone legal obligation/right/remedy. Preserve the original wording.

Rules:
- Do not invent clauses or summarize instead of extracting.
- Each clause text must be copied from the document text, except normalize whitespace.
- Include boilerplate and schedules if they contain legal obligations, rights, definitions, warranties, limitations, termination, payment, governing law, confidentiality, IP, data/privacy, liability, indemnity, dispute resolution, notices, assignment, amendments, or signatures.
- If a clause spans pages, keep it as one clause.
- If boundaries are ambiguous, prefer fewer larger clauses over splitting sentences too aggressively.
- Use clause_type as a short business/legal category, e.g. definitions, payment, confidentiality, termination, liability, governing_law, miscellaneous, signature, unknown.
- Return concise clause objects with only id, title, type, and original clause text.

Document:
{document_text}
```

Observed issue:
Not yet evaluated against real contracts.

Decision:
Use this as the first baseline, then tune only after seeing concrete misses or over-splitting.

Tradeoff:
The prompt asks for broad coverage but keeps the API response lean. This makes the demo easier to review, at the cost of not exposing audit fields like confidence, evidence, model, or token usage.

Result:
Implemented as `EXTRACTION_PROMPT` in `app/services/llm_extractor.py`.

## Model Choice Debate

Recommendation:
Use `gpt-5.5` for production extraction and `gpt-5.4-mini` for cheaper development runs.

Reasoning:
This task requires long-context legal text understanding, careful boundary detection, and reliable JSON. The higher-quality model is appropriate for final extraction quality. The cheaper fallback is useful while testing prompt shape, endpoint wiring, and fixture behavior.

Tradeoff:
`gpt-5.5` costs more, so production should add caching, background jobs, and evaluation-driven reasoning effort. The initial reasoning effort is `low`; increase only if sample contracts show measurable misses.

## Structured Output Debate

Recommendation:
Use Structured Outputs and Pydantic validation.

Alternatives considered:
- JSON mode: valid JSON but weaker schema adherence.
- Prompt-only JSON: simple but fragile.
- Function calling: useful when the model needs to invoke tools, but this service only needs a structured response.

Tradeoff:
The schema is intentionally lean to fit strict structured output constraints, reduce repair loops, and return only reviewer-relevant clause data.

## Chunking Debate

Recommendation:
Chunk only when text exceeds a configurable character budget, with overlap.

Alternatives considered:
- Always chunk: simpler token bounds, but more merge errors.
- Always send full document: best clause continuity, but risky for very large files.
- Full semantic pre-segmentation: potentially better, but too much for the assignment budget.

Tradeoff:
The current merge step deduplicates exact text but does not semantically reconcile split clauses. This is acceptable for a take-home and documented as future work.
