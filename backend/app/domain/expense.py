from dataclasses import dataclass, field

from app.domain.money import Money, add_money


@dataclass(frozen=True)
class NormalizedExpense:
    document_id: str
    merchant_name: str
    document_date: str | None
    due_date: str | None
    subtotal: Money | None
    tax: Money | None
    tip: Money | None
    total: Money
    category_label: str | None
    notes: str | None
    line_items: list[dict[str, object]] = field(default_factory=list)


def resolve_total(
    *,
    subtotal: Money | None,
    tax: Money | None,
    tip: Money | None,
    total: Money | None
) -> Money:
    if total is not None:
        return total

    resolved = add_money(subtotal, tax, tip)
    if resolved is None:
        raise ValueError("A total, or at least one monetary component, is required.")
    return resolved
