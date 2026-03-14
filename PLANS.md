# Product Plan

## Intended Architecture

- `frontend`: Next.js App Router + TypeScript + Tailwind CSS, mobile-first, PWA-ready structure.
- `backend`: FastAPI API plus a worker process, with deterministic extraction and export orchestration.
- `platform`: Supabase for Postgres, Auth, and Storage.
- `queue`: Postgres-backed extraction and export jobs with a clear upgrade path to stronger retry semantics later.
- `contracts`: shared TypeScript shapes in `packages/contracts`.

## Architecture Choice

- `Next.js-only full stack`: fastest to start, but weak boundary control for OCR, file workflows, and Python-based Excel generation.
- `Next.js + FastAPI + worker`: best balance of simplicity, typed boundaries, readable code, and future async processing. Recommended.
- `Microservices mesh`: too much infrastructure for MVP and not justified yet.

## Roadmap

### Phase 0 — Inspect and Plan

- inspect the repo and design assets
- compare architecture options
- update repo guidance and design/data docs

### Phase 1 — Foundation

- Tailwind-based Next.js app shell with all primary routes
- PWA-ready app metadata
- backend configuration, health/status endpoints, storage foundation, Supabase config foundation
- schema foundation and environment examples
- baseline validation for frontend, contracts, backend

### Phase 2 — First Vertical Slice

- real upload API
- storage persistence
- extraction job creation
- raw OCR capture
- structured draft persistence
- review-before-save UI wired to backend
- saved expense appears in dashboard and records

### Phase 3 — Dashboard and Analytics

- summary cards backed by saved records
- category breakdown
- monthly spending vs income trends
- due-soon bills summary

### Phase 4 — Export

- export request flow
- workbook generation service
- export history
- at least one real `.xlsx` format

## Validation Commands By Milestone

### Phase 1

- `npm run lint`
- `npm run typecheck`
- `npm run test`
- `npm run build --workspace frontend`
- `source .venv/bin/activate && python -m compileall backend/app`
- `source .venv/bin/activate && pytest -q backend/tests`

### Phase 2+

- rerun all Phase 1 commands
- add workflow-specific API and integration assertions as features land

## Stop-And-Fix Rule

- If any validation command fails, stop the milestone, fix the failure, rerun the failed command, then rerun the milestone command set before continuing.

## Open Questions And Assumptions

- The current frontend design source of truth is `Premium Expense Management App.zip`, ported into the existing Next.js architecture rather than run as a separate Vite app.
- Supabase is the fixed platform target, but Phase 1 uses a local in-memory repository plus schema/config foundations so the codebase stays reviewable.
- AI fallback remains an extension point only; deterministic extraction is the default path.
- Income support is included in the schema and analytics model so dashboard cash-flow views do not need a redesign later.
