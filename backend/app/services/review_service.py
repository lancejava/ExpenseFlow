from uuid import uuid4

from app.domain.money import Money
from app.repositories.base import AppRepository
from app.repositories.sql import utcnow
from app.schemas.common import MoneyValue
from app.schemas.expenses import (
    ConfidenceSummary,
    ExpenseRecord,
    ReviewedExpenseSaveRequest,
    ReviewMetadata,
)
from app.services.categorization.rules import CategorySuggester
from app.services.normalization.expense_normalizer import ExpenseNormalizer
from app.services.text_utils import normalize_text


class ReviewService:
    def __init__(
        self,
        *,
        repository: AppRepository,
        normalizer: ExpenseNormalizer,
        category_suggester: CategorySuggester,
    ) -> None:
        self.repository = repository
        self.normalizer = normalizer
        self.category_suggester = category_suggester

    def save_reviewed_expense(
        self,
        user_id: str,
        document_id: str,
        request: ReviewedExpenseSaveRequest
    ) -> ExpenseRecord:
        if document_id != request.document_id:
            raise ValueError("Path document_id must match request document_id.")

        self.repository.get_document(user_id=user_id, document_id=document_id)
        existing_draft = self.repository.get_draft(user_id=user_id, document_id=document_id)
        review_context = self._review_context_text(existing_draft, request)
        normalized = self.normalizer.normalize(
            request,
            user_id=user_id,
            raw_text=review_context,
        )
        changed_fields = self._changed_fields(existing_draft, request)
        low_confidence_fields = [
            field.field_name for field in existing_draft.field_confidence
            if field.confidence_level != "high"
        ]
        overall_confidence = (
            sum(field.confidence_score for field in existing_draft.field_confidence)
            / len(existing_draft.field_confidence)
            if existing_draft.field_confidence
            else None
        )

        expense = ExpenseRecord(
            id=str(uuid4()),
            document_id=normalized.document_id,
            merchant_name=normalized.merchant_name,
            document_type=request.document_type or existing_draft.document_type,
            document_date=normalized.document_date,
            due_date=normalized.due_date,
            subtotal=self._from_money(normalized.subtotal),
            tax=self._from_money(normalized.tax),
            tip=self._from_money(normalized.tip),
            total=self._from_money(normalized.total),
            payment_status=request.payment_status or existing_draft.payment_status,
            category_label=normalized.category_label,
            reimbursement_flag=request.reimbursement_flag,
            tax_related_flag=request.tax_related_flag,
            recurring_bill_flag=request.recurring_bill_flag,
            notes=normalized.notes,
            line_items=request.line_items,
            review_metadata=ReviewMetadata(
                reviewed_at=utcnow(),
                changed_fields=changed_fields,
                confidence_summary=ConfidenceSummary(
                    low_confidence_fields=low_confidence_fields,
                    overall_confidence=overall_confidence,
                ),
            ),
            saved_at=utcnow()
        )
        reviewed_draft = existing_draft.model_copy(update={"review_status": "reviewed"})
        with self.repository.transaction() as repository:
            repository.save_expense(user_id=user_id, expense=expense)
            repository.update_document_status(
                user_id=user_id,
                document_id=document_id,
                status="saved",
            )
            repository.save_draft(user_id=user_id, draft=reviewed_draft)
            self.category_suggester.learn(
                user_id=user_id,
                merchant_name=normalized.merchant_name,
                category_label=normalized.category_label,
                raw_text=review_context,
                observed_aliases=self._merchant_aliases_from_review(
                    draft=existing_draft,
                    saved_merchant_name=normalized.merchant_name,
                ),
                repository=repository,
            )
        return expense

    def _from_money(self, value: Money | None) -> MoneyValue | None:
        if value is None:
            return None
        return MoneyValue(amount_minor=value.amount_minor, currency_code=value.currency_code)

    def _changed_fields(
        self,
        draft,
        request: ReviewedExpenseSaveRequest
    ) -> list[str]:
        request_payload = request.model_dump(mode="json")
        changed_fields: list[str] = []
        field_names = (
            "merchant_name",
            "document_type",
            "document_date",
            "due_date",
            "subtotal",
            "tax",
            "tip",
            "total",
            "payment_status",
            "category_label",
            "reimbursement_flag",
            "tax_related_flag",
            "recurring_bill_flag",
            "line_items",
        )
        for field_name in field_names:
            draft_value = getattr(
                draft,
                field_name if field_name != "category_label" else "category_hint",
                None,
            )
            request_value = request_payload.get(field_name)
            if hasattr(draft_value, "model_dump"):
                draft_value = draft_value.model_dump(mode="json")
            if field_name == "category_label":
                draft_value = draft.category_hint
            if draft_value != request_value:
                changed_fields.append(field_name)
        return changed_fields

    def _review_context_text(self, draft, request: ReviewedExpenseSaveRequest) -> str:
        parts = [
            draft.raw_ocr_output or "",
            draft.raw_text_excerpt or "",
            request.notes or "",
            " ".join(item.description for item in request.line_items if item.description),
        ]
        return "\n".join(part for part in parts if part.strip())

    def _merchant_aliases_from_review(
        self,
        *,
        draft,
        saved_merchant_name: str,
    ) -> list[str]:
        if not draft.merchant_name:
            return []

        extracted_name = draft.merchant_name.strip()
        canonical_name = saved_merchant_name.strip()
        if not extracted_name or not canonical_name:
            return []
        if extracted_name.casefold() == canonical_name.casefold():
            return [extracted_name]

        extracted_normalized = self._normalized_merchant_name(extracted_name)
        canonical_normalized = self._normalized_merchant_name(canonical_name)
        if not extracted_normalized or not canonical_normalized:
            return []

        overlap = set(extracted_normalized.split()) & set(canonical_normalized.split())
        if overlap:
            return [extracted_name]
        return []

    def _normalized_merchant_name(self, value: str) -> str:
        return normalize_text(value)
