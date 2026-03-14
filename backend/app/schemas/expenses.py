from datetime import datetime

from pydantic import Field

from app.schemas.common import MoneyValue, StrictModel
from app.schemas.documents import DocumentType, DraftLineItem, PaymentStatus


class ConfidenceSummary(StrictModel):
    low_confidence_fields: list[str] = Field(default_factory=list)
    overall_confidence: float | None = None


class ReviewMetadata(StrictModel):
    reviewed_at: datetime | None = None
    changed_fields: list[str] = Field(default_factory=list)
    confidence_summary: ConfidenceSummary | None = None


class ReviewedExpenseSaveRequest(StrictModel):
    document_id: str
    merchant_name: str
    document_type: DocumentType | None = None
    document_date: str | None = None
    due_date: str | None = None
    subtotal: MoneyValue | None = None
    tax: MoneyValue | None = None
    tip: MoneyValue | None = None
    total: MoneyValue | None = None
    payment_status: PaymentStatus | None = None
    category_label: str | None = None
    reimbursement_flag: bool = False
    tax_related_flag: bool = False
    recurring_bill_flag: bool = False
    notes: str | None = None
    line_items: list[DraftLineItem] = Field(default_factory=list)


class ExpenseRecord(StrictModel):
    id: str
    document_id: str
    merchant_name: str
    document_type: DocumentType | None = None
    document_date: str | None = None
    due_date: str | None = None
    subtotal: MoneyValue | None = None
    tax: MoneyValue | None = None
    tip: MoneyValue | None = None
    total: MoneyValue
    payment_status: PaymentStatus | None = None
    category_label: str | None = None
    reimbursement_flag: bool = False
    tax_related_flag: bool = False
    recurring_bill_flag: bool = False
    notes: str | None = None
    line_items: list[DraftLineItem] = Field(default_factory=list)
    review_metadata: ReviewMetadata | None = None
    saved_at: datetime
