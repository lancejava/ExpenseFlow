import test from "node:test";
import assert from "node:assert/strict";

import {
  CONFIDENCE_LEVELS,
  DOCUMENT_SOURCE_TYPES,
  DOCUMENT_TYPES,
  DOCUMENT_STATUSES,
  JOB_STATUSES,
  PAYMENT_STATUSES
} from "../src/index.ts";

test("document statuses include review state before save", () => {
  assert.deepEqual(DOCUMENT_STATUSES, [
    "uploaded",
    "queued",
    "processing",
    "ready_for_review",
    "saved",
    "failed"
  ]);
});

test("job statuses remain queue-oriented and explicit", () => {
  assert.equal(JOB_STATUSES.includes("claimed"), true);
  assert.equal(JOB_STATUSES.includes("completed"), true);
});

test("confidence levels stay compact for UI review states", () => {
  assert.deepEqual(CONFIDENCE_LEVELS, ["high", "medium", "low"]);
});

test("document source and document types support document-first ingestion", () => {
  assert.equal(DOCUMENT_SOURCE_TYPES.includes("photo"), true);
  assert.equal(DOCUMENT_TYPES.includes("bill"), true);
});

test("payment statuses cover bills and upcoming expenses", () => {
  assert.deepEqual(PAYMENT_STATUSES, ["pending", "paid", "due_soon", "overdue"]);
});
