import type { MoneyValue } from "@expense-manager/contracts";

export function formatMoney(value: MoneyValue | number, locale = "en-US") {
  const amount =
    typeof value === "number" ? value : value.amount_minor / 100;
  const currency =
    typeof value === "number" ? "USD" : value.currency_code;

  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency
  }).format(amount);
}

export function formatCompactNumber(value: number) {
  return new Intl.NumberFormat("en-US", {
    notation: "compact",
    maximumFractionDigits: 1
  }).format(value);
}
