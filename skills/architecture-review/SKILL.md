---
name: architecture-review
description: Use when reviewing or planning architecture for this repository, especially for service boundaries, dependency choices, job flow, contracts, scalability, and correctness-sensitive changes.
---

# Architecture Review

Review architecture before major implementation, refactors, or new infrastructure.

## What to inspect

- `AGENTS.md`
- `PLANS.md`
- `docs/architecture.md`
- `docs/data-model.md`
- `frontend/AGENTS.md`
- `backend/AGENTS.md`
- any design source in the repo root such as `Premium Expense Management App.zip`
- any files directly related to the change

## Workflow

1. Summarize the current implementation shape and the change being proposed.
2. Compare 2-3 viable approaches before recommending one.
3. Prefer the simplest scalable option that preserves clean boundaries.
4. Check that frontend, backend API, worker, storage, and shared contracts each own explicit responsibilities.
5. For frontend architecture or layout work, inspect the design source before recommending structure changes.
6. Check high-correctness zones carefully: money, totals, dates, due dates, exported records, and review-before-save behavior.
7. Call out hidden coupling, dependency creep, premature infrastructure, and places where OCR, parsing, normalization, confidence, categorization, storage, and export are bleeding together.
8. End with a recommendation, key tradeoffs, and the next safe implementation slice.

## Output shape

- Current shape
- Options compared
- Recommended direction
- Risks and tradeoffs
- Missing tests or validation
