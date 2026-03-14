from __future__ import annotations

import re
from dataclasses import replace

from app.services.extraction.types import ExtractedTextLine
from app.services.text_utils import (
    looks_like_generic_field_label,
    normalize_text,
    split_labeled_value,
)

ROLE_PRIORITY = {
    "merchant": 0,
    "payment_field": 1,
    "summary": 2,
    "date": 3,
    "line_item": 4,
    "header": 5,
    "metadata": 6,
    "contact": 7,
    "document_chrome": 8,
    "noise": 9,
}

SUMMARY_KEYWORDS = {
    "subtotal": "subtotal",
    "sub total": "subtotal",
    "tax": "tax",
    "vat": "tax",
    "gst": "tax",
    "tip": "tip",
    "gratuity": "tip",
    "total": "total",
    "grand total": "total",
    "amount due": "total",
    "balance due": "total",
    "payment due": "total",
    "minimum payment due": "total",
    "amount paid": "total",
    "charged amount": "total",
    "transaction amount": "total",
}

DOCUMENT_CHROME_HINTS = (
    "inbox",
    "to me",
    "via ",
    "automated response",
    "unsubscribe",
    "view in browser",
    "sent from my iphone",
    "sent from my ipad",
    "gmail",
    "outlook",
    "messages",
)

NON_STOREFRONT_DOMAIN_HINTS = (
    "support.",
    "help.",
    "secure.",
    "mail.",
    "no-reply",
    "gmail.com",
    "outlook.com",
)

GENERIC_HEADER_HINTS = (
    "receipt details",
    "payment details",
    "transaction details",
    "billing details",
    "order summary",
    "payment summary",
    "statement summary",
    "confirmation details",
)

CONTACT_HINTS = (
    "@",
    "www.",
    ".com",
    ".net",
    ".org",
    "http://",
    "https://",
    "call",
    "support",
    "customer service",
)

METADATA_HINTS = (
    "confirmation",
    "reference",
    "approval",
    "authorization",
    "auth code",
    "invoice #",
    "order #",
    "account #",
    "customer id",
    "member id",
    "receipt #",
    "transaction id",
    "card:",
    "expire:",
    "tracking",
)

RECIPIENT_LABEL_HINTS = (
    "resident name",
    "customer name",
    "member name",
    "patient name",
    "account holder",
    "tenant name",
    "bill to",
    "ship to",
    "recipient",
    "name",
)

METADATA_LABEL_HINTS = (
    "transaction",
    "transaction #",
    "transaction id",
    "authorization date",
    "authorization",
    "bank account ending",
    "account ending",
    "payment made by",
    "payment frequency",
    "confirmation",
    "confirmation #",
    "reference",
    "reference #",
)

MERCHANT_LABEL_HINTS = (
    "merchant",
    "merchant name",
    "vendor",
    "seller",
    "payee",
    "billed as",
    "descriptor",
    "property management company",
    "management company",
    "property manager",
    "landlord",
    "lessor",
    "leasing office",
    "apartment community",
    "community",
    "service provider",
    "utility provider",
    "loan servicer",
    "issuer",
    "billing company",
)

MERCHANT_CONTEXT_LABEL_HINTS = (
    "property management company",
    "management company",
    "property manager",
    "landlord",
    "lessor",
    "leasing office",
    "apartment community",
    "service provider",
    "utility provider",
    "loan servicer",
    "billing company",
)

MERCHANT_FIELD_PATTERNS = (
    re.compile(
        r"^\s*(?:merchant|merchant name|vendor|seller|payee|billed as|descriptor)\s*[:\-]",
        re.I,
    ),
    re.compile(r"statement will show .+? for this transaction", re.I),
)
DOCUMENT_HEADER_MERCHANT_PATTERN = re.compile(
    r"^\s*(?:invoice|receipt|statement|bill)\s+from\s+(?P<value>.+?)\s*$",
    re.I,
)

DATE_LABEL_HINTS = (
    "date",
    "invoice date",
    "receipt date",
    "transaction date",
    "statement date",
    "bill date",
    "issue date",
    "issued",
    "due date",
    "pay by",
    "pay before",
)

ADDRESS_HINTS = (
    "street",
    " st ",
    " road",
    " rd",
    " avenue",
    " ave",
    " boulevard",
    " blvd",
    " suite",
    " ste",
    " apt",
    "po box",
)

AMOUNT_PATTERN = re.compile(
    r"(?<![A-Za-z0-9/])[-+]?[$€£]?\s?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}(?!\d)"
)
DATE_PATTERNS = (
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}(?=\d{1,2}:\d{2}(?:\s?[AP]M)?)", re.I),
    re.compile(
        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{2,4}\b",
        re.I,
    ),
)

