from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    amount_minor: int
    currency_code: str


def add_money(*values: Money | None) -> Money | None:
    present_values = [value for value in values if value is not None]
    if not present_values:
        return None

    currency_code = present_values[0].currency_code
    if any(value.currency_code != currency_code for value in present_values):
        raise ValueError("Money values must use the same currency code.")

    total_minor = sum(value.amount_minor for value in present_values)
    return Money(amount_minor=total_minor, currency_code=currency_code)
