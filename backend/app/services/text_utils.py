"""Shared text/domain normalization helpers used across extraction and categorization."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

TextNormalizer = Callable[[str], str]

CAMEL_CASE_BOUNDARIES = (
    re.compile(r"(?<=[a-z])(?=[A-Z])"),
    re.compile(r"(?<=[A-Z])(?=[A-Z][a-z])"),
)
ALPHANUMERIC_BOUNDARIES = (
    re.compile(r"(?<=[A-Za-z])(?=\d)"),
    re.compile(r"(?<=\d)(?=[A-Za-z])"),
)
LABELED_VALUE_PATTERN = re.compile(
    r"^\s*(?P<label>[^:=]{2,80}?)\s*[:=]\s*(?P<value>.+?)\s*$"
)
GENERIC_FIELD_LABELS = frozenset(
    {
        "account holder",
        "amount",
        "authorization",
        "authorization date",
        "balance",
        "balance due",
        "bill to",
        "billing frequency",
        "billing details",
        "billed to",
        "confirmation",
        "confirmation number",
        "customer email",
        "customer id",
        "customer tax id",
        "date",
        "description",
        "due date",
        "effective date",
        "email",
        "invoice",
        "invoice date",
        "invoice number",
        "item",
        "member id",
        "number",
        "order id",
        "order number",
        "page",
        "payment",
        "payment frequency",
        "payment method",
        "price",
        "purchaser email",
        "quantity",
        "rate",
        "receipt number",
        "recipient",
        "reference",
        "statement date",
        "subtotal",
        "summary",
        "tax",
        "total",
        "transaction",
        "transaction date",
        "transaction id",
    }
)
GENERIC_FIELD_SUFFIXES = (
    " amount",
    " date",
    " email",
    " frequency",
    " id",
    " method",
    " number",
)
GENERIC_DOMAIN_TERMS = frozenset(
    {
        "co",
        "com",
        "email",
        "gmail",
        "help",
        "hotmail",
        "icloud",
        "mail",
        "net",
        "no",
        "noreply",
        "org",
        "outlook",
        "reply",
        "secure",
        "support",
        "www",
        "yahoo",
    }
)


def expand_structural_spacing(value: str) -> str:
    expanded = value
    for pattern in [*CAMEL_CASE_BOUNDARIES, *ALPHANUMERIC_BOUNDARIES]:
        expanded = pattern.sub(" ", expanded)
    return re.sub(r"\s+", " ", expanded).strip()


def normalize_text(
    value: str,
    *,
    ocr_replacements: tuple[tuple[str, str], ...] = (),
) -> str:
    normalized = expand_structural_spacing(value).lower().replace("&", " and ")
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    for source, replacement in ocr_replacements:
        normalized = normalized.replace(source, replacement)
    return re.sub(r"\s+", " ", normalized).strip()


def tokenize_text(value: str, *, min_length: int = 2) -> set[str]:
    return {token for token in value.split() if len(token) >= min_length}


def core_name(value: str, *, legal_suffix_tokens: frozenset[str]) -> str:
    return " ".join(
        token
        for token in tokenize_text(value)
        if token not in legal_suffix_tokens
    )


def split_labeled_value(value: str) -> tuple[str | None, str | None]:
    match = LABELED_VALUE_PATTERN.match(expand_structural_spacing(value))
    if match is None:
        return (None, None)
    return (
        match.group("label").strip() or None,
        match.group("value").strip() or None,
    )


def looks_like_generic_field_label(
    value: str,
    *,
    normalizer: TextNormalizer = normalize_text,
) -> bool:
    normalized = normalizer(value)
    if not normalized:
        return False
    if normalized in GENERIC_FIELD_LABELS:
        return True
    return any(normalized.endswith(suffix) for suffix in GENERIC_FIELD_SUFFIXES)


def is_generic_domain_term(
    value: str,
    *,
    normalizer: TextNormalizer = normalize_text,
) -> bool:
    normalized = normalizer(value)
    return not normalized or normalized in GENERIC_DOMAIN_TERMS


def extract_domain_terms(
    raw_text: str,
    *,
    normalizer: TextNormalizer = normalize_text,
    min_token_length: int = 2,
) -> set[str]:
    domains: set[str] = set()
    hosts = re.findall(
        r"(?:https?://)?(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})",
        raw_text.lower(),
    )
    for host in hosts:
        labels = [label for label in host.strip(".").split(".") if label and label != "www"]
        for label in labels:
            normalized_label = normalizer(label)
            if is_generic_domain_term(normalized_label, normalizer=normalizer):
                continue
            domains.add(normalized_label)
            domains.update(
                token
                for token in tokenize_text(normalized_label, min_length=min_token_length)
                if not is_generic_domain_term(token, normalizer=normalizer)
            )
    return domains


def merge_unique_casefolded(
    current: Iterable[str],
    incoming: Iterable[str],
    *,
    normalizer: TextNormalizer = normalize_text,
) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()

    for value in [*current, *incoming]:
        cleaned = value.strip()
        key = normalizer(cleaned)
        if not cleaned or not key or key in seen:
            continue
        seen.add(key)
        merged.append(cleaned)
    return merged
