---
name: test-gap-check
description: Use when reviewing test coverage for this repository, especially to find missing unit, integration, end-to-end, fixture, and correctness tests around money, dates, pipeline flow, and exports.
---

# Test Gap Check

Use this skill when adding features, reviewing a patch, or deciding what to test next.

## What to inspect

- changed files
- existing tests
- `PLANS.md`
- relevant schemas, services, and route handlers

## Workflow

1. Map the change to risk areas: money math, dates, OCR/extraction, review-before-save, exports, queue behavior, and mobile UX.
2. For frontend screen work, include responsive behavior, navigation flow, and loading/error states in the coverage map.
3. Identify current coverage by level: unit, integration, end-to-end, and golden fixtures.
4. Highlight missing assertions, not just missing files.
5. Prefer the smallest set of tests that would catch the highest-risk regressions.
6. Separate true gaps from nice-to-have coverage.
7. Note any brittle tests or places where the design makes testing harder than it should be.

## Output shape

- Existing coverage
- High-priority gaps
- Recommended next tests
- Design issues hurting testability
