import test from "node:test";
import assert from "node:assert/strict";

import type { ExtractionDraft } from "@expense-manager/contracts";

import { hasLowConfidenceFields } from "../lib/validation/review.ts";

const sampleDraft: ExtractionDraft = {
  document_id: "doc-123",
  merchant_name: "Sample Merchant",
  document_date: "2026-03-13",
  due_date: null,
  subtotal: { amount_minor: 1850, currency_code: "USD" },
  tax: { amount_minor: 148, currency_code: "USD" },
  tip: { amount_minor: 300, currency_code: "USD" },
  total: { amount_minor: 2298, currency_code: "USD" },
  category_hint: "Meals",
  raw_text_excerpt: "Sample Merchant 22.98",
  line_items: [],
  review_status: "pending_review",
  field_confidence: [
    {
      field_name: "merchant_name",
      confidence_score: 0.94,
      confidence_level: "high",
      source: "deterministic",
      note: null
    },
    {
      field_name: "total",
      confidence_score: 0.51,
      confidence_level: "low",
      source: "ocr",
      note: "Total and subtotal are inconsistent."
    }
  ]
};

test("detects low-confidence draft fields", () => {
  assert.equal(hasLowConfidenceFields(sampleDraft), true);
});

test("returns false when every field is confidently extracted", () => {
  const confidentDraft: ExtractionDraft = {
    ...sampleDraft,
    field_confidence: sampleDraft.field_confidence.map((entry) => ({
      ...entry,
      confidence_score: 0.93,
      confidence_level: "high"
    }))
  };

  assert.equal(hasLowConfidenceFields(confidentDraft), false);
});
