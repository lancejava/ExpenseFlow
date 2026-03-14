"use client";

import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { DollarSign, ShoppingBag, TrendingDown, TrendingUp } from "lucide-react";

import type { ExpenseRecord } from "@expense-manager/contracts";

import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { Card } from "@/components/ui/card";
import { listExpenses } from "@/lib/api/expense-manager";
import {
  averageTransactionSize,
  deriveCashFlowSeries,
  deriveCategoryBreakdown,
  deriveTopMerchants,
  totalMoney,
} from "@/lib/derived-data";
import { formatMoney } from "@/lib/formatters";

export function AnalyticsScreen() {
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
          setError(loadError instanceof Error ? loadError.message : "Unable to load analytics.");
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

  const monthlyTrend = deriveCashFlowSeries(expenses);
  const categoryBreakdown = deriveCategoryBreakdown(expenses);
  const topMerchants = deriveTopMerchants(expenses);
  const averageSize = averageTransactionSize(expenses);
  const totalSpending = totalMoney(expenses, "spending");
  const totalIncome = totalMoney(expenses, "income");

  return (
    <div>
      <PageHeader
        title="Analytics"
        subtitle="Monthly spending, income, merchants, and category patterns."
      />

      <div className="space-y-6 px-4 pb-8 lg:px-8">
        {error ? (
          <Card className="border-destructive/20 bg-destructive/5 p-5 text-sm text-destructive">
            {error}
          </Card>
        ) : null}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard title="Total spending" value={formatMoney(totalSpending)} icon={TrendingDown} subtitle="Saved expenses" />
          <StatCard title="Total income" value={formatMoney(totalIncome)} icon={TrendingUp} subtitle="Saved income records" />
          <StatCard title="Transactions" value={expenses.length} icon={ShoppingBag} subtitle="Saved records" />
          <StatCard title="Avg transaction size" value={formatMoney(averageSize)} icon={DollarSign} subtitle="Saved expenses only" />
        </div>

        {loading ? (
          <Card className="p-8 text-sm text-muted-foreground">Loading analytics...</Card>
        ) : expenses.length === 0 ? (
          <Card className="p-8 text-sm text-muted-foreground">
            Save reviewed expenses to populate analytics.
          </Card>
        ) : (
          <>
            <Card className="p-6">
              <h2 className="text-base font-semibold">Spending vs income trend</h2>
              <p className="mt-1 text-sm text-muted-foreground">Last six months of saved records</p>
              <div className="mt-5">
                <ResponsiveContainer width="100%" height={320}>
                  <LineChart data={monthlyTrend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
                    <XAxis dataKey="label" stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                    <YAxis stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="spending" stroke="#ef4444" strokeWidth={3} />
                    <Line type="monotone" dataKey="income" stroke="#10b981" strokeWidth={3} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
              <Card className="p-6">
                <h2 className="text-base font-semibold">Category breakdown</h2>
                <div className="mt-4">
                  <ResponsiveContainer width="100%" height={280}>
                    <PieChart>
                      <Pie
                        data={categoryBreakdown}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={60}
                        outerRadius={96}
                        paddingAngle={3}
                      >
                        {categoryBreakdown.map((entry) => (
                          <Cell key={entry.name} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <Card className="p-6">
                <h2 className="text-base font-semibold">Top merchants</h2>
                <p className="mt-1 text-sm text-muted-foreground">Highest total spend across saved records</p>
                <div className="mt-4">
                  <ResponsiveContainer width="100%" height={280}>
                    <BarChart data={topMerchants}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
                      <XAxis dataKey="name" stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                      <YAxis stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Bar dataKey="amount" fill="#5b7fff" radius={[10, 10, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