EXPLICIT_AMOUNT_FIELD_PATTERN = re.compile(
    r"^\s*(?:amount|amount paid|payment amount|charged amount|transaction amount)\s*[:=]",
    re.I,
)
GREETING_PATTERN = re.compile(r"^\s*dear\b", re.I)


class LineRoleClassifier:
    def classify(self, lines: list[ExtractedTextLine]) -> list[ExtractedTextLine]:
        indexed_lines = [
            replace(line, line_index=index)
            for index, line in enumerate(lines)
        ]
        ordered_lines = sorted(indexed_lines, key=self._line_sort_key)
        classified: list[ExtractedTextLine] = []
        for index, line in enumerate(ordered_lines):
            classified.append(self._classify_line(line=line, line_index=index, lines=ordered_lines))
        return classified

    def _classify_line(
        self,
        *,
        line: ExtractedTextLine,
        line_index: int,
        lines: list[ExtractedTextLine],
    ) -> ExtractedTextLine:
        text = re.sub(r"\s+", " ", line.text).strip()
        normalized = self._normalize(text)
        token_count = len(normalized.split())
        alpha_count = sum(character.isalpha() for character in text)
        digit_count = sum(character.isdigit() for character in text)
        label_text, _ = split_labeled_value(text)
        normalized_label = self._normalize(label_text or "")
        uppercase_ratio = self._uppercase_ratio(text)
        amount_match = AMOUNT_PATTERN.search(text) is not None
        date_match = any(pattern.search(text) for pattern in DATE_PATTERNS)
        is_top = line_index < 4 or (line.bbox is not None and line.bbox[1] <= 180)
        explicit_merchant_field = any(pattern.search(text) for pattern in MERCHANT_FIELD_PATTERNS)
        document_header_merchant = DOCUMENT_HEADER_MERCHANT_PATTERN.search(text)
        explicit_amount_field = EXPLICIT_AMOUNT_FIELD_PATTERN.search(text) is not None
        greeting_like = GREETING_PATTERN.search(text) is not None
        generic_header_like = self._contains_any(normalized, GENERIC_HEADER_HINTS)
        generic_field_label_like = looks_like_generic_field_label(text)
        summary_targets = self._summary_targets(normalized)
        has_summary_neighbor = self._has_summary_neighbor(lines, line_index=line_index)
        has_storefront_neighbor = self._has_storefront_neighbor(lines, line_index=line_index)
        storefront_domain_like = self._is_storefront_domain(text, is_top=is_top)
        contact_like = self._contains_any(text, CONTACT_HINTS) and not storefront_domain_like
        chrome_like = self._contains_any(normalized, DOCUMENT_CHROME_HINTS)
        metadata_like = self._contains_any(normalized, METADATA_HINTS)
        address_like = self._contains_any(f" {normalized} ", ADDRESS_HINTS)
        recipient_field_like = self._contains_any(normalized_label, RECIPIENT_LABEL_HINTS)
        metadata_field_like = self._contains_any(normalized_label, METADATA_LABEL_HINTS)
        merchant_field_like = explicit_merchant_field or self._contains_any(
            normalized_label,
            MERCHANT_LABEL_HINTS,
        )
        merchant_context_field_like = self._contains_any(
            normalized_label,
            MERCHANT_CONTEXT_LABEL_HINTS,
        )
        line_item_like = amount_match and alpha_count >= 3 and not summary_targets

        scores = {role: 0.0 for role in ROLE_PRIORITY}
        tags: set[str] = set()

        if merchant_field_like:
            merchant_score = 0.99 if merchant_context_field_like else 0.98
            scores["merchant"] = max(scores["merchant"], merchant_score)
            scores["payment_field"] = max(scores["payment_field"], 0.92)
            tags.update({"merchant_field", "merchant_value"})
            if merchant_context_field_like:
                tags.add("merchant_context")

        if document_header_merchant is not None:
            scores["merchant"] = max(scores["merchant"], 0.99)
            scores["header"] = max(scores["header"], 0.72)
            tags.update({"merchant_value", "document_header"})

        if recipient_field_like or greeting_like:
            scores["metadata"] = max(scores["metadata"], 0.88)
            chrome_score = 0.72 if greeting_like else 0.58
            scores["document_chrome"] = max(scores["document_chrome"], chrome_score)
            tags.add("recipient_field")
            if greeting_like:
                tags.add("greeting")

        if metadata_field_like:
            scores["metadata"] = max(scores["metadata"], 0.84)
            tags.add("metadata_field")

        if generic_header_like:
            scores["header"] = max(scores["header"], 0.86)
            tags.add("section_header")

        if storefront_domain_like:
            scores["merchant"] = max(scores["merchant"], 0.96)
            scores["header"] = max(scores["header"], 0.74)
            tags.update({"domain", "merchant_value", "storefront_domain"})

        if (
            has_storefront_neighbor
            and alpha_count >= 3
            and token_count <= 5
            and digit_count == 0
            and not amount_match
            and not date_match
            and not contact_like
            and not chrome_like
        ):
            scores["merchant"] = max(scores["merchant"], 0.82)
            scores["header"] = max(scores["header"], 0.48)
            tags.add("merchant_context")

        if explicit_amount_field:
            scores["payment_field"] = max(scores["payment_field"], 0.9)
            scores["summary"] = max(scores["summary"], 0.82)
            tags.update({"summary_label", "summary_total"})

        if "statement will show" in normalized and "for this transaction" in normalized:
            scores["merchant"] = max(scores["merchant"], 0.97)
            scores["payment_field"] = max(scores["payment_field"], 0.95)
            tags.update({"descriptor_field", "merchant_value"})

        if summary_targets:
            scores["summary"] = max(scores["summary"], 0.8)
            scores["payment_field"] = max(scores["payment_field"], 0.52)
            tags.add("summary_label")
            for target in summary_targets:
                tags.add(f"summary_{target}")

        if amount_match:
            tags.add("amount_value")
            if summary_targets or has_summary_neighbor:
                scores["summary"] = max(scores["summary"], 0.74)
                tags.add("summary_value")
            elif explicit_amount_field:
                scores["summary"] = max(scores["summary"], 0.84)
                scores["payment_field"] = max(scores["payment_field"], 0.88)
                tags.add("summary_value")
            elif explicit_merchant_field:
                scores["payment_field"] = max(scores["payment_field"], 0.72)
            elif line_item_like:
                scores["line_item"] = max(scores["line_item"], 0.62)

        if date_match or self._contains_any(normalized, DATE_LABEL_HINTS):
            scores["date"] = max(scores["date"], 0.76 if date_match else 0.58)
            tags.add("date_value" if date_match else "date_label")

        if contact_like:
            scores["contact"] = max(scores["contact"], 0.82)
            if "@" in text:
                tags.add("email")
            if any(token in text.lower() for token in ("www.", ".com", ".net", ".org")):
                tags.add("domain")
            if re.search(r"\b\d{3}[-.)\s]?\d{3}[-.\s]?\d{4}\b", text):
                tags.add("phone")

        if chrome_like:
            scores["document_chrome"] = max(scores["document_chrome"], 0.92)
            tags.add("mail_chrome")

        if metadata_like or re.search(r"\b[A-Z0-9]{8,}\b", text):
            scores["metadata"] = max(scores["metadata"], 0.78)
            tags.add("identifier")

        if address_like or re.search(r"\b\d{5}(?:-\d{4})?\b", text):
            scores["contact"] = max(scores["contact"], 0.68)
            tags.add("address")

        if label_text and not (
            merchant_field_like
            or recipient_field_like
            or metadata_field_like
            or explicit_amount_field
            or date_match
        ):
            scores["metadata"] = max(scores["metadata"], 0.7)

        if generic_field_label_like and document_header_merchant is None and not summary_targets:
            scores["metadata"] = max(scores["metadata"], 0.82)
            if self._contains_any(normalized, ("email", "customer email", "purchaser email")):
                scores["contact"] = max(scores["contact"], 0.78)
                tags.add("contact_field")
            if self._contains_any(normalized, DATE_LABEL_HINTS):
                scores["date"] = max(scores["date"], 0.84)
                tags.add("date_label")
            tags.add("metadata_field")

        if line_item_like:
            scores["line_item"] = max(scores["line_item"], 0.56)

        if (
            is_top
            and alpha_count >= 3
            and token_count <= 6
            and not amount_match
            and not date_match
            and not label_text
            and not contact_like
            and not chrome_like
            and not metadata_like
            and not greeting_like
            and not generic_header_like
            and not recipient_field_like
        ):
            scores["merchant"] = max(scores["merchant"], 0.52)
            scores["header"] = max(scores["header"], 0.5)
            if uppercase_ratio >= 0.65 or digit_count == 0:
                scores["merchant"] = max(scores["merchant"], 0.63)

        if line.bbox is not None and line.bbox[1] <= 120:
            scores["header"] = max(scores["header"], 0.44)
            if alpha_count >= 3 and not amount_match:
                scores["merchant"] = max(scores["merchant"], 0.48)

        if alpha_count < 2 and not amount_match and not date_match:
            scores["noise"] = max(scores["noise"], 0.7)

        if token_count == 0:
            scores["noise"] = 1.0

        if chrome_like or contact_like:
            scores["merchant"] *= 0.25
            scores["header"] *= 0.4
        if metadata_like:
            scores["merchant"] *= 0.35
            scores["summary"] *= 0.45
        if generic_header_like:
            scores["merchant"] *= 0.2
            scores["payment_field"] *= 0.55
        if recipient_field_like or greeting_like:
            scores["merchant"] *= 0.08
            scores["header"] *= 0.25
        if metadata_field_like:
            scores["merchant"] *= 0.1
        if generic_field_label_like and document_header_merchant is None:
            scores["merchant"] *= 0.05
            scores["header"] *= 0.2
        if summary_targets:
            scores["line_item"] *= 0.25
            scores["merchant"] *= 0.35
        if merchant_field_like:
            scores["summary"] *= 0.4
            scores["line_item"] *= 0.3
        if line_item_like and not summary_targets:
            scores["summary"] *= 0.5

        bounded_scores = {
            role: max(0.0, min(round(score, 4), 0.99))
            for role, score in scores.items()
            if score > 0
        }
        if not bounded_scores:
            bounded_scores = {"noise": 0.55}

        top_role = min(
            bounded_scores.items(),
            key=lambda item: (-item[1], ROLE_PRIORITY.get(item[0], 99)),
        )[0]
        role_confidence = bounded_scores[top_role]

        return replace(
            line,
            text=text,
            line_index=line_index,
            role=top_role,
            role_confidence=role_confidence,
            role_scores=bounded_scores,
            tags=tuple(sorted(tags)),
        )

    def _line_sort_key(self, line: ExtractedTextLine) -> tuple[int, float, float, str]:
        if line.bbox is None:
            return (line.page_index, 10_000.0 + line.line_index, 10_000.0, line.text)
        x0, y0, _, _ = line.bbox
        return (line.page_index, y0, x0, line.text)

    def _summary_targets(self, normalized: str) -> set[str]:
        matched_targets: set[str] = set()
        has_subtotal = "subtotal" in normalized or "sub total" in normalized
        for keyword, target in SUMMARY_KEYWORDS.items():
            if target == "total" and keyword == "total" and has_subtotal:
                continue
            compact_keyword = keyword.replace(" ", "")
            if keyword in normalized or compact_keyword in normalized.replace(" ", ""):
                matched_targets.add(target)
        return matched_targets

    def _has_summary_neighbor(self, lines: list[ExtractedTextLine], *, line_index: int) -> bool:
        for offset in (-1, 1, 2):
            neighbor_index = line_index + offset
            if neighbor_index < 0 or neighbor_index >= len(lines):
                continue
            neighbor_text = re.sub(r"\s+", " ", lines[neighbor_index].text).strip()
            if self._summary_targets(self._normalize(neighbor_text)):
                return True
        return False

    def _has_storefront_neighbor(self, lines: list[ExtractedTextLine], *, line_index: int) -> bool:
        for offset in (-1, 1, 2, -2):
            neighbor_index = line_index + offset
            if neighbor_index < 0 or neighbor_index >= len(lines):
                continue
            neighbor_text = re.sub(r"\s+", " ", lines[neighbor_index].text).strip()
            if self._is_storefront_domain(
                neighbor_text,
                is_top=neighbor_index < 4,
            ):
                return True
        return False

    def _contains_any(self, text: str, patterns: tuple[str, ...]) -> bool:
        lowered = text.lower().strip()
        compact = lowered.replace(" ", "")
        for pattern in patterns:
            normalized_pattern = pattern.lower().strip()
            if not normalized_pattern:
                continue
            if self._pattern_matches(lowered, normalized_pattern):
                return True
            compact_pattern = normalized_pattern.replace(" ", "")
            if (
                " " in normalized_pattern
                and len(compact_pattern) >= 5
                and compact_pattern in compact
            ):
                return True
        return False

    def _pattern_matches(self, text: str, pattern: str) -> bool:
        if any(character in pattern for character in "@.:/#"):
            return pattern in text
        return re.search(
            rf"(?<![a-z0-9]){re.escape(pattern)}(?![a-z0-9])",
            text,
        ) is not None

    def _is_storefront_domain(self, text: str, *, is_top: bool) -> bool:
        lowered = text.lower().strip()
        if "@" in lowered or not is_top:
            return False
        if any(hint in lowered for hint in NON_STOREFRONT_DOMAIN_HINTS):
            return False
        return re.fullmatch(r"(?:www\.)?[a-z0-9-]+\.[a-z]{2,}(?:\.[a-z]{2,})?", lowered) is not None

    def _normalize(self, text: str) -> str:
        return normalize_text(
            text,
            ocr_replacements=(("rn", "m"), ("vv", "w")),
        )

    def _uppercase_ratio(self, text: str) -> float:
        letters = [character for character in text if character.isalpha()]
        if not letters:
            return 0.0
        uppercase = sum(1 for character in letters if character.isupper())
        return uppercase / len(letters)
