import type { ExtractionDraft } from "@expense-manager/contracts";

export function hasLowConfidenceFields(draft: ExtractionDraft): boolean {
  return draft.field_confidence.some(
    (entry) => entry.confidence_level === "low" || entry.confidence_score < 0.75
  );
}
