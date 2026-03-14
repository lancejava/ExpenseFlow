"use client";

import { useEffect, useState } from "react";
import { Download, FileSpreadsheet, Filter } from "lucide-react";

import type { Category, ExportJob } from "@expense-manager/contracts";

import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listCategories, createExport, listExports } from "@/lib/api/expense-manager";
import { mergeCategoryLabels } from "@/lib/categories";
import { EXPORT_PAYMENT_STATUS_OPTIONS, formatEnumLabel } from "@/lib/domain-options";
import { resolveApiUrl } from "@/lib/api/client";

const exportColumns = [
  "Expense ID",
  "Document ID",
  "Merchant",
  "Document Type",
  "Document Date",
  "Due Date",
  "Payment Status",
  "Category",
  "Subtotal",
  "Tax",
  "Tip",
  "Total",
  "Currency",
  "Reimbursement",
  "Tax Related",
  "Recurring Bill",
  "Notes",
];

export function ExportScreen() {
  const [exportType, setExportType] = useState("budgeting");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [category, setCategory] = useState("");
  const [categories, setCategories] = useState<Category[]>([]);
  const [status, setStatus] = useState("");
  const [history, setHistory] = useState<ExportJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [exportResponse, categoryResponse] = await Promise.all([
          listExports(),
          listCategories().catch(() => []),
        ]);
        if (!cancelled) {
          setHistory(exportResponse);
          setCategories(categoryResponse);
        }
      } catch (loadError) {
        if (!cancelled) {
          setError(loadError instanceof Error ? loadError.message : "Unable to load exports.");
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

  const categoryOptions = ["", ...mergeCategoryLabels(categories)];

  async function handleCreateExport() {
    setCreating(true);
    setError(null);
    try {
      const exportJob = await createExport({
        format: "xlsx",
        export_type: exportType as "budgeting" | "reimbursement" | "bookkeeping" | "tax",
        filters: {
          category_label: category || null,
          date_from: dateFrom || null,
          date_to: dateTo || null,
          payment_status: status ? (status as "pending" | "paid" | "due_soon" | "overdue") : null,
        },
      });
      setHistory((current) => [exportJob, ...current]);
      if (exportJob.download_url) {
        window.location.href = resolveApiUrl(exportJob.download_url);
      }
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : "Unable to create export.");
    } finally {
      setCreating(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Export"
        subtitle="Generate Excel-ready outputs for budgeting, reimbursement, bookkeeping, or tax workflows."
      />

      <div className="space-y-6 px-4 pb-8 lg:px-8">
        {error ? (
          <Card className="border-destructive/20 bg-destructive/5 p-5 text-sm text-destructive">
            {error}
          </Card>
        ) : null}

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1fr_0.92fr]">
          <Card className="p-6">
            <h2 className="text-base font-semibold">Create export</h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <Field label="Date from" type="date" value={dateFrom} onChange={setDateFrom} />
              <Field label="Date to" type="date" value={dateTo} onChange={setDateTo} />
              <Field
                label="Category filter"
                as="select"
                value={category}
                onChange={setCategory}
                options={categoryOptions}
                emptyOptionLabel="All categories"
              />
              <Field
                label="Status filter"
                as="select"
                value={status}
                onChange={setStatus}
                options={EXPORT_PAYMENT_STATUS_OPTIONS}
                emptyOptionLabel="All statuses"
              />
            </div>

            <div className="mt-6">
              <div className="text-sm font-medium">Export type</div>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                {[
                  ["budgeting", "Budgeting"],
                  ["reimbursement", "Reimbursement"],
                  ["bookkeeping", "Bookkeeping"],
                  ["tax", "Tax workflow"],
                ].map(([value, label]) => (
                  <button
                    className={`rounded-2xl border px-4 py-4 text-left transition ${
                      exportType === value ? "border-primary bg-primary/5" : "border-border bg-white"
                    }`}
                    key={value}
                    onClick={() => setExportType(value)}
                    type="button"
                  >
                    <div className="font-medium">{label}</div>
                    <div className="mt-1 text-sm text-muted-foreground">
                      Generate an Excel workbook tuned for {label.toLowerCase()}.
                    </div>
                  </button>
                ))}
              </div>
            </div>

            <Button className="mt-6" onClick={handleCreateExport} disabled={creating}>
              <Download className="mr-2 h-4 w-4" />
              {creating ? "Generating..." : "Generate Excel export"}
            </Button>
          </Card>

          <Card className="p-6">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-primary/10">
                <FileSpreadsheet className="h-5 w-5 text-primary" />
              </div>
              <div>
                <h2 className="text-base font-semibold">Preview columns</h2>
                <p className="text-sm text-muted-foreground">Workbook structure produced by the backend</p>
              </div>
            </div>
            <div className="mt-5 flex flex-wrap gap-2">
              {exportColumns.map((column) => (
                <Badge key={column}>{column}</Badge>
              ))}
            </div>
          </Card>
        </div>

        <Card className="p-6">
          <div className="mb-4 flex items-center gap-2">
            <Filter className="h-4 w-4 text-muted-foreground" />
            <h2 className="text-base font-semibold">Export history</h2>
          </div>
          {loading ? (
            <div className="rounded-3xl border border-border px-6 py-12 text-center text-sm text-muted-foreground">
              Loading export history...
            </div>
          ) : history.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-border px-6 py-12 text-center text-sm text-muted-foreground">
              No exports yet. Generate your first structured workbook above.
            </div>
          ) : (
            <div className="space-y-3">
              {history.map((job) => (
                <div className="flex flex-col gap-3 rounded-3xl border border-border p-4 sm:flex-row sm:items-center sm:justify-between" key={job.id}>
                  <div>
                    <div className="font-medium">{job.file_name || `Excel export ${job.id}`}</div>
                    <div className="mt-1 text-sm text-muted-foreground">
                      Requested {new Date(job.requested_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <Badge>{job.status}</Badge>
                    <div className="text-sm text-muted-foreground">{job.row_count} rows</div>
                    {job.download_url ? (
                      <a href={resolveApiUrl(job.download_url)}>
                        <Button size="sm" variant="outline">
                          Download
                        </Button>
                      </a>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

function Field({
  label,
  type = "text",
  as = "input",
  options = [],
  value,
  onChange,
  emptyOptionLabel,
}: {
  label: string;
  type?: string;
  as?: "input" | "select";
  options?: string[];
  value: string;
  onChange: (value: string) => void;
  emptyOptionLabel?: string;
}) {
  return (
    <label className="grid gap-2">
      <span className="text-sm font-medium">{label}</span>
      {as === "select" ? (
        <select
          className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          {options.map((option) => (
            <option key={option} value={option}>
              {option ? formatEnumLabel(option) : emptyOptionLabel || "All"}
            </option>
          ))}
        </select>
      ) : (
        <input
          className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
          type={type}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </label>
  );
}
