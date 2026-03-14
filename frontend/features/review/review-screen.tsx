"use client";

import type { Dispatch, SetStateAction } from "react";
import { useEffect, useState } from "react";
import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertCircle, CheckCircle, Save, Tag, Trash2 } from "lucide-react";

import type {
  Category,
  DocumentRecord,
  DraftLineItem,
  ExtractionDraft,
  MoneyValue,
  ReviewedExpenseSaveRequest,
} from "@expense-manager/contracts";

import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  deleteDocument,
  getDocument,
  getDraft,
  listDocuments,
  listCategories,
  saveReviewedExpense,
} from "@/lib/api/expense-manager";
import { resolveApiUrl } from "@/lib/api/client";
import { mergeCategoryLabels, resolveCategoryLabel } from "@/lib/categories";
import { formatMoney } from "@/lib/formatters";

interface ReviewFormState {
  merchant_name: string;
  document_type: string;
  document_date: string;
  due_date: string;
  subtotal: string;
  tax: string;
  tip: string;
  total: string;
  category_hint: string;
  payment_status: string;
  notes: string;
  reimbursement_flag: boolean;
  tax_related_flag: boolean;
  recurring_bill_flag: boolean;
  line_items: DraftLineItem[];
}

export function ReviewScreen() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const documentId = searchParams.get("documentId");
  const [documentRecord, setDocumentRecord] = useState<DocumentRecord | null>(null);
  const [draft, setDraft] = useState<ExtractionDraft | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [formData, setFormData] = useState<ReviewFormState | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [previewFailed, setPreviewFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);
      setSuccessMessage(null);
      setPreviewFailed(false);
      try {
        const activeDocumentId = documentId ?? (await resolvePendingDocumentId());
        if (!activeDocumentId) {
          if (!cancelled) {
            setDocumentRecord(null);
            setDraft(null);
            setCategories([]);
            setFormData(null);
          }
          return;
        }
        const [documentResponse, draftResponse] = await Promise.all([
          getDocument(activeDocumentId),
          getDraft(activeDocumentId),
        ]);
        const categoriesResponse = await listCategories().catch(() => []);
        if (cancelled) {
          return;
        }
        setDocumentRecord(documentResponse);
        setDraft(draftResponse);
        setCategories(categoriesResponse);
        setFormData({
          merchant_name: draftResponse.merchant_name ?? "",
          document_type: draftResponse.document_type ?? documentResponse.document_type ?? documentResponse.source_type,
          document_date: draftResponse.document_date ?? "",
          due_date: draftResponse.due_date ?? "",
          subtotal: toMoneyInput(draftResponse.subtotal),
          tax: toMoneyInput(draftResponse.tax),
          tip: toMoneyInput(draftResponse.tip),
          total: toMoneyInput(draftResponse.total),
          category_hint: resolveCategoryLabel(draftResponse.category_hint),
          payment_status: draftResponse.payment_status ?? "pending",
          notes: "",
          reimbursement_flag: draftResponse.reimbursement_flag ?? false,
          tax_related_flag: draftResponse.tax_related_flag ?? false,
          recurring_bill_flag: draftResponse.recurring_bill_flag ?? false,
          line_items: draftResponse.line_items,
        });
      } catch (loadError) {
        if (!cancelled) {
          setError(loadError instanceof Error ? loadError.message : "Unable to load review draft.");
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
  }, [documentId]);

  async function handleSave() {
    if (!documentRecord || !formData) {
      return;
    }
    if (!formData.merchant_name.trim()) {
      setError("Merchant name is required before saving.");
      return;
    }

    setSaving(true);
    setError(null);
    try {
      const payload: ReviewedExpenseSaveRequest = {
        document_id: documentRecord.id,
        merchant_name: formData.merchant_name.trim(),
        document_type: formData.document_type as ReviewedExpenseSaveRequest["document_type"],
        document_date: formData.document_date || null,
        due_date: formData.due_date || null,
        subtotal: fromMoneyInput(formData.subtotal),
        tax: fromMoneyInput(formData.tax),
        tip: fromMoneyInput(formData.tip),
        total: fromMoneyInput(formData.total),
        payment_status: formData.payment_status as ReviewedExpenseSaveRequest["payment_status"],
        category_label: formData.category_hint || null,
        reimbursement_flag: formData.reimbursement_flag,
        tax_related_flag: formData.tax_related_flag,
        recurring_bill_flag: formData.recurring_bill_flag,
        notes: formData.notes || null,
        line_items: formData.line_items,
      };
      await saveReviewedExpense(documentRecord.id, payload);
      setSuccessMessage("Expense saved successfully.");
      router.push("/records");
      router.refresh();
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Unable to save the reviewed expense.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!documentRecord) {
      return;
    }
    setError(null);
    try {
      await deleteDocument(documentRecord.id);
      router.push("/upload");
      router.refresh();
    } catch (deleteError) {
      setError(deleteError instanceof Error ? deleteError.message : "Unable to delete document.");
    }
  }

  const categoryOptions = mergeCategoryLabels(categories, [
    draft?.category_hint,
    formData?.category_hint,
  ]);

  return (
    <div>
      <PageHeader
        title="Review before save"
        subtitle="Verify extracted fields, line items, and low-confidence values before creating the canonical record."
        action={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={handleDelete} disabled={!documentRecord || saving}>
              <Trash2 className="mr-2 h-4 w-4" />
              Delete
            </Button>
            <Button onClick={handleSave} disabled={!formData || saving}>
              <Save className="mr-2 h-4 w-4" />
              {saving ? "Saving..." : "Save"}
            </Button>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-8 px-4 pb-8 lg:grid-cols-2 lg:px-8">
        {!documentRecord || !draft || !formData ? (
          <Card className="p-8 lg:col-span-2">
            <div className="text-sm text-muted-foreground">
              {loading
                ? "Loading review draft..."
                : "No pending review documents yet. Upload a receipt or invoice first."}
            </div>
          </Card>
        ) : (
          <>
            <div className="space-y-6">
              <Card className="p-6">
                <h2 className="text-base font-semibold">Source document preview</h2>
                <div className="mt-4 overflow-hidden rounded-3xl border border-border bg-secondary">
                  {previewFailed ? (
                    <div className="flex min-h-[280px] flex-col items-center justify-center gap-4 px-6 py-10 text-center">
                      <div className="text-sm text-muted-foreground">
                        Preview is unavailable for this document, but the file was uploaded successfully.
                      </div>
                      <a
                        className="inline-flex h-10 items-center justify-center rounded-2xl border border-input bg-white px-4 text-sm font-medium transition hover:border-primary"
                        href={resolveApiUrl(documentRecord.file_url)}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open original file
                      </a>
                    </div>
                  ) : documentRecord.content_type === "application/pdf" ? (
                    <iframe
                      className="h-[720px] w-full bg-white"
                      src={resolveApiUrl(documentRecord.preview_url)}
                      title="Expense document preview"
                      onError={() => setPreviewFailed(true)}
                    />
                  ) : (
                    <div className="relative min-h-[320px] w-full bg-white">
                      <Image
                        alt="Expense document preview"
                        className="object-contain"
                        fill
                        onError={() => setPreviewFailed(true)}
                        sizes="(max-width: 1024px) 100vw, 50vw"
                        src={resolveApiUrl(documentRecord.preview_url)}
                        unoptimized
                      />
                    </div>
                  )}
                </div>
              </Card>

              <Card className="p-6">
                <h2 className="text-base font-semibold">Line items</h2>
                <div className="mt-4 space-y-3">
                  {formData.line_items.length === 0 ? (
                    <div className="rounded-2xl border border-dashed border-border px-4 py-6 text-sm text-muted-foreground">
                      No line items were confidently extracted from this document.
                    </div>
                  ) : (
                    formData.line_items.map((item, index) => (
                      <div className="grid gap-3 rounded-2xl border border-border p-4" key={`${item.description}-${index}`}>
                        <input
                          className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
                          value={item.description}
                          onChange={(event) =>
                            updateLineItem(index, { description: event.target.value }, setFormData)
                          }
                        />
                        <div className="grid grid-cols-2 gap-3">
                          <input
                            className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
                            placeholder="Quantity"
                            type="number"
                            value={item.quantity ?? ""}
                            onChange={(event) =>
                              updateLineItem(
                                index,
                                {
                                  quantity: event.target.value ? Number(event.target.value) : null,
                                },
                                setFormData
                              )
                            }
                          />
                          <input
                            className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
                            placeholder="Line total"
                            value={toMoneyInput(item.line_total)}
                            onChange={(event) =>
                              updateLineItem(
                                index,
                                { line_total: fromMoneyInput(event.target.value) },
                                setFormData
                              )
                            }
                          />
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </Card>
            </div>

            <div className="space-y-6">
              {error ? (
                <Card className="border-destructive/20 bg-destructive/5 p-5 text-sm text-destructive">
                  {error}
                </Card>
              ) : null}

              {successMessage ? (
                <Card className="border-emerald-200 bg-emerald-50 p-5 text-sm text-emerald-700">
                  {successMessage}
                </Card>
              ) : null}

              <Card className="border-primary/20 bg-primary/5 p-5">
                <div className="flex items-start gap-3">
                  <AlertCircle className="mt-0.5 h-5 w-5 text-primary" />
                  <div>
                    <div className="font-medium">Manual review required</div>
                    <p className="mt-1 text-sm text-muted-foreground">
                      This document was extracted successfully, but any medium or low confidence fields should be
                      checked before saving.
                    </p>
                  </div>
                </div>
              </Card>

              <Card className="p-6">
                <h2 className="text-base font-semibold">Extracted fields</h2>
                <div className="mt-5 grid gap-4">
                  <Field
                    label="Merchant / Vendor"
                    confidence={confidenceFor(draft, "merchant_name")}
                    value={formData.merchant_name}
                    onChange={(value) => setFormData((current) => current ? { ...current, merchant_name: value } : current)}
                  />
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <label className="grid gap-2">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-medium">Document type</span>
                        <span className="inline-flex items-center rounded-full bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700">
                          <CheckCircle className="mr-1 h-3.5 w-3.5" />
                          {confidenceFor(draft, "document_type")}% confidence
                        </span>
                      </div>
                      <select
                        className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
                        value={formData.document_type}
                        onChange={(event) =>
                          setFormData((current) => current ? { ...current, document_type: event.target.value } : current)
                        }
                      >
                        <option value="receipt">Receipt</option>
                        <option value="invoice">Invoice</option>
                        <option value="bill">Bill</option>
                        <option value="income">Income</option>
                        <option value="other">Other</option>
                      </select>
                    </label>
                    <Field
                      label="Expense date"
                      confidence={confidenceFor(draft, "document_date")}
                      type="date"
                      value={formData.document_date}
                      onChange={(value) => setFormData((current) => current ? { ...current, document_date: value } : current)}
                    />
                  </div>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <Field
                      label="Due date"
                      confidence={confidenceFor(draft, "due_date")}
                      type="date"
                      value={formData.due_date}
                      onChange={(value) => setFormData((current) => current ? { ...current, due_date: value } : current)}
                    />
                    <label className="grid gap-2">
                      <span className="text-sm font-medium">Payment status</span>
                      <select
                        className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
                        value={formData.payment_status}
                        onChange={(event) =>
                          setFormData((current) => current ? { ...current, payment_status: event.target.value } : current)
                        }
                      >
                        <option value="pending">Pending</option>
                        <option value="paid">Paid</option>
                        <option value="due_soon">Due soon</option>
                        <option value="overdue">Overdue</option>
                      </select>
                    </label>
                  </div>

                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <MoneyField label="Subtotal" value={formData.subtotal} onChange={(value) => setFormData((current) => current ? { ...current, subtotal: value } : current)} />
                    <MoneyField label="Tax" value={formData.tax} onChange={(value) => setFormData((current) => current ? { ...current, tax: value } : current)} />
                    <MoneyField label="Tip" value={formData.tip} onChange={(value) => setFormData((current) => current ? { ...current, tip: value } : current)} />
                    <MoneyField label="Total" value={formData.total} onChange={(value) => setFormData((current) => current ? { ...current, total: value } : current)} />
                  </div>

                  <label className="grid gap-2">
                    <span className="text-sm font-medium">Category</span>
                    <select
                      className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
                      value={formData.category_hint}
                      onChange={(event) =>
                        setFormData((current) => current ? { ...current, category_hint: event.target.value } : current)
                      }
                    >
                      {categoryOptions.map((option) => (
                        <option key={option} value={option}>
                          {option}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="grid gap-2">
                    <span className="text-sm font-medium">Notes</span>
                    <textarea
                      className="min-h-28 rounded-2xl border border-input bg-white px-3 py-3 outline-none transition focus:border-primary"
                      value={formData.notes}
                      onChange={(event) =>
                        setFormData((current) => current ? { ...current, notes: event.target.value } : current)
                      }
                    />
                  </label>

                  <div className="grid gap-3 sm:grid-cols-3">
                    <ToggleCard
                      checked={formData.recurring_bill_flag}
                      label="Mark as Bill"
                      onChange={() =>
                        setFormData((current) =>
                          current ? { ...current, recurring_bill_flag: !current.recurring_bill_flag } : current
                        )
                      }
                    />
                    <ToggleCard
                      checked={formData.reimbursement_flag}
                      label="Mark as Reimbursement"
                      onChange={() =>
                        setFormData((current) =>
                          current ? { ...current, reimbursement_flag: !current.reimbursement_flag } : current
                        )
                      }
                    />
                    <ToggleCard
                      checked={formData.tax_related_flag}
                      label="Tax Related"
                      onChange={() =>
                        setFormData((current) =>
                          current ? { ...current, tax_related_flag: !current.tax_related_flag } : current
                        )
                      }
                    />
                  </div>
                </div>
              </Card>

              <Card className="p-6">
                <h2 className="text-base font-semibold">Confidence details</h2>
                <div className="mt-4 space-y-3">
                  {draft.field_confidence.map((field) => {
                    const isHigh = field.confidence_level === "high";
                    return (
                      <div
                        className="flex items-start justify-between rounded-2xl border border-border px-4 py-3"
                        key={field.field_name}
                      >
                        <div>
                          <div className="font-medium capitalize">
                            {field.field_name.replaceAll("_", " ")}
                          </div>
                          {field.note ? (
                            <div className="mt-1 text-xs text-muted-foreground">{field.note}</div>
                          ) : null}
                        </div>
                        <div
                          className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-medium ${
                            isHigh ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"
                          }`}
                        >
                          {isHigh ? (
                            <CheckCircle className="mr-1 h-3.5 w-3.5" />
                          ) : (
                            <AlertCircle className="mr-1 h-3.5 w-3.5" />
                          )}
                          {Math.round(field.confidence_score * 100)}%
                        </div>
                      </div>
                    );
                  })}
                </div>
              </Card>

              <Card className="p-6">
                <h2 className="text-base font-semibold">Raw extraction</h2>
                <pre className="mt-4 max-h-64 overflow-auto rounded-2xl bg-secondary p-4 text-xs leading-6 text-muted-foreground">
                  {draft.raw_ocr_output || draft.raw_text_excerpt || "No raw extraction text available."}
                </pre>
              </Card>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

async function resolvePendingDocumentId() {
  const documents = await listDocuments("ready_for_review");
  return documents[0]?.id ?? null;
}

function confidenceFor(draft: ExtractionDraft, fieldName: string) {
  return Math.round(
    (draft.field_confidence.find((field) => field.field_name === fieldName)?.confidence_score ?? 0.5) * 100
  );
}

function toMoneyInput(value?: MoneyValue | null) {
  if (!value) {
    return "";
  }
  return (value.amount_minor / 100).toFixed(2);
}

function fromMoneyInput(value: string): MoneyValue | null {
  if (!value.trim()) {
    return null;
  }
  const parsed = Number(value.replace(/[^0-9.-]/g, ""));
  if (Number.isNaN(parsed)) {
    return null;
  }
  return {
    amount_minor: Math.round(parsed * 100),
    currency_code: "USD",
  };
}

function updateLineItem(
  index: number,
  patch: Partial<DraftLineItem>,
  setFormData: Dispatch<SetStateAction<ReviewFormState | null>>
) {
  setFormData((current) => {
    if (!current) {
      return current;
    }
    const nextItems = current.line_items.map((item, itemIndex) =>
      itemIndex === index ? { ...item, ...patch } : item
    );
    return { ...current, line_items: nextItems };
  });
}

function Field({
  label,
  value,
  onChange,
  confidence,
  type = "text",
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  confidence: number;
  type?: "text" | "date";
}) {
  const isHigh = confidence >= 85;
  return (
    <label className="grid gap-2">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium">{label}</span>
        <span
          className={`inline-flex items-center rounded-full px-2 py-1 text-xs font-medium ${
            isHigh ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"
          }`}
        >
          {isHigh ? (
            <CheckCircle className="mr-1 h-3.5 w-3.5" />
          ) : (
            <AlertCircle className="mr-1 h-3.5 w-3.5" />
          )}
          {confidence}% confidence
        </span>
      </div>
      <input
        className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
        type={type}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

function MoneyField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="grid gap-2">
      <span className="text-sm font-medium">{label}</span>
      <input
        className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
        placeholder="0.00"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      <div className="text-xs text-muted-foreground">
        {value ? formatMoney(fromMoneyInput(value) ?? 0) : "Leave blank to derive when possible."}
      </div>
    </label>
  );
}

function ToggleCard({
  checked,
  label,
  onChange,
}: {
  checked: boolean;
  label: string;
  onChange: () => void;
}) {
  return (
    <button
      className={`rounded-2xl border px-4 py-4 text-left transition ${
        checked ? "border-primary bg-primary/5" : "border-border bg-white"
      }`}
      onClick={onChange}
      type="button"
    >
      <div className="flex items-center justify-between">
        <div className="text-sm font-medium">{label}</div>
        <Tag className={`h-4 w-4 ${checked ? "text-primary" : "text-muted-foreground"}`} />
      </div>
      <div className="mt-2 text-xs text-muted-foreground">
        {checked ? "Enabled for this record" : "Not enabled"}
      </div>
    </button>
  );
}
