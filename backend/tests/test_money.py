import pytest

from app.domain.expense import resolve_total
from app.domain.money import Money, add_money


def test_add_money_requires_matching_currencies() -> None:
    with pytest.raises(ValueError):
        add_money(
            Money(amount_minor=100, currency_code="USD"),
            Money(amount_minor=100, currency_code="EUR")
        )


def test_resolve_total_sums_available_components() -> None:
    resolved = resolve_total(
        subtotal=Money(amount_minor=1800, currency_code="USD"),
        tax=Money(amount_minor=144, currency_code="USD"),
        tip=Money(amount_minor=300, currency_code="USD"),
        total=None
    )

    assert resolved.amount_minor == 2244
    assert resolved.currency_code == "USD"
