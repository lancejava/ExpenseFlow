import test from "node:test";
import assert from "node:assert/strict";

import type { ExpenseRecord } from "@expense-manager/contracts";

import {
  deriveTransactionSummary,
  formatTransactionDate,
  getTransactionDateKey,
  matchesTransactionDateRange,
} from "../lib/transactions.ts";

const sampleRecord: ExpenseRecord = {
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
  category_label: null,
  reimbursement_flag: false,
  tax_related_flag: false,
  recurring_bill_flag: false,
  notes: null,
  line_items: [],
  review_metadata: null,
  saved_at: "2026-03-13T19:40:27Z",
};

test("transaction helpers fall back to saved_at when document_date is missing", () => {
  assert.equal(getTransactionDateKey(sampleRecord), "2026-03-13");
  assert.equal(formatTransactionDate(sampleRecord), "Mar 13, 2026");
});

test("date range filtering uses effective transaction date", () => {
  assert.equal(matchesTransactionDateRange(sampleRecord, "2026-03-01", "2026-03-31"), true);
  assert.equal(matchesTransactionDateRange(sampleRecord, "2026-03-14", ""), false);
});

test("transaction summary separates spending, income, and uncategorized counts", () => {
  const summary = deriveTransactionSummary([
    sampleRecord,
    {
      ...sampleRecord,
      id: "exp-2",
      document_type: "income",
      total: { amount_minor: 5000, currency_code: "USD" },
      category_label: "Income",
    },
  ]);

  assert.equal(summary.count, 2);
  assert.equal(summary.spending.amount_minor, 3011);
  assert.equal(summary.income.amount_minor, 5000);
  assert.equal(summary.uncategorized, 1);
});
