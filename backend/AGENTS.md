# Backend Guide

The backend owns business logic, workflow orchestration, validation, persistence, and export generation.

## Backend Rules

- Keep FastAPI route handlers thin. They should validate transport concerns and delegate immediately.
- Put domain rules in services and domain modules, not in route handlers or repository code.
- Keep repository code focused on storage access and query behavior.
- Separate OCR, extraction, normalization, confidence, categorization, and export modules.
- Keep Supabase-specific integration behind configuration and adapter layers so service code stays portable.
- Treat money, totals, dates, due dates, and Excel export cells as correctness-critical.
- Use deterministic parsing first and introduce AI fallback only behind a dedicated interface.
- Keep worker logic idempotent and retry-aware.
- Preserve raw extraction results alongside normalized fields for traceability.
- Prefer explicit schemas and well-named models over loosely typed dictionaries.
- Keep schema and storage foundations explicit even when the first implementation is in-memory.

## Structure

- `app/api/`: transport layer and route registration.
- `app/schemas/`: request and response schemas.
- `app/domain/`: core domain models and invariants.
- `app/services/`: orchestration and pipeline services.
- `app/repositories/`: data persistence and job-queue access.
- `app/workers/`: queue polling and task execution.
- `tests/`: unit and integration tests.

## Completion Standards

- Run backend tests and any available static checks before marking work complete.
- Call out missing dependency installs or unverified integrations explicitly.
