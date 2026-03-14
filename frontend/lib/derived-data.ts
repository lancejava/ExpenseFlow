import type {
  DashboardSummary,
  DocumentRecord,
  ExpenseRecord,
  ExportJob,
  MoneyValue,
  RecurringBill,
} from "@expense-manager/contracts";

import { resolveCategoryLabel } from "./categories.ts";
import { getTransactionDateKey, isUncategorizedRecord } from "./transactions.ts";

const CATEGORY_COLORS = [
  "#5b7fff",
  "#10b981",
  "#f59e0b",
  "#ef4444",
  "#0ea5e9",
  "#8b5cf6",
] as const;

export function deriveDashboardSummary(
  documents: DocumentRecord[],
  expenses: ExpenseRecord[],
  exports: ExportJob[],
  referenceDate = new Date()
): DashboardSummary {
  const monthExpenses = expenses.filter((expense) => isCurrentMonth(expense, referenceDate));
  const spendingMinor = monthExpenses
    .filter((expense) => expense.document_type !== "income")
    .reduce((sum, expense) => sum + expense.total.amount_minor, 0);
  const incomeMinor = monthExpenses
    .filter((expense) => expense.document_type === "income")
    .reduce((sum, expense) => sum + expense.total.amount_minor, 0);
  const currencyCode = monthExpenses[0]?.total.currency_code ?? "USD";

  return {
    total_spending: money(spendingMinor, currencyCode),
    total_income: money(incomeMinor, currencyCode),
    net_cash_flow: money(incomeMinor - spendingMinor, currencyCode),
    transaction_count: monthExpenses.length,
    saved_document_count: documents.filter((document) => document.status === "saved").length,
    bills_due_soon: expenses.filter((expense) =>
      expense.payment_status === "due_soon" || expense.payment_status === "overdue"
    ).length,
    uncategorized_items: expenses.filter(isUncategorizedRecord).length,
    exports_created: exports.length,
  };
}

export function deriveCategoryBreakdown(
  expenses: ExpenseRecord[],
  referenceDate = new Date()
) {
  const monthExpenses = expenses.filter(
    (expense) => isCurrentMonth(expense, referenceDate) && expense.document_type !== "income"
  );
  const totals = new Map<string, number>();
  for (const expense of monthExpenses) {
    const label = resolveCategoryLabel(expense.category_label);
    totals.set(label, (totals.get(label) ?? 0) + expense.total.amount_minor);
  }
  return [...totals.entries()]
    .map(([name, value], index) => ({
      name,
      value: value / 100,
      color: CATEGORY_COLORS[index % CATEGORY_COLORS.length],
    }))
    .sort((left, right) => right.value - left.value);
}

export function deriveCashFlowSeries(expenses: ExpenseRecord[], referenceDate = new Date()) {
  const series = lastSixMonths(referenceDate).map(({ key, label }) => ({
    key,
    label,
    spending: 0,
    income: 0,
  }));

  for (const expense of expenses) {
    const key = expenseMonthKey(expense);
    if (!key) {
      continue;
    }
    const bucket = series.find((entry) => entry.key === key);
    if (!bucket) {
      continue;
    }
    if (expense.document_type === "income") {
      bucket.income += expense.total.amount_minor / 100;
    } else {
      bucket.spending += expense.total.amount_minor / 100;
    }
  }
  return series;
}

export function deriveCurrentMonthCashFlowSeries(
  expenses: ExpenseRecord[],
  referenceDate = new Date()
) {
  const year = referenceDate.getFullYear();
  const monthIndex = referenceDate.getMonth();
  const dayCount = new Date(year, monthIndex + 1, 0).getDate();
  const series = Array.from({ length: dayCount }, (_, index) => {
    const date = new Date(year, monthIndex, index + 1);
    const key = date.toISOString().slice(0, 10);
    return {
      key,
      label: String(index + 1),
      full_label: date.toLocaleDateString("en-US", { month: "short", day: "numeric" }),
      spending: 0,
      income: 0,
    };
  });
  const byDay = new Map(series.map((entry) => [entry.key, entry]));

  for (const expense of expenses) {
    const key = expenseDateKey(expense);
    if (!key || !key.startsWith(referenceDate.toISOString().slice(0, 7))) {
      continue;
    }
    const bucket = byDay.get(key);
    if (!bucket) {
      continue;
    }
    if (expense.document_type === "income") {
      bucket.income += expense.total.amount_minor / 100;
    } else {
      bucket.spending += expense.total.amount_minor / 100;
    }
  }

  return series;
}

export function deriveRecurringBills(expenses: ExpenseRecord[]): RecurringBill[] {
  return expenses
    .filter((expense) => expense.recurring_bill_flag || expense.payment_status !== "paid")
    .filter((expense) => Boolean(expense.due_date))
    .map((expense) => ({
      id: expense.id,
      label: expense.merchant_name,
      cadence: "monthly" as const,
      next_due_date: expense.due_date ?? new Date().toISOString().slice(0, 10),
      amount: expense.total,
      category_label: resolveCategoryLabel(expense.category_label),
      status: expense.payment_status ?? "pending",
    }))
    .sort((left, right) => left.next_due_date.localeCompare(right.next_due_date));
}

export function deriveTopMerchants(expenses: ExpenseRecord[]) {
  const totals = new Map<string, number>();
  for (const expense of expenses.filter((entry) => entry.document_type !== "income")) {
    totals.set(expense.merchant_name, (totals.get(expense.merchant_name) ?? 0) + expense.total.amount_minor);
  }
  return [...totals.entries()]
    .map(([name, amount]) => ({ name, amount: amount / 100 }))
    .sort((left, right) => right.amount - left.amount)
    .slice(0, 6);
}

export function averageTransactionSize(expenses: ExpenseRecord[]) {
  const spendExpenses = expenses.filter((expense) => expense.document_type !== "income");
  if (spendExpenses.length === 0) {
    return money(0, "USD");
  }
  const totalMinor = spendExpenses.reduce((sum, expense) => sum + expense.total.amount_minor, 0);
  return money(Math.round(totalMinor / spendExpenses.length), spendExpenses[0].total.currency_code);
}

export function totalMoney(expenses: ExpenseRecord[], kind: "income" | "spending") {
  const filtered = expenses.filter((expense) =>
    kind === "income" ? expense.document_type === "income" : expense.document_type !== "income"
  );
  const currencyCode = filtered[0]?.total.currency_code ?? "USD";
  const totalMinor = filtered.reduce((sum, expense) => sum + expense.total.amount_minor, 0);
  return money(totalMinor, currencyCode);
}

function money(amountMinor: number, currencyCode: string): MoneyValue {
  return {
    amount_minor: amountMinor,
    currency_code: currencyCode,
  };
}

function isCurrentMonth(expense: ExpenseRecord, referenceDate = new Date()) {
  const key = expenseMonthKey(expense);
  if (!key) {
    return false;
  }
  return key === referenceDate.toISOString().slice(0, 7);
}

function expenseMonthKey(expense: ExpenseRecord) {
  const value = expenseDateKey(expense);
  if (!value) {
    return null;
  }
  return value.slice(0, 7);
}

function expenseDateKey(expense: ExpenseRecord) {
  return getTransactionDateKey(expense);
}

function lastSixMonths(referenceDate = new Date()) {
  return Array.from({ length: 6 }, (_, index) => {
    const date = new Date(referenceDate.getFullYear(), referenceDate.getMonth() - (5 - index), 1);
    return {
      key: date.toISOString().slice(0, 7),
      label: date.toLocaleString("en-US", { month: "short" }),
    };
  });
}
