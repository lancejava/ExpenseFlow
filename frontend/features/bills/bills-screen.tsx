"use client";

import { useEffect, useState } from "react";
import { AlertCircle, CalendarDays, Clock4, Repeat2 } from "lucide-react";

import type { ExpenseRecord } from "@expense-manager/contracts";

import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listExpenses } from "@/lib/api/expense-manager";
import { deriveRecurringBills } from "@/lib/derived-data";
import { formatMoney } from "@/lib/formatters";

export function BillsScreen() {
  const [expenses, setExpenses] = useState<ExpenseRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const response = await listExpenses();
        if (!cancelled) {
          setExpenses(response);
        }
      } catch (loadError) {
        if (!cancelled) {
          setError(loadError instanceof Error ? loadError.message : "Unable to load bills.");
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

  const recurringBills = deriveRecurringBills(expenses);
  const overdue = recurringBills.filter((bill) => bill.status === "overdue");
  const dueSoon = recurringBills.filter((bill) => bill.status === "due_soon");
  const upcoming = recurringBills.filter((bill) => bill.status === "pending");

  return (
    <div>
      <PageHeader
        title="Bills & Upcoming Expenses"
        subtitle="Track due-soon, overdue, and recurring expenses from saved structured documents."
        action={
          <Button variant="outline" disabled>
            <CalendarDays className="mr-2 h-4 w-4" />
            Calendar view
          </Button>
        }
      />

      <div className="space-y-6 px-4 pb-8 lg:px-8">
        {error ? (
          <Card className="border-destructive/20 bg-destructive/5 p-5 text-sm text-destructive">
            {error}
          </Card>
        ) : null}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <SummaryCard title="Overdue" value={overdue.length} tone="rose" icon={AlertCircle} />
          <SummaryCard title="Due soon" value={dueSoon.length} tone="amber" icon={Clock4} />
          <SummaryCard title="Recurring" value={recurringBills.length} tone="primary" icon={Repeat2} />
        </div>

        {loading ? (
          <Card className="p-8 text-sm text-muted-foreground">Loading bills...</Card>
        ) : recurringBills.length === 0 ? (
          <Card className="p-8 text-sm text-muted-foreground">
            No bill-style expenses are saved yet. Mark records as bills during review to track them here.
          </Card>
        ) : (
          <>
            <BillSection title="Overdue" bills={overdue} actionLabel="Resolve" />
            <BillSection title="Due soon" bills={dueSoon} actionLabel="Mark paid" />
            <BillSection title="Upcoming" bills={upcoming} actionLabel="Open" />
          </>
        )}
      </div>
    </div>
  );
}

function SummaryCard({
  title,
  value,
  icon: Icon,
  tone,
}: {
  title: string;
  value: number;
  icon: typeof AlertCircle;
  tone: "rose" | "amber" | "primary";
}) {
  const toneClass =
    tone === "rose"
      ? "bg-rose-50 text-rose-600"
      : tone === "amber"
        ? "bg-amber-50 text-amber-600"
        : "bg-primary/10 text-primary";

  return (
    <Card className="p-5">
      <div className="flex items-start justify-between">
        <div>
          <div className="text-sm text-muted-foreground">{title}</div>
          <div className="mt-2 text-2xl font-semibold">{value}</div>
        </div>
        <div className={`flex h-11 w-11 items-center justify-center rounded-2xl ${toneClass}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </Card>
  );
}

function BillSection({
  title,
  bills,
  actionLabel,
}: {
  title: string;
  bills: ReturnType<typeof deriveRecurringBills>;
  actionLabel: string;
}) {
  if (bills.length === 0) {
    return null;
  }

  return (
    <Card className="p-6">
      <h2 className="text-base font-semibold">{title}</h2>
      <div className="mt-4 space-y-3">
        {bills.map((bill) => (
          <div className="flex flex-col gap-4 rounded-3xl border border-border p-4 sm:flex-row sm:items-center sm:justify-between" key={bill.id}>
            <div>
              <div className="font-medium">{bill.label}</div>
              <div className="mt-1 text-sm text-muted-foreground">
                {bill.category_label} • due {bill.next_due_date}
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                <Badge>{bill.status.replaceAll("_", " ")}</Badge>
                <Badge>{bill.cadence}</Badge>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <div className="text-lg font-semibold">
                {bill.amount ? formatMoney(bill.amount) : "--"}
              </div>
              <Button variant="outline" disabled>
                {actionLabel}
              </Button>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
