"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Download,
  Eye,
  FileText,
  Receipt,
  TrendingDown,
  TrendingUp,
  Upload,
} from "lucide-react";
import {
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type {
  DashboardSummary,
  DocumentRecord,
  ExpenseRecord,
  ExportJob,
} from "@expense-manager/contracts";

import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { TransactionStatusBadge } from "@/components/transaction-status-badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listDocuments, listExpenses, listExports } from "@/lib/api/expense-manager";
import { resolveCategoryLabel } from "@/lib/categories";
import {
  deriveCategoryBreakdown,
  deriveCurrentMonthCashFlowSeries,
  deriveDashboardSummary,
} from "@/lib/derived-data";
import { formatMoney } from "@/lib/formatters";
import {
  formatMonthYear,
  formatSavedTimestamp,
  formatTransactionDate,
} from "@/lib/transactions";

const EMPTY_DASHBOARD_SUMMARY: DashboardSummary = {
  total_spending: { amount_minor: 0, currency_code: "USD" },
  total_income: { amount_minor: 0, currency_code: "USD" },
  net_cash_flow: { amount_minor: 0, currency_code: "USD" },
  transaction_count: 0,
  saved_document_count: 0,
  bills_due_soon: 0,
  uncategorized_items: 0,
  exports_created: 0,
};

export function DashboardScreen() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [expenses, setExpenses] = useState<ExpenseRecord[]>([]);
  const [exports, setExports] = useState<ExportJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [referenceDate, setReferenceDate] = useState<Date | null>(null);

  useEffect(() => {
    let cancelled = false;
    setReferenceDate(new Date());

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [documentsResponse, expensesResponse, exportsResponse] = await Promise.all([
          listDocuments(),
          listExpenses(),
          listExports(),
        ]);
        if (cancelled) {
          return;
        }
        setDocuments(documentsResponse);
        setExpenses(expensesResponse);
        setExports(exportsResponse);
      } catch (loadError) {
        if (cancelled) {
          return;
        }
        setError(loadError instanceof Error ? loadError.message : "Unable to load dashboard.");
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

  const summary = referenceDate
    ? deriveDashboardSummary(documents, expenses, exports, referenceDate)
    : EMPTY_DASHBOARD_SUMMARY;
  const categoryBreakdown = referenceDate ? deriveCategoryBreakdown(expenses, referenceDate) : [];
  const cashFlowSeries = referenceDate
    ? deriveCurrentMonthCashFlowSeries(expenses, referenceDate)
    : [];
  const currentMonthLabel = referenceDate ? formatMonthYear(referenceDate) : "Current month";
  const recentTransactions = expenses.slice(0, 5);
  const recentSavedDocuments = documents
    .filter((document) => document.status === "saved")
    .slice(0, 5);
  const pending = loading || referenceDate === null;

  return (
    <div>
      <PageHeader
        title="Dashboard"
        subtitle="Your live expense ingestion overview"
        action={
          <div className="flex gap-2">
            <Link href="/upload">
              <Button variant="outline">
                <Upload className="mr-2 h-4 w-4" />
                Upload Document
              </Button>
            </Link>
            <Link href="/export">
              <Button>
                <Download className="mr-2 h-4 w-4" />
                Export to Excel
              </Button>
            </Link>
          </div>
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
            title="Total Spending"
            value={pending ? "..." : formatMoney(summary.total_spending)}
            subtitle="This month"
            icon={TrendingDown}
          />
          <StatCard
            title="Total Income"
            value={pending ? "..." : formatMoney(summary.total_income)}
            subtitle="This month"
            icon={TrendingUp}
          />
          <StatCard
            title="Net Cash Flow"
            value={pending ? "..." : formatMoney(summary.net_cash_flow)}
            subtitle="Income minus spending"
            icon={TrendingUp}
          />
          <StatCard
            title="Saved Transactions"
            value={pending ? "..." : summary.transaction_count}
            subtitle="This month"
            icon={Receipt}
          />
        </div>

        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[
            ["Saved documents", summary.saved_document_count],
            ["Bills due soon", summary.bills_due_soon],
            ["Other items", summary.uncategorized_items],
            ["Exports created", summary.exports_created],
          ].map(([label, value]) => (
            <Card className="p-5" key={label}>
              <div className="text-sm text-muted-foreground">{label}</div>
              <div className="mt-2 text-2xl font-semibold tracking-tight">
                {pending ? "..." : value}
              </div>
            </Card>
          ))}
        </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1.25fr_0.95fr]">
          <Card className="p-6">
            <div className="mb-5">
              <h2 className="text-base font-semibold">{currentMonthLabel} spending vs income</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Daily totals from saved records in {currentMonthLabel}.
              </p>
            </div>
            <ResponsiveContainer width="100%" height={320}>
              <LineChart data={cashFlowSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
                <XAxis
                  dataKey="label"
                  stroke="#6b7280"
                  fontSize={12}
                  tickLine={false}
                  axisLine={false}
                  interval="preserveStartEnd"
                  minTickGap={12}
                />
                <YAxis stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                <Tooltip labelFormatter={(_, payload) => payload?.[0]?.payload?.full_label ?? _} />
                <Line
                  type="monotone"
                  dataKey="spending"
                  stroke="#5b7fff"
                  strokeWidth={3}
                  dot={{ fill: "#5b7fff", r: 4 }}
                />
                <Line
                  type="monotone"
                  dataKey="income"
                  stroke="#10b981"
                  strokeWidth={3}
                  dot={{ fill: "#10b981", r: 4 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </Card>

          <Card className="p-6">
            <div className="mb-5">
              <h2 className="text-base font-semibold">Spending breakdown</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Category totals from this month&apos;s saved records.
              </p>
            </div>
            {categoryBreakdown.length === 0 ? (
              <div className="rounded-3xl border border-dashed border-border px-6 py-16 text-center text-sm text-muted-foreground">
                Save a few reviewed expenses to populate the spending chart.
              </div>
            ) : (
              <>
                <ResponsiveContainer width="100%" height={260}>
                  <PieChart>
                    <Pie
                      data={categoryBreakdown}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={62}
                      outerRadius={96}
                      paddingAngle={3}
                    >
                      {categoryBreakdown.map((item) => (
                        <Cell key={item.name} fill={item.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
                <div className="mt-3 space-y-3">
                  {categoryBreakdown.map((item) => (
                    <div className="flex items-center justify-between" key={item.name}>
                      <div className="flex items-center gap-3">
                        <span
                          className="h-3 w-3 rounded-full"
                          style={{ backgroundColor: item.color }}
                        />
                        <span className="text-sm font-medium">{item.name}</span>
                      </div>
                      <span className="text-sm text-muted-foreground">
                        ${item.value.toFixed(2)}
                      </span>
                    </div>
                  ))}
                </div>
              </>
            )}
          </Card>
        </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <Card className="p-6">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold">Recent saved transactions</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Canonical transactions saved after manual review.
                </p>
              </div>
              <Link href="/records" className="text-sm font-medium text-primary">
                View all
              </Link>
            </div>
            <div className="space-y-3">
              {pending ? (
                <LoadingList message="Loading recent transactions..." />
              ) : recentTransactions.length === 0 ? (
                <EmptyList message="No saved transactions yet. Upload a document to start." />
              ) : (
                recentTransactions.map((record) => (
                  <div
                    key={record.id}
                    className="flex items-center justify-between rounded-2xl border border-border px-4 py-3"
                  >
                    <div>
                      <div className="font-medium">{record.merchant_name}</div>
                      <div className="mt-1 text-xs text-muted-foreground">
                        {resolveCategoryLabel(record.category_label)} •{" "}
                        {formatTransactionDate(record)}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="font-semibold">{formatMoney(record.total)}</div>
                      <div className="mt-2">
                        <TransactionStatusBadge status={record.payment_status} />
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </Card>

          <Card className="p-6">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold">Recent saved documents</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Only documents that have completed review and are part of saved transactions.
                </p>
              </div>
              <Link href="/records" className="text-sm font-medium text-primary">
                View transactions
              </Link>
            </div>
            <div className="space-y-3">
              {pending ? (
                <LoadingList message="Loading saved documents..." />
              ) : recentSavedDocuments.length === 0 ? (
                <EmptyList message="No saved documents yet." />
              ) : (
                recentSavedDocuments.map((document) => (
                  <div
                    key={document.id}
                    className="flex items-center gap-4 rounded-2xl border border-border px-4 py-3"
                  >
                    <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-secondary">
                      <FileText className="h-5 w-5 text-muted-foreground" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-medium">{document.original_file_name}</div>
                      <div className="mt-1 text-xs text-muted-foreground">
                        {(document.document_type || document.source_type).replaceAll("_", " ")} •{" "}
                        {formatSavedTimestamp(document.uploaded_at)}
                      </div>
                    </div>
                    <Link href={`/review?documentId=${document.id}`}>
                      <Button variant="ghost" size="sm">
                        <Eye className="mr-2 h-4 w-4" />
                        Open
                      </Button>
                    </Link>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function EmptyList({ message }: { message: string }) {
  return (
    <div className="rounded-3xl border border-dashed border-border px-6 py-12 text-center text-sm text-muted-foreground">
      {message}
    </div>
  );
}

function LoadingList({ message }: { message: string }) {
  return (
    <div className="rounded-3xl border border-border px-6 py-12 text-center text-sm text-muted-foreground">
      {message}
    </div>
  );
}
