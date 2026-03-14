# Repository Operating Guide

This repository is a privacy-first, bankless, document-based expense management product. Build it like a disciplined startup codebase: clean boundaries, polished UX, strong correctness around money and dates, and a practical path from MVP to scale.

## Core Rules

- Plan before major implementation, schema changes, dependency additions, or architectural refactors.
- If a design source exists in the repo root, inspect it before changing the frontend. The current visual source of truth is `Premium Expense Management App.zip`.
- Keep business logic out of UI components and out of Next.js route layers.
- Keep FastAPI route handlers thin; orchestration belongs in services and repositories.
- Keep OCR, parsing, normalization, confidence scoring, categorization, storage, and export logic in separate backend modules.
- Prefer deterministic extraction and normalization first. Add AI fallback only behind an explicit backend interface and only for unresolved fields.
- Treat money values, totals, dates, due dates, payment status, and exported records as high-correctness areas.
- Store money in integer minor units with explicit `currency_code`.
- Preserve raw OCR output separately from normalized canonical values and user-corrected final values.
- Keep files small, readable, and purpose-specific. Split modules before they become hard to scan.
- Do not add dependencies without a short justification in the change summary or plan.
- Prefer typed contracts shared between frontend and backend over duplicated shapes.
- Build mobile-first, but keep desktop workflows first-class.
- Favor straightforward, testable architecture over clever abstractions or premature microservices.
- Use Tailwind CSS for frontend styling and keep the app PWA-ready.
- Work in small milestones. If validation fails, stop and fix before moving on.

## Repo Structure Expectations

- `frontend/`: Next.js App Router app, Tailwind design system, screen routes, feature modules, typed API usage.
- `backend/`: FastAPI API plus worker, domain logic, repositories, storage foundations, pipeline services, tests.
- `packages/contracts/`: shared TypeScript contracts aligned to backend schemas and planned API shapes.
- `docs/`: architecture and data model references that stay current with implementation.
- `skills/`: reusable agent workflows for reviews and maintenance passes.

## Completion Standards

- Run relevant lint, typecheck, build, and test commands before marking work complete.
- Call out anything not verified locally, including missing assets, missing environment variables, or network-restricted installs.
- Prefer small, reviewable changes that preserve a clean path to the first vertical slice:
  `upload -> queued extraction -> review -> save -> dashboard/records -> export`.
