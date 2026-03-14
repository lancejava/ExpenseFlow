"use client";

import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  FilterX,
  Receipt,
  Search,
  TrendingDown,
  TrendingUp,
} from "lucide-react";

import type { Category, ExpenseRecord } from "@expense-manager/contracts";

import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { TransactionStatusBadge } from "@/components/transaction-status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listCategories, listExpenses } from "@/lib/api/expense-manager";
import { mergeCategoryLabels, resolveCategoryLabel } from "@/lib/categories";
import {
  ALL_FILTER_OPTION,
  FILTER_DOCUMENT_TYPE_OPTIONS,
  FILTER_PAYMENT_STATUS_OPTIONS,
  formatEnumLabel,
} from "@/lib/domain-options";
import { formatMoney } from "@/lib/formatters";
import {
  deriveTransactionSummary,
  formatSavedTimestamp,
  formatTransactionDate,
  matchesTransactionDateRange,
} from "@/lib/transactions";

const INPUT_CLASS_NAME =
  "h-11 w-full rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary";

export function RecordsScreen() {
  const [records, setRecords] = useState<ExpenseRecord[]>([]);
  const [systemCategories, setSystemCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState(ALL_FILTER_OPTION);
  const [status, setStatus] = useState(ALL_FILTER_OPTION);
  const [documentType, setDocumentType] = useState(ALL_FILTER_OPTION);
  const [reimbursement, setReimbursement] = useState(ALL_FILTER_OPTION);
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [expenseResponse, categoryResponse] = await Promise.all([
          listExpenses(),
          listCategories().catch(() => []),
        ]);
        if (!cancelled) {
          setRecords(expenseResponse);
          setSystemCategories(categoryResponse);
        }
      } catch (loadError) {
        if (!cancelled) {
          setError(
            loadError instanceof Error ? loadError.message : "Unable to load saved transactions.",
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const categoryOptions = useMemo(
    () => [
      ALL_FILTER_OPTION,
      ...mergeCategoryLabels(systemCategories, records.map((record) => record.category_label)),
    ],
    [systemCategories, records],
  );

  const filteredRecords = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();

    return records.filter((record) => {
      const matchesQuery =
        normalizedQuery === "" ||
        record.merchant_name.toLowerCase().includes(normalizedQuery) ||
        resolveCategoryLabel(record.category_label).toLowerCase().includes(normalizedQuery) ||
        (record.notes ?? "").toLowerCase().includes(normalizedQuery);
      const matchesCategory =
        category === ALL_FILTER_OPTION || resolveCategoryLabel(record.category_label) === category;
      const matchesStatus = status === ALL_FILTER_OPTION || record.payment_status === status;
      const matchesDocumentType =
        documentType === ALL_FILTER_OPTION || record.document_type === documentType;
      const matchesReimbursement =
        reimbursement === ALL_FILTER_OPTION ||
        (reimbursement === "yes" ? record.reimbursement_flag : !record.reimbursement_flag);
      const matchesDate = matchesTransactionDateRange(record, fromDate, toDate);

      return (
        matchesQuery &&
        matchesCategory &&
        matchesStatus &&
        matchesDocumentType &&
        matchesReimbursement &&
        matchesDate
      );
    });
  }, [category, documentType, fromDate, query, records, reimbursement, status, toDate]);

  const visibleSummary = useMemo(
    () => deriveTransactionSummary(filteredRecords),
    [filteredRecords],
  );

  const filtersActive =
    query !== "" ||
    category !== ALL_FILTER_OPTION ||
    status !== ALL_FILTER_OPTION ||
    documentType !== ALL_FILTER_OPTION ||
    reimbursement !== ALL_FILTER_OPTION ||
    fromDate !== "" ||
    toDate !== "";

  function resetFilters() {
    setQuery("");
    setCategory(ALL_FILTER_OPTION);
    setStatus(ALL_FILTER_OPTION);
    setDocumentType(ALL_FILTER_OPTION);
    setReimbursement(ALL_FILTER_OPTION);
    setFromDate("");
    setToDate("");
  }

  return (
    <div>
      <PageHeader
        title="Transactions"
        subtitle="Canonical saved records created from reviewed documents."
        action={
          filtersActive ? (
            <Button variant="outline" onClick={resetFilters}>
              <FilterX className="mr-2 h-4 w-4" />
              Clear filters
            </Button>
          ) : null
        }
      />

      <div className="space-y-6 px-4 pb-8 lg:px-8">
        {error ? (
          <Card className="border-destructive/20 bg-destructive/5 p-5 text-sm text-destructive">
            {error}
          </Card>
        ) : null}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            title="Visible transactions"
            value={loading ? "..." : visibleSummary.count}
            subtitle={`${records.length} saved total`}
            icon={Receipt}
          />
          <StatCard
            title="Visible spending"
            value={loading ? "..." : formatMoney(visibleSummary.spending)}
            subtitle="Expense transactions"
            icon={TrendingDown}
          />
          <StatCard
            title="Visible income"
            value={loading ? "..." : formatMoney(visibleSummary.income)}
            subtitle="Income transactions"
            icon={TrendingUp}
          />
          <StatCard
            title="Needs category review"
            value={loading ? "..." : visibleSummary.uncategorized}
            subtitle="Other"
            icon={AlertCircle}
          />
        </div>

        <Card className="p-5">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
            <label className="relative xl:col-span-2">
              <span className="mb-1 block text-xs font-medium text-muted-foreground">
                Search
              </span>
              <Search className="pointer-events-none absolute left-3 top-[2.1rem] h-4 w-4 text-muted-foreground" />
              <input
                className={`${INPUT_CLASS_NAME} pl-10`}
                placeholder="Search merchant, notes, or category"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>
            <FilterSelect
              label="Category"
              value={category}
              options={categoryOptions}
              onChange={setCategory}
            />
            <FilterSelect
              label="Status"
              value={status}
              options={FILTER_PAYMENT_STATUS_OPTIONS}
              onChange={setStatus}
            />
            <FilterSelect
              label="Document type"
              value={documentType}
              options={FILTER_DOCUMENT_TYPE_OPTIONS}
              onChange={setDocumentType}
            />
            <FilterSelect
              label="Reimbursement"
              value={reimbursement}
              options={[ALL_FILTER_OPTION, "yes", "no"]}
              onChange={setReimbursement}
            />
            <DateFilter label="From" value={fromDate} onChange={setFromDate} />
            <DateFilter label="To" value={toDate} onChange={setToDate} />
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
            <p className="text-sm text-muted-foreground">
              {loading
                ? "Loading saved transactions..."
                : `Showing ${filteredRecords.length} of ${records.length} saved transactions.`}
            </p>
            {filtersActive ? (
              <Button variant="secondary" size="sm" onClick={resetFilters}>
                Reset all filters
              </Button>
            ) : null}
          </div>
        </Card>

        {loading ? (
          <Card className="p-8 text-sm text-muted-foreground">
            Loading saved transactions...
          </Card>
        ) : filteredRecords.length === 0 ? (
          <Card className="p-8 text-sm text-muted-foreground">
            No saved transactions match the current filters yet.
          </Card>
        ) : (
          <>
            <Card className="hidden overflow-hidden lg:block">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[980px] text-left">
                  <thead className="bg-secondary/70 text-sm text-muted-foreground">
                    <tr>
                      {[
                        "Merchant",
                        "Transaction date",
                        "Saved",
                        "Category",
                        "Type",
                        "Status",
                        "Total",
                        "Flags",
                      ].map((heading) => (
                        <th className="px-5 py-4 font-medium" key={heading}>
                          {heading}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {filteredRecords.map((record) => (
                      <tr className="border-t border-border align-top" key={record.id}>
                        <td className="px-5 py-4">
                          <div className="font-medium">{record.merchant_name}</div>
                          <div className="mt-1 max-w-sm text-xs text-muted-foreground">
                            {record.notes || "Reviewed transaction"}
                          </div>
                        </td>
                        <td className="px-5 py-4 text-sm">
                          <div>{formatTransactionDate(record)}</div>
                          <div className="mt-1 text-xs text-muted-foreground">
                            {record.document_date ? "Document date" : "Saved date fallback"}
                          </div>
                        </td>
                        <td className="px-5 py-4 text-sm text-muted-foreground">
                          {formatSavedTimestamp(record.saved_at)}
                        </td>
                        <td className="px-5 py-4">{resolveCategoryLabel(record.category_label)}</td>
                        <td className="px-5 py-4">{formatEnumLabel(record.document_type || "other")}</td>
                        <td className="px-5 py-4">
                          <TransactionStatusBadge status={record.payment_status} />
                        </td>
                        <td className="px-5 py-4 text-right font-semibold">
                          {formatMoney(record.total)}
                        </td>
                        <td className="px-5 py-4">
                          <div className="flex flex-wrap gap-2">
                            {renderFlags(record)}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            <div className="grid gap-4 lg:hidden">
              {filteredRecords.map((record) => (
                <Card className="p-5" key={record.id}>
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <div className="font-semibold">{record.merchant_name}</div>
                      <div className="mt-1 text-sm text-muted-foreground">
                        {resolveCategoryLabel(record.category_label)} •{" "}
                        {formatTransactionDate(record)}
                      </div>
                    </div>
                    <div className="text-right font-semibold">{formatMoney(record.total)}</div>
                  </div>

                  <div className="mt-3 text-xs text-muted-foreground">
                    Saved {formatSavedTimestamp(record.saved_at)}
                  </div>

                  {record.notes ? (
                    <div className="mt-3 text-sm text-muted-foreground">{record.notes}</div>
                  ) : null}

                  <div className="mt-4 flex flex-wrap gap-2">
                    <Badge>{formatEnumLabel(record.document_type || "other")}</Badge>
                    <TransactionStatusBadge status={record.payment_status} />
                    {renderFlags(record)}
                  </div>
                </Card>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function DateFilter({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="grid gap-1">
      <span className="text-xs font-medium text-muted-foreground">{label}</span>
      <input
        className={INPUT_CLASS_NAME}
        type="date"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}) {
  return (
    <label className="grid gap-1">
      <span className="text-xs font-medium text-muted-foreground">{label}</span>
      <select
        className={INPUT_CLASS_NAME}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {options.map((option) => (
          <option key={option} value={option}>
            {option === ALL_FILTER_OPTION ? "All" : formatEnumLabel(option)}
          </option>
        ))}
      </select>
    </label>
  );
}

function renderFlags(record: ExpenseRecord) {
  const flags = [
    record.reimbursement_flag ? "Reimbursement" : null,
    record.tax_related_flag ? "Tax related" : null,
    record.recurring_bill_flag ? "Recurring" : null,
  ].filter(Boolean);

  if (flags.length === 0) {
    return <span className="text-xs text-muted-foreground">None</span>;
  }

  return flags.map((flag) => <Badge key={flag}>{flag}</Badge>);
}
