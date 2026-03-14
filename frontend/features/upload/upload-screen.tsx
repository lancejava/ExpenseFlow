"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  Camera,
  Check,
  File as FileIcon,
  FileText,
  Image as ImageIcon,
  Upload as UploadIcon,
  X,
} from "lucide-react";

import { DOCUMENT_SOURCE_TYPES, type DocumentSourceType } from "@expense-manager/contracts";

import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { uploadDocument } from "@/lib/api/expense-manager";
import { cn } from "@/lib/classnames";
import { SOURCE_TYPE_LABELS } from "@/lib/domain-options";

interface UploadedFile {
  id: string;
  name: string;
  type: "image" | "pdf" | "document";
  size: string;
  status: "uploading" | "processing" | "completed" | "failed";
  progress: number;
  documentId?: string;
  error?: string;
}

export function UploadScreen() {
  const router = useRouter();
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [sourceType, setSourceType] = useState<DocumentSourceType>("receipt");

  async function handleFiles(inputFiles: File[]) {
    const queuedFiles = inputFiles.map((file, index) => {
      const detectedType: UploadedFile["type"] = file.type.includes("image")
        ? "image"
        : file.type.includes("pdf")
          ? "pdf"
          : "document";

      return {
        id: globalThis.crypto?.randomUUID?.() ?? `${file.name}-${file.size}-${index}`,
        name: file.name,
        type: detectedType,
        size: formatFileSize(file.size),
        status: "uploading" as const,
        progress: 10,
      };
    });

    setFiles((current) => [...queuedFiles, ...current]);

    for (const [index, file] of inputFiles.entries()) {
      const queuedFile = queuedFiles[index];
      try {
        setFiles((current) =>
          current.map((entry) =>
            entry.id === queuedFile.id ? { ...entry, progress: 30, status: "uploading" } : entry
          )
        );
        const document = await uploadDocument(file, sourceType);
        setFiles((current) =>
          current.map((entry) =>
            entry.id === queuedFile.id
              ? {
                  ...entry,
                  progress: 100,
                  status: "completed",
                  documentId: document.id,
                }
              : entry
          )
        );
      } catch (error) {
        setFiles((current) =>
          current.map((entry) =>
            entry.id === queuedFile.id
              ? {
                  ...entry,
                  progress: 100,
                  status: "failed",
                  error: error instanceof Error ? error.message : "Upload failed.",
                }
              : entry
          )
        );
      }
    }
  }

  const completedCount = files.filter((file) => file.status === "completed").length;

  return (
    <div>
      <PageHeader
        title="Upload Documents"
        subtitle="Add receipts, invoices, bill screenshots, PDFs, or mobile document photos."
      />

      <div className="space-y-6 px-4 pb-8 lg:px-8">
        <Card className="overflow-hidden p-3">
          <div
            className={cn(
              "rounded-[1.4rem] border-2 border-dashed p-10 text-center transition-colors sm:p-14",
              isDragging ? "border-primary bg-primary/5" : "border-border bg-card"
            )}
            onDragOver={(event) => {
              event.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setIsDragging(false);
              void handleFiles(Array.from(event.dataTransfer.files));
            }}
          >
            <input
              className="hidden"
              id="document-upload"
              multiple
              accept="image/*,.pdf"
              type="file"
              onChange={(event) => {
                if (event.target.files) {
                  void handleFiles(Array.from(event.target.files));
                }
              }}
            />
            <div className="mx-auto flex max-w-xl flex-col items-center">
              <div className="flex h-16 w-16 items-center justify-center rounded-3xl bg-primary/10">
                <UploadIcon className="h-8 w-8 text-primary" />
              </div>
              <h2 className="mt-5 text-xl font-semibold">
                {isDragging ? "Drop files here" : "Upload your expense documents"}
              </h2>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                Drag and drop on desktop, or use the mobile file picker. Supports JPG, PNG, HEIC,
                and PDF files.
              </p>
              <div className="mt-6 w-full max-w-sm">
                <label className="grid gap-2 text-left">
                  <span className="text-sm font-medium">Document intent</span>
                  <select
                    className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
                    value={sourceType}
                    onChange={(event) => setSourceType(event.target.value as DocumentSourceType)}
                  >
                    {DOCUMENT_SOURCE_TYPES.map((option) => (
                      <option key={option} value={option}>
                        {SOURCE_TYPE_LABELS[option]}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="mt-6 flex flex-col gap-3 sm:flex-row">
                <Button onClick={() => document.getElementById("document-upload")?.click()}>
                  <UploadIcon className="mr-2 h-4 w-4" />
                  Choose Files
                </Button>
                <Button variant="outline" onClick={() => document.getElementById("document-upload")?.click()}>
                  <Camera className="mr-2 h-4 w-4" />
                  Mobile Upload
                </Button>
              </div>
            </div>
          </div>
        </Card>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1.1fr_0.9fr]">
          <Card className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold">Upload queue</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  {completedCount} of {files.length} processed and ready for review
                </p>
              </div>
            </div>

            <div className="mt-5 space-y-4">
              {files.length === 0 ? (
                <div className="rounded-3xl border border-dashed border-border px-6 py-12 text-center text-sm text-muted-foreground">
                  No files added yet. Start with a receipt, invoice, or bill screenshot.
                </div>
              ) : (
                files.map((file) => (
                  <div className="rounded-3xl border border-border p-4" key={file.id}>
                    <div className="flex items-start gap-4">
                      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-secondary">
                        {file.type === "image" ? (
                          <ImageIcon className="h-5 w-5 text-muted-foreground" />
                        ) : file.type === "pdf" ? (
                          <FileText className="h-5 w-5 text-muted-foreground" />
                        ) : (
                          <FileIcon className="h-5 w-5 text-muted-foreground" />
                        )}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <div className="truncate font-medium">{file.name}</div>
                            <div className="mt-1 text-xs text-muted-foreground">{file.size}</div>
                          </div>
                          <button
                            className="rounded-full p-1 text-muted-foreground hover:bg-secondary"
                            onClick={() =>
                              setFiles((current) => current.filter((entry) => entry.id !== file.id))
                            }
                            type="button"
                          >
                            <X className="h-4 w-4" />
                          </button>
                        </div>
                        <div className="mt-4">
                          <div className="mb-2 flex items-center justify-between text-xs">
                            <span className="capitalize text-muted-foreground">{file.status}</span>
                            <span className="font-medium">{file.progress}%</span>
                          </div>
                          <div className="h-2 overflow-hidden rounded-full bg-secondary">
                            <div
                              className={cn(
                                "h-full rounded-full transition-all",
                                file.status === "failed" ? "bg-destructive" : "bg-primary"
                              )}
                              style={{ width: `${file.progress}%` }}
                            />
                          </div>
                        </div>
                        {file.status === "completed" && file.documentId ? (
                          <div className="mt-3 flex flex-wrap items-center gap-2">
                            <div className="inline-flex items-center rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
                              <Check className="mr-1 h-3.5 w-3.5" />
                              Ready for review
                            </div>
                            <Link href={`/review?documentId=${file.documentId}`}>
                              <Button size="sm" variant="outline">
                                Open review
                              </Button>
                            </Link>
                            <Button
                              size="sm"
                              onClick={() => router.push(`/review?documentId=${file.documentId}`)}
                            >
                              Review now
                            </Button>
                          </div>
                        ) : null}
                        {file.status === "failed" ? (
                          <div className="mt-3 text-xs text-destructive">{file.error}</div>
                        ) : null}
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </Card>

          <Card className="p-6">
            <h2 className="text-base font-semibold">Supported document guidance</h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-1">
              {[
                ["Receipts", "Restaurant, retail, grocery, fuel, and travel receipts."],
                ["Invoices", "Freelance, contractor, or vendor invoices with due dates."],
                ["Bills", "Utilities, insurance, subscriptions, rent, and other upcoming expenses."],
                ["Screenshots & PDFs", "Digital receipts, statements, and emailed documents."],
              ].map(([title, description]) => (
                <div className="rounded-3xl border border-border p-4" key={title}>
                  <div className="font-medium">{title}</div>
                  <div className="mt-1 text-sm text-muted-foreground">{description}</div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function formatFileSize(bytes: number) {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
