import {
  DOCUMENT_SOURCE_TYPES,
  DOCUMENT_TYPES,
  PAYMENT_STATUSES,
  type DocumentSourceType,
} from "@expense-manager/contracts";

export const ALL_FILTER_OPTION = "all";

export const SOURCE_TYPE_LABELS: Record<DocumentSourceType, string> = {
  receipt: "Receipt",
  invoice: "Invoice",
  bill: "Bill",
  screenshot: "Screenshot",
  pdf: "PDF document",
  photo: "Document photo",
  other: "Other",
};

export const FILTER_PAYMENT_STATUS_OPTIONS = [ALL_FILTER_OPTION, ...PAYMENT_STATUSES];
export const FILTER_DOCUMENT_TYPE_OPTIONS = [ALL_FILTER_OPTION, ...DOCUMENT_TYPES];
export const EXPORT_PAYMENT_STATUS_OPTIONS = ["", ...PAYMENT_STATUSES];
export const DOCUMENT_SOURCE_TYPE_OPTIONS = DOCUMENT_SOURCE_TYPES;

export function formatEnumLabel(value: string) {
  if (!value) {
    return "";
  }
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}
