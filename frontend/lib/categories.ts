import type { Category } from "@expense-manager/contracts";

export const OTHER_LABEL = "Other";
const LEGACY_FALLBACK_LABELS = new Set(["Uncategorized", OTHER_LABEL]);

export function resolveCategoryLabel(label?: string | null) {
  if (!label || LEGACY_FALLBACK_LABELS.has(label)) {
    return OTHER_LABEL;
  }
  return label;
}

export function mergeCategoryLabels(
  categories: Category[],
  extras: Array<string | null | undefined> = []
) {
  const labels: string[] = [];
  const seen = new Set<string>();

  for (const label of [
    ...categories.map((category) => category.label),
    ...extras.map((value) => resolveCategoryLabel(value)),
  ]) {
    if (!label || seen.has(label)) {
      continue;
    }
    seen.add(label);
    labels.push(label);
  }

  return labels;
}
