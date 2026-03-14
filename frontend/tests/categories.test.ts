import test from "node:test";
import assert from "node:assert/strict";

import type { Category } from "@expense-manager/contracts";

import { mergeCategoryLabels, resolveCategoryLabel, OTHER_LABEL } from "../lib/categories.ts";

test("mergeCategoryLabels keeps backend order and appends extras once", () => {
  const categories: Category[] = [
    { id: "uncategorized", label: "Other", is_active: true, is_system: true },
    { id: "shopping", label: "Shopping", is_active: true, is_system: true },
  ];

  const merged = mergeCategoryLabels(categories, ["Shopping", "Travel", null]);

  assert.deepEqual(merged, ["Other", "Shopping", "Travel"]);
});

test("resolveCategoryLabel falls back to other and preserves legacy uncategorized labels", () => {
  assert.equal(resolveCategoryLabel(null), OTHER_LABEL);
  assert.equal(resolveCategoryLabel("Uncategorized"), OTHER_LABEL);
});
