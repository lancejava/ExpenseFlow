import type { ExpenseRecord, MoneyValue, PaymentStatus } from "@expense-manager/contracts";

import { resolveCategoryLabel } from "./categories.ts";
import { formatEnumLabel } from "./domain-options.ts";

export interface TransactionSummary {
  count: number;
  spending: MoneyValue;
  income: MoneyValue;
  uncategorized: number;
}

export function deriveTransactionSummary(records: ExpenseRecord[]): TransactionSummary {
  const currencyCode = records[0]?.total.currency_code ?? "USD";
  const spendingMinor = records
    .filter((record) => record.document_type !== "income")
    .reduce((sum, record) => sum + record.total.amount_minor, 0);
  const incomeMinor = records
    .filter((record) => record.document_type === "income")
    .reduce((sum, record) => sum + record.total.amount_minor, 0);

  return {
    count: records.length,
    spending: money(spendingMinor, currencyCode),
    income: money(incomeMinor, currencyCode),
    uncategorized: records.filter(isUncategorizedRecord).length,
  };
}

export function getTransactionDateKey(record: Pick<ExpenseRecord, "document_date" | "saved_at">) {
  const value = record.document_date ?? record.saved_at ?? null;
  if (!value) {
    return null;
  }
  return value.slice(0, 10);
}

export function formatTransactionDate(
  record: Pick<ExpenseRecord, "document_date" | "saved_at">,
  fallback = "Not dated"
) {
  const dateKey = getTransactionDateKey(record);
  if (!dateKey) {
    return fallback;
  }
  return formatIsoDate(dateKey);
}

export function formatSavedTimestamp(timestamp?: string | null, fallback = "Not saved yet") {
  if (!timestamp) {
    return fallback;
  }

  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) {
    return fallback;
  }

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function formatTransactionStatus(status?: PaymentStatus | "saved" | null) {
  return formatEnumLabel(status ?? "saved");
}

export function matchesTransactionDateRange(
  record: Pick<ExpenseRecord, "document_date" | "saved_at">,
  fromDate: string,
  toDate: string
) {
  const dateKey = getTransactionDateKey(record);
  if (!dateKey) {
    return fromDate === "" && toDate === "";
  }
  if (fromDate && dateKey < fromDate) {
    return false;
  }
  if (toDate && dateKey > toDate) {
    return false;
  }
  return true;
}

export function isUncategorizedRecord(record: Pick<ExpenseRecord, "category_label">) {
  return resolveCategoryLabel(record.category_label) === resolveCategoryLabel(null);
}

export function formatMonthYear(referenceDate: Date) {
  return new Intl.DateTimeFormat("en-US", {
    month: "long",
    year: "numeric",
  }).format(referenceDate);
}

export function formatIsoDate(dateKey: string, fallback = "Not dated") {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dateKey)) {
    return fallback;
  }

  const date = new Date(`${dateKey}T00:00:00Z`);
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}

function money(amountMinor: number, currencyCode: string): MoneyValue {
  return {
    amount_minor: amountMinor,
    currency_code: currencyCode,
  };
}
