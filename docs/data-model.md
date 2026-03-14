# Data Model

## Principles

- Preserve both raw machine output and user-corrected final output.
- Model due dates and recurring bills explicitly so future-expense workflows do not feel bolted on.
- Keep analytics and export needs visible in first-pass schema design.
- Store money in integer minor units plus `currency_code`.

## Key Entities

### User

- application identity
- preferences
- export defaults
- privacy controls

### Category

- user-owned or system-default category
- display name
- color/accent metadata
- active/inactive state

### Document

- original filename
- content type
- source type
- storage path
- upload timestamps
- document status
- source metadata such as page count and device hints when available

### Extraction Job

- job type
- queue status
- claim metadata
- retry timing
- failure details

### Raw Extraction

- raw OCR text
- parser output snapshot
- classified text lines with roles/tags
- field candidates and confidence scores
- extraction method
- confidence metadata
- timestamps

### Expense Record

- canonical reviewed record
- merchant or vendor
- document type
- expense date
- subtotal, tax, tip, total
- due date
- payment status
- category
- reimbursement flag
- tax-related flag
- recurring bill linkage
- notes

### Line Item

- description
- quantity
- unit price
- line total
- optional confidence metadata

### Recurring Bill

- recurrence cadence
- next due date
- linked category
- active/inactive state
- optional source template document

### Export Job

- export type
- filters
- requested/completed timestamps
- output storage path
- row count
- failure details

### Review Audit

- who reviewed
- when reviewed
- changed fields
- before/after payload snapshot references

### Income Record

- amount
- date
- source label
- notes

This supports dashboard cash-flow views without forcing income into expense semantics.

## Relationships

- One `document` can have many `extraction_job` attempts.
- One `document` can have many raw extraction snapshots but only one current draft.
- One reviewed `document` creates one canonical `expense_record`.
- One `expense_record` can have many `line_item` rows.
- One `recurring_bill` can be referenced by many future `expense_record` entries.
- One `export_job` references many `expense_record` rows through filter criteria, not direct hard links.

## Future Extension Points

- multi-user organizations
- better analytics aggregates
- more export templates
- AI-assisted extraction fallback
- richer bill reminders
- audit-friendly change histories
