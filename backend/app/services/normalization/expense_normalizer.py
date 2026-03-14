from app.domain.expense import NormalizedExpense, resolve_total
from app.domain.money import Money
from app.schemas.common import MoneyValue
from app.schemas.expenses import ReviewedExpenseSaveRequest
from app.services.categorization.rules import CategorySuggester


class ExpenseNormalizer:
    def __init__(
        self,
        *,
        default_currency_code: str,
        category_suggester: CategorySuggester
    ) -> None:
        self.default_currency_code = default_currency_code
        self.category_suggester = category_suggester

    def normalize(
        self,
        request: ReviewedExpenseSaveRequest,
        *,
        user_id: str | None = None,
        raw_text: str | None = None,
    ) -> NormalizedExpense:
        subtotal = self._to_money(request.subtotal)
        tax = self._to_money(request.tax)
        tip = self._to_money(request.tip)
        total = self._to_money(request.total)
        resolved_total = resolve_total(subtotal=subtotal, tax=tax, tip=tip, total=total)
        category_label = (
            request.category_label
            or self.category_suggester.suggest(
                request.merchant_name,
                user_id=user_id,
                raw_text=raw_text,
                document_type=request.document_type,
            )
        )

        return NormalizedExpense(
            document_id=request.document_id,
            merchant_name=request.merchant_name.strip(),
            document_date=request.document_date,
            due_date=request.due_date,
            subtotal=subtotal,
            tax=tax,
            tip=tip,
            total=resolved_total,
            category_label=category_label,
            notes=request.notes,
            line_items=[item.model_dump(mode="json") for item in request.line_items]
        )

    def _to_money(self, value: MoneyValue | None) -> Money | None:
        if value is None:
            return None

        currency_code = value.currency_code.strip().upper() or self.default_currency_code
        return Money(amount_minor=value.amount_minor, currency_code=currency_code)
