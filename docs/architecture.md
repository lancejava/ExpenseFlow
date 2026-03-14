# System Architecture

## Overview

The system is a two-app monorepo:

- `frontend`: Next.js App Router web app for upload, review, records, bills, analytics, export, and settings.
- `backend`: FastAPI API plus a worker process for OCR/extraction and export jobs.
- `Supabase`: Postgres, Auth, and Storage.

The product is bankless by design. Documents are the source of truth for ingestion, and reviewed structured records are the source of truth for analytics and exports.

## Frontend Responsibilities

- authentication session handling
- mobile-first navigation and screens
- document upload interaction and status display
- review-before-save editing UI
- records, bills, analytics, export, and settings screens
- typed API communication only

The frontend must not own canonical money/date normalization rules.

## Backend Responsibilities

- request validation and transport handling
- file/storage orchestration
- extraction job creation and worker processing
- OCR and deterministic parsing
- normalization and confidence scoring
- user-reviewed save flow
- canonical expense persistence
- export orchestration and workbook generation

## Upload To Export Flow

1. User uploads a document from web or mobile.
2. Backend stores file metadata and storage location.
3. Backend creates an extraction job.
4. Worker fetches the file and extracts embedded text or OCR output.
5. Backend preserves raw OCR output.
6. A line-role classifier labels OCR lines as merchant, payment field, summary, date, line item, metadata, contact, or chrome/noise.
7. Deterministic field resolvers link those classified lines into structured draft fields.
8. Confidence metadata is attached to extracted fields and candidate lines.
9. User reviews and corrects the draft.
10. Backend validates and normalizes the reviewed payload.
11. Reviewed merchant/category corrections are learned for future extraction and categorization.
12. Canonical expense records become visible in dashboard, records, bills, analytics, and exports.
13. Export jobs generate `.xlsx` files from canonical saved data, with a styled overview tab,
    human-readable detail tabs, and hidden audit references for traceability.

## Service Boundaries

- `ocr`: raw text extraction
- `extraction`: line-role classification, field candidate resolution, and raw-to-draft mapping
- `normalization`: canonical money/date/value cleanup
- `confidence`: field-level scoring
- `categorization`: merchant-memory and rule-based category suggestions
- `text_utils`: shared normalization/token/domain helpers used by extraction, categorization, and review learning
- `storage`: file persistence and retrieval
- `repositories`: persistence access patterns
- `export`: workbook generation and export orchestration

## Extraction Notes

- Extraction is intentionally split into small stages: OCR/text capture, line-role classification, merchant/amount/date resolution, confidence scoring, then user review.
- Merchant extraction and category suggestion share text/domain normalization utilities so profile learning and live extraction do not drift apart.
- Reviewed merchant corrections are stored as learned profiles; the system should improve from user feedback without adding company-specific rules to source code.

## Scaling Path

- Start with one FastAPI API service and one worker service against the same Postgres database.
- Use Postgres-backed job claiming first; move to a stronger queue only if retry/throughput demands justify it.
- Keep Supabase-specific code in adapters so auth/storage changes do not require domain rewrites.
- Add AI fallback as a provider-backed extraction extension, not as the default extraction path.
