export const DOCUMENT_STATUSES = [
  "uploaded",
  "queued",
  "processing",
  "ready_for_review",
  "saved",
  "failed"
] as const;

export const JOB_STATUSES = [
  "queued",
  "claimed",
  "completed",
  "failed"
] as const;

export const CONFIDENCE_LEVELS = [
  "high",
  "medium",
  "low"
] as const;

export const DOCUMENT_SOURCE_TYPES = [
  "receipt",
  "invoice",
  "bill",
  "screenshot",
  "pdf",
  "photo",
  "other"
] as const;

export const DOCUMENT_TYPES = [
  "receipt",
  "invoice",
  "bill",
  "income",
  "other"
] as const;

export const PAYMENT_STATUSES = [
  "pending",
  "paid",
  "due_soon",
  "overdue"
] as const;

export type DocumentStatus = (typeof DOCUMENT_STATUSES)[number];
export type JobStatus = (typeof JOB_STATUSES)[number];
export type ConfidenceLevel = (typeof CONFIDENCE_LEVELS)[number];
export type DocumentSourceType = (typeof DOCUMENT_SOURCE_TYPES)[number];
export type DocumentType = (typeof DOCUMENT_TYPES)[number];
export type PaymentStatus = (typeof PAYMENT_STATUSES)[number];

export type CurrencyCode = string;
export type ISODateString = string;
export type ISODateTimeString = string;

export interface AuthUser {
  id: string;
  email: string;
  display_name?: string | null;
  created_at: ISODateTimeString;
}

export interface SessionResponse {
  user?: AuthUser | null;
  expires_at?: ISODateTimeString | null;
}

export interface RegisterRequest {
  email: string;
  password: string;
  display_name?: string | null;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface MoneyValue {
  amount_minor: number;
  currency_code: CurrencyCode;
}

export interface FieldConfidence {
  field_name: string;
  confidence_score: number;
  confidence_level: ConfidenceLevel;
  source: "deterministic" | "ocr" | "ai_fallback" | "user";
  note?: string | null;
}

export interface DraftLineItem {
  description: string;
  quantity?: number | null;
  unit_price?: MoneyValue | null;
  line_total?: MoneyValue | null;
}

export interface DraftExtractionLine {
  text: string;
  page_index: number;
  bbox?: [number, number, number, number] | null;
  confidence?: number | null;
  source: string;
  line_index: number;
  role?: string | null;
  role_confidence?: number | null;
  role_scores: Record<string, number>;
  tags: string[];
}

export interface DraftFieldCandidate {
  field_name: string;
  value: string;
  confidence: number;
  strategy: string;
  source_line?: string | null;
  line_role?: string | null;
}

export interface SourceDocumentMetadata {
  original_file_name: string;
  content_type: string;
  file_size_bytes?: number | null;
  page_count?: number | null;
  extraction_method?: string | null;
}

export interface Category {
  id: string;
  label: string;
  color_token?: string | null;
  is_system: boolean;
  is_active: boolean;
}

export interface DocumentUploadRequest {
  original_file_name: string;
  content_type: string;
  source_type: DocumentSourceType;
  file_size_bytes?: number | null;
}

export interface DocumentRecord {
  id: string;
  status: DocumentStatus;
  document_type?: DocumentType | null;
  original_file_name: string;
  content_type: string;
  source_type: DocumentSourceType;
  file_size_bytes?: number | null;
  page_count?: number | null;
  storage_key: string;
  file_url: string;
  preview_url: string;
  processing_error?: string | null;
  extraction_job_id: string;
  uploaded_at: ISODateTimeString;
  updated_at: ISODateTimeString;
}

export interface ExtractionDraft {
  document_id: string;
  merchant_name?: string | null;
  document_type?: DocumentType | null;
  document_date?: ISODateString | null;
  due_date?: ISODateString | null;
  subtotal?: MoneyValue | null;
  tax?: MoneyValue | null;
  tip?: MoneyValue | null;
  total?: MoneyValue | null;
  payment_status?: PaymentStatus | null;
  category_hint?: string | null;
  reimbursement_flag?: boolean;
  tax_related_flag?: boolean;
  recurring_bill_flag?: boolean;
  raw_text_excerpt?: string | null;
  raw_ocr_output?: string | null;
  source_metadata?: SourceDocumentMetadata | null;
  line_items: DraftLineItem[];
  extracted_lines?: DraftExtractionLine[];
  field_candidates?: DraftFieldCandidate[];
  field_confidence: FieldConfidence[];
  review_status: "pending_review" | "reviewed";
}

export interface ReviewedExpenseSaveRequest {
  document_id: string;
  merchant_name: string;
  document_type?: DocumentType | null;
  document_date?: ISODateString | null;
  due_date?: ISODateString | null;
  subtotal?: MoneyValue | null;
  tax?: MoneyValue | null;
  tip?: MoneyValue | null;
  total?: MoneyValue | null;
  payment_status?: PaymentStatus | null;
  category_label?: string | null;
  reimbursement_flag?: boolean;
  tax_related_flag?: boolean;
  recurring_bill_flag?: boolean;
  notes?: string | null;
  line_items: DraftLineItem[];
}

export interface ReviewAuditMetadata {
  reviewed_at?: ISODateTimeString | null;
  changed_fields?: string[];
  confidence_summary?: {
    low_confidence_fields: string[];
    overall_confidence?: number | null;
  } | null;
}

export interface ExpenseRecord {
  id: string;
  document_id: string;
  merchant_name: string;
  document_type?: DocumentType | null;
  document_date?: ISODateString | null;
  due_date?: ISODateString | null;
  subtotal?: MoneyValue | null;
  tax?: MoneyValue | null;
  tip?: MoneyValue | null;
  total: MoneyValue;
  payment_status?: PaymentStatus | null;
  category_label?: string | null;
  reimbursement_flag?: boolean;
  tax_related_flag?: boolean;
  recurring_bill_flag?: boolean;
  notes?: string | null;
  line_items: DraftLineItem[];
  review_metadata?: ReviewAuditMetadata | null;
  saved_at: ISODateTimeString;
}

export interface RecurringBill {
  id: string;
  label: string;
  cadence: "monthly" | "quarterly" | "yearly";
  next_due_date: ISODateString;
  amount?: MoneyValue | null;
  category_label?: string | null;
  status: Extract<PaymentStatus, "due_soon" | "overdue" | "pending" | "paid">;
}

export interface IncomeRecord {
  id: string;
  label: string;
  amount: MoneyValue;
  income_date: ISODateString;
}

export interface DashboardSummary {
  total_spending: MoneyValue;
  total_income: MoneyValue;
  net_cash_flow: MoneyValue;
  transaction_count: number;
  saved_document_count: number;
  bills_due_soon: number;
  uncategorized_items: number;
  exports_created: number;
}

export interface ExportRequest {
  format: "xlsx";
  export_type?: "budgeting" | "reimbursement" | "bookkeeping" | "tax";
  filters?: {
    category_label?: string | null;
    date_from?: ISODateString | null;
    date_to?: ISODateString | null;
    payment_status?: PaymentStatus | null;
    reimbursement_flag?: boolean | null;
    tax_related_flag?: boolean | null;
  };
}

export interface ExportJob {
  id: string;
  status: "queued" | "processing" | "completed" | "failed";
  format: "xlsx";
  export_type: "budgeting" | "reimbursement" | "bookkeeping" | "tax";
  requested_at: ISODateTimeString;
  completed_at?: ISODateTimeString | null;
  download_url?: string | null;
  file_name?: string | null;
  row_count: number;
}
