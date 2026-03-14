from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import FieldConfidence, MoneyValue, StrictModel

SourceType = Literal["receipt", "invoice", "bill", "screenshot", "pdf", "photo", "other"]
DocumentType = Literal["receipt", "invoice", "bill", "income", "other"]
PaymentStatus = Literal["pending", "paid", "due_soon", "overdue"]
DocumentStatus = Literal["uploaded", "queued", "processing", "ready_for_review", "saved", "failed"]


class DocumentUploadRequest(StrictModel):
    original_file_name: str
    content_type: str
    source_type: SourceType
    file_size_bytes: int | None = None


class DocumentRecord(StrictModel):
    id: str
    status: DocumentStatus
    document_type: DocumentType | None = None
    original_file_name: str
    content_type: str
    source_type: SourceType
    file_size_bytes: int | None = None
    page_count: int | None = None
    storage_key: str
    file_url: str
    preview_url: str
    processing_error: str | None = None
    extraction_job_id: str
    uploaded_at: datetime
    updated_at: datetime


class SourceDocumentMetadata(StrictModel):
    original_file_name: str
    content_type: str
    file_size_bytes: int | None = None
    page_count: int | None = None
    extraction_method: str | None = None


class DraftLineItem(StrictModel):
    description: str
    quantity: float | None = None
    unit_price: MoneyValue | None = None
    line_total: MoneyValue | None = None


class DraftExtractionLine(StrictModel):
    text: str
    page_index: int = 0
    bbox: tuple[float, float, float, float] | None = None
    confidence: float | None = None
    source: str = "ocr"
    line_index: int = 0
    role: str | None = None
    role_confidence: float | None = None
    role_scores: dict[str, float] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class DraftFieldCandidate(StrictModel):
    field_name: str
    value: str
    confidence: float
    strategy: str
    source_line: str | None = None
    line_role: str | None = None


class ExtractionDraft(StrictModel):
    document_id: str
    merchant_name: str | None = None
    document_type: DocumentType | None = None
    document_date: str | None = None
    due_date: str | None = None
    subtotal: MoneyValue | None = None
    tax: MoneyValue | None = None
    tip: MoneyValue | None = None
    total: MoneyValue | None = None
    payment_status: PaymentStatus | None = None
    category_hint: str | None = None
    reimbursement_flag: bool = False
    tax_related_flag: bool = False
    recurring_bill_flag: bool = False
    raw_text_excerpt: str | None = None
    raw_ocr_output: str | None = None
    source_metadata: SourceDocumentMetadata | None = None
    line_items: list[DraftLineItem] = Field(default_factory=list)
    extracted_lines: list[DraftExtractionLine] = Field(default_factory=list)
    field_candidates: list[DraftFieldCandidate] = Field(default_factory=list)
    field_confidence: list[FieldConfidence] = Field(default_factory=list)
    review_status: Literal["pending_review", "reviewed"] = "pending_review"


class ExtractionDraftUpdate(StrictModel):
    merchant_name: str | None = None
    document_type: DocumentType | None = None
    document_date: str | None = None
    due_date: str | None = None
    subtotal: MoneyValue | None = None
    tax: MoneyValue | None = None
    tip: MoneyValue | None = None
    total: MoneyValue | None = None
    payment_status: PaymentStatus | None = None
    category_hint: str | None = None
    reimbursement_flag: bool | None = None
    tax_related_flag: bool | None = None
    recurring_bill_flag: bool | None = None
    raw_text_excerpt: str | None = None
    raw_ocr_output: str | None = None
    line_items: list[DraftLineItem] | None = None
    extracted_lines: list[DraftExtractionLine] | None = None
    field_candidates: list[DraftFieldCandidate] | None = None
