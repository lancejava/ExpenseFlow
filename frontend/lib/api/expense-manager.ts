import type {
  Category,
  DocumentRecord,
  DocumentSourceType,
  ExpenseRecord,
  ExportJob,
  ExportRequest,
  ExtractionDraft,
  LoginRequest,
  RegisterRequest,
  ReviewedExpenseSaveRequest,
  SessionResponse,
} from "@expense-manager/contracts";

import { apiFetch } from "@/lib/api/client";

export async function listDocuments(status?: string) {
  const query = status ? `?status=${encodeURIComponent(status)}` : "";
  return apiFetch<DocumentRecord[]>(`/documents${query}`);
}

export async function getSession() {
  return apiFetch<SessionResponse>("/auth/me");
}

export async function register(payload: RegisterRequest) {
  return apiFetch<SessionResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function login(payload: LoginRequest) {
  return apiFetch<SessionResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function logout() {
  return apiFetch<void>("/auth/logout", {
    method: "POST",
  });
}

export async function listCategories() {
  return apiFetch<Category[]>("/categories");
}

export async function uploadDocument(file: File, sourceType: DocumentSourceType) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("source_type", sourceType);
  return apiFetch<DocumentRecord>("/documents/upload", {
    method: "POST",
    body: formData,
  });
}

export async function getDocument(documentId: string) {
  return apiFetch<DocumentRecord>(`/documents/${documentId}`);
}

export async function getDraft(documentId: string) {
  return apiFetch<ExtractionDraft>(`/documents/${documentId}/draft`);
}

export async function updateDraft(documentId: string, payload: Partial<ExtractionDraft>) {
  return apiFetch<ExtractionDraft>(`/documents/${documentId}/draft`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function saveReviewedExpense(
  documentId: string,
  payload: ReviewedExpenseSaveRequest
) {
  return apiFetch<ExpenseRecord>(`/documents/${documentId}/save`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function deleteDocument(documentId: string) {
  return apiFetch<void>(`/documents/${documentId}`, {
    method: "DELETE",
  });
}

export async function listExpenses() {
  return apiFetch<ExpenseRecord[]>("/expenses");
}

export async function listExports() {
  return apiFetch<ExportJob[]>("/exports");
}

export async function createExport(payload: ExportRequest) {
  return apiFetch<ExportJob>("/exports", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
