from app.schemas.common import FieldConfidence
from app.services.extraction.types import ParsedAmount, ParsedDate, ParsedField


class ConfidenceScorer:
    def score_fields(
        self,
        *,
        merchant_name: ParsedField,
        document_date: ParsedDate | None,
        due_date: ParsedDate | None,
        total: ParsedAmount | None,
        extraction_method: str
    ) -> list[FieldConfidence]:
        total_score = total.confidence if total is not None else 0.36
        total_level = self._to_level(total_score)
        source = "ocr" if "ocr" in extraction_method else "deterministic"

        return [
            FieldConfidence(
                field_name="merchant_name",
                confidence_score=merchant_name.confidence,
                confidence_level=self._to_level(merchant_name.confidence),
                source="deterministic",
                note=merchant_name.note
            ),
            FieldConfidence(
                field_name="document_date",
                confidence_score=document_date.confidence if document_date else 0.44,
                confidence_level=self._to_level(
                    document_date.confidence if document_date else 0.44
                ),
                source=source,
                note=None if document_date else "Date may need manual review."
            ),
            FieldConfidence(
                field_name="due_date",
                confidence_score=due_date.confidence if due_date else 0.4,
                confidence_level=self._to_level(due_date.confidence if due_date else 0.4),
                source=source,
                note=None if due_date else "Due date was not found."
            ),
            FieldConfidence(
                field_name="total",
                confidence_score=total_score,
                confidence_level=total_level,
                source=source,
                note=None if total is not None else "Total could not be inferred."
            )
        ]

    def _to_level(self, score: float) -> str:
        if score >= 0.85:
            return "high"
        if score >= 0.6:
            return "medium"
        return "low"
