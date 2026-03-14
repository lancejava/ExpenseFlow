import test from "node:test";
import assert from "node:assert/strict";

import type { DocumentRecord, ExpenseRecord, ExportJob } from "@expense-manager/contracts";

import {
  deriveCashFlowSeries,
  deriveCurrentMonthCashFlowSeries,
  deriveDashboardSummary,
} from "../lib/derived-data.ts";

const documents: DocumentRecord[] = [
  {
    id: "doc-1",
    status: "saved",
    document_type: "receipt",
    original_file_name: "sample-merchant.png",
    content_type: "image/png",
    source_type: "receipt",
    file_size_bytes: 1200,
    page_count: 1,
    storage_key: "documents/doc-1/sample-merchant.png",
    file_url: "/documents/doc-1/download",
    preview_url: "/documents/doc-1/file",
    processing_error: null,
    extraction_job_id: "job-1",
    uploaded_at: "2026-03-13T12:00:00Z",
    updated_at: "2026-03-13T12:01:00Z",
  },
  {
    id: "doc-2",
    status: "failed",
    document_type: "receipt",
    original_file_name: "duplicate-sample-merchant.png",
    content_type: "image/png",
    source_type: "receipt",
    file_size_bytes: 1200,
    page_count: 1,
    storage_key: "documents/doc-2/duplicate-sample-merchant.png",
    file_url: "/documents/doc-2/download",
    preview_url: "/documents/doc-2/file",
    processing_error: "ocr failed",
    extraction_job_id: "job-2",
    uploaded_at: "2026-03-13T12:02:00Z",
    updated_at: "2026-03-13T12:03:00Z",
  },
];

const exports: ExportJob[] = [];
const referenceDate = new Date("2026-03-13T12:00:00Z");

test("dashboard summary counts a saved expense when document_date is missing", () => {
  const expenses: ExpenseRecord[] = [
    {
      id: "exp-1",
      document_id: "doc-1",
      merchant_name: "Sample Merchant",
      document_type: "receipt",
      document_date: null,
      due_date: null,
      subtotal: null,
      tax: null,
      tip: null,
      total: { amount_minor: 3011, currency_code: "USD" },
      payment_status: "paid",
      category_label: "Other",
      reimbursement_flag: false,
      tax_related_flag: false,
      recurring_bill_flag: false,
      notes: null,
      line_items: [],
      review_metadata: null,
      saved_at: "2026-03-13T19:40:27Z",
    },
  ];

  const summary = deriveDashboardSummary(documents, expenses, exports, referenceDate);

  assert.equal(summary.total_spending.amount_minor, 3011);
  assert.equal(summary.transaction_count, 1);
  assert.equal(summary.saved_document_count, 1);
});

test("cash-flow series falls back to saved_at when document_date is missing", () => {
  const expenses: ExpenseRecord[] = [
    {
      id: "exp-1",
      document_id: "doc-1",
      merchant_name: "Sample Merchant",
      document_type: "receipt",
      document_date: null,
      due_date: null,
      subtotal: null,
      tax: null,
      tip: null,
      total: { amount_minor: 3011, currency_code: "USD" },
      payment_status: "paid",
      category_label: "Other",
      reimbursement_flag: false,
      tax_related_flag: false,
      recurring_bill_flag: false,
      notes: null,
      line_items: [],
      review_metadata: null,
      saved_at: "2026-03-13T19:40:27Z",
    },
  ];

  const series = deriveCashFlowSeries(expenses, referenceDate);
  const march = series.find((entry) => entry.key === "2026-03");

  assert.ok(march);
  assert.equal(march?.spending, 30.11);
});

test("current-month cash-flow series uses daily buckets for the active month", () => {
  const expenses: ExpenseRecord[] = [
    {
      id: "exp-1",
      document_id: "doc-1",
      merchant_name: "Sample Merchant",
      document_type: "receipt",
      document_date: "2026-03-13",
      due_date: null,
      subtotal: null,
      tax: null,
      tip: null,
      total: { amount_minor: 3011, currency_code: "USD" },
      payment_status: "paid",
      category_label: "Shopping",
      reimbursement_flag: false,
      tax_related_flag: false,
      recurring_bill_flag: false,
      notes: null,
      line_items: [],
      review_metadata: null,
      saved_at: "2026-03-13T19:40:27Z",
    },
  ];

  const series = deriveCurrentMonthCashFlowSeries(expenses, referenceDate);
  const marchThirteenth = series.find((entry) => entry.key === "2026-03-13");

  assert.equal(series.length, 31);
  assert.ok(marchThirteenth);
  assert.equal(marchThirteenth?.spending, 30.11);
});
