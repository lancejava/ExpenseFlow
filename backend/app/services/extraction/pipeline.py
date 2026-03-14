from app.schemas.common import MoneyValue
from app.schemas.documents import (
    DocumentRecord,
    DraftExtractionLine,
    DraftFieldCandidate,
    DraftLineItem,
    ExtractionDraft,
    SourceDocumentMetadata,
)
from app.services.categorization.rules import CategorySuggester
from app.services.confidence.scoring import ConfidenceScorer
from app.services.extraction.parser import ExpenseTextParser
from app.services.extraction.text_extractor import DocumentTextExtractor


class ExtractionPipeline:
    def __init__(
        self,
        *,
        text_extractor: DocumentTextExtractor,
        text_parser: ExpenseTextParser,
        confidence_scorer: ConfidenceScorer,
        category_suggester: CategorySuggester,
        default_currency_code: str
    ) -> None:
        self.text_extractor = text_extractor
        self.text_parser = text_parser
        self.confidence_scorer = confidence_scorer
        self.category_suggester = category_suggester
        self.default_currency_code = default_currency_code

    def build_draft(
        self,
        *,
        user_id: str,
        document: DocumentRecord,
        document_path: str,
    ) -> ExtractionDraft:
        extracted_text = self.text_extractor.extract(
            document_path=document_path,
            content_type=document.content_type,
            original_file_name=document.original_file_name,
        )
        parsed = self.text_parser.parse(
            raw_text=extracted_text.raw_text,
            original_file_name=document.original_file_name,
            source_type=document.source_type,
            text_lines=extracted_text.text_lines,
            user_id=user_id,
        )
        category_hint = self.category_suggester.suggest(
            parsed.merchant_name.value,
            user_id=user_id,
            raw_text=extracted_text.raw_text,
            document_type=parsed.document_type,
        )

        return ExtractionDraft(
            document_id=document.id,
            merchant_name=parsed.merchant_name.value,
            document_type=parsed.document_type,
            document_date=parsed.document_date.value if parsed.document_date else None,
            due_date=parsed.due_date.value if parsed.due_date else None,
            subtotal=self._money(parsed.subtotal.amount_minor if parsed.subtotal else None),
            tax=self._money(parsed.tax.amount_minor if parsed.tax else None),
            tip=self._money(parsed.tip.amount_minor if parsed.tip else None),
            total=self._money(parsed.total.amount_minor if parsed.total else None),
            payment_status=parsed.payment_status,
            category_hint=category_hint,
            reimbursement_flag=parsed.reimbursement_flag,
            tax_related_flag=parsed.tax_related_flag,
            recurring_bill_flag=parsed.recurring_bill_flag,
            raw_text_excerpt=extracted_text.raw_text[:1200] if extracted_text.raw_text else None,
            raw_ocr_output=extracted_text.raw_ocr_output or None,
            source_metadata=SourceDocumentMetadata(
                original_file_name=document.original_file_name,
                content_type=document.content_type,
                file_size_bytes=document.file_size_bytes,
                page_count=extracted_text.page_count,
                extraction_method=extracted_text.extraction_method,
            ),
            line_items=[
                DraftLineItem(
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=self._money(item.unit_price_minor),
                    line_total=self._money(item.line_total_minor),
                )
                for item in parsed.line_items
            ],
            extracted_lines=[
                DraftExtractionLine(
                    text=line.text,
                    page_index=line.page_index,
                    bbox=line.bbox,
                    confidence=line.confidence,
                    source=line.source,
                    line_index=line.line_index,
                    role=line.role,
                    role_confidence=line.role_confidence,
                    role_scores=line.role_scores,
                    tags=list(line.tags),
                )
                for line in parsed.extracted_lines
            ],
            field_candidates=[
                DraftFieldCandidate(
                    field_name=candidate.field_name,
                    value=candidate.value,
                    confidence=candidate.confidence,
                    strategy=candidate.strategy,
                    source_line=candidate.source_line,
                    line_role=candidate.line_role,
                )
                for candidate in parsed.field_candidates
            ],
            field_confidence=self.confidence_scorer.score_fields(
                merchant_name=parsed.merchant_name,
                document_date=parsed.document_date,
                due_date=parsed.due_date,
                total=parsed.total,
                extraction_method=extracted_text.extraction_method,
            ),
            review_status="pending_review"
        )

    def _money(self, amount_minor: int | None) -> MoneyValue | None:
        if amount_minor is None:
            return None
        return MoneyValue(
            amount_minor=amount_minor,
            currency_code=self.default_currency_code,
        )
