---
name: readability-pass
description: Use when improving or reviewing readability in this repository, including file size, naming, UI/business-logic separation, compositional refactors, and code clarity without changing behavior.
---

# Readability Pass

Use this skill when code feels harder to scan, reason about, or safely modify.

## What to inspect

- the target files
- nearby tests
- relevant `AGENTS.md` guidance

## Workflow

1. Identify the hardest-to-read parts first.
2. Prefer behavior-preserving refactors: split oversized files, tighten names, remove duplicated branches, and extract focused helpers.
3. For UI work, preserve the existing design language and route structure instead of introducing a competing visual system.
4. Keep business logic out of UI components and keep route handlers thin.
5. Reduce implicit state and long parameter lists where practical.
6. Add short comments only when structure alone is not enough.
7. Preserve existing contracts unless the task explicitly includes interface changes.
8. Call out any readability issue that should be solved later instead of folding too much into one patch.

## Output shape

- Findings or changes grouped by readability risk
- Any deferred cleanup
- Verification performed
