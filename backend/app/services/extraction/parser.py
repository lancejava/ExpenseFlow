import re
from dataclasses import dataclass
from datetime import date, datetime

from app.services.extraction.line_roles import LineRoleClassifier
from app.services.extraction.merchant_resolver import MerchantNameResolver
from app.services.extraction.types import (
    ExtractedTextLine,
    ParsedAmount,
    ParsedDate,
    ParsedExpenseDraft,
    ParsedFieldCandidate,
    ParsedLineItem,
)
from app.services.text_utils import normalize_text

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

DUE_KEYWORDS = (
    "due",
    "due date",
    "pay by",
    "pay before",
    "payment due",
    "amount due",
    "balance due",
    "minimum payment due",
    "due on receipt",
)

DOCUMENT_DATE_KEYWORDS = (
    "date",
    "invoice date",
    "receipt date",
    "transaction date",
    "statement date",
    "bill date",
    "issued",
    "issue date",
)

PAID_KEYWORDS = (
    "paid",
    "payment received",
    "payment posted",
    "payment processed",
    "thank you for your payment",
    "autopay paid",
)

OVERDUE_KEYWORDS = (
    "past due",
    "overdue",
    "late fee",
)

PAYMENT_PENDING_KEYWORDS = (
    "payment due",
    "amount due",
    "balance due",
    "minimum payment due",
    "pay by",
    "pay before",
    "statement balance",
)

OCR_KEYWORD_REPLACEMENTS = (
    ("rn", "m"),
    ("vv", "w"),
)

DATE_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%m-%d-%Y",
    "%m-%d-%y",
    "%b %d %Y",
    "%B %d %Y",
    "%d %b %Y",
    "%d %B %Y",
)

DATE_PATTERNS = (
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}(?=\d{1,2}:\d{2}(?:\s?[AP]M)?)", re.I),
    re.compile(
        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{2,4}\b",
        re.I,
    ),
    re.compile(
        r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]* \d{2,4}\b",
        re.I,
    ),
)

AMOUNT_PATTERN = re.compile(
    r"(?<![A-Za-z0-9/])[-+]?[$€£]?\s?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}(?!\d)"
)
QUANTITY_PATTERN = re.compile(r"\b(\d+(?:\.\d+)?)\s*[xX]\b")
EXPLICIT_TOTAL_LABEL_PATTERN = re.compile(
    r"^\s*(?:amount|amount paid|payment amount|charged amount|transaction amount)\s*[:=]",
    re.I,
)

FEE_KEYWORDS = (
    "fee",
    "service fee",
    "processing fee",
    "convenience fee",
    "delivery fee",
    "shipping fee",
)

AMOUNT_NOISE_KEYWORDS = (
    "detail",
    "reference",
    "confirmation",
    "approval",
    "authorization",
    "auth code",
    "invoice #",
    "order #",
    "account #",
    "customer id",
    "member id",
    "tracking",
    "receipt #",
    "card",
    "phone",
)

MAIL_CHROME_KEYWORDS = (
    "inbox",
    "to me",
    "via ",
    "no-reply",
    "automated response",
)

FIELD_METADATA_KEYWORDS = (
    "merchant:",
    "merchant name:",
    "vendor:",
    "seller:",
    "payee:",
    "descriptor:",
    "billed as:",
    "name:",
    "card:",
    "expire:",
    "detail:",
)
FUTURE_CHARGE_KEYWORDS = (
    "each month until you cancel",
    "free trial ends",
    "if you cancel before",
    "prices are subject to change",
    "subject to change",
    "until you cancel",
    "you ll pay",
    "you will pay",
    "you'll pay",
    "you will not be charged",
    "starting on",
)


@dataclass(frozen=True)
class AmountCandidate:
    amount_minor: int
    source_line: str
    score: float
    strategy: str


class ExpenseTextParser:
    def __init__(
        self,
        *,
        merchant_resolver: MerchantNameResolver | None = None,
        line_role_classifier: LineRoleClassifier | None = None,
    ) -> None:
        self.merchant_resolver = merchant_resolver or MerchantNameResolver()
        self.line_role_classifier = line_role_classifier or LineRoleClassifier()

    def parse(
        self,
        *,
        raw_text: str,
        original_file_name: str,
        source_type: str,
        text_lines: list[ExtractedTextLine] | None = None,
        user_id: str | None = None,
    ) -> ParsedExpenseDraft:
        classified_lines = self._classified_lines(raw_text=raw_text, text_lines=text_lines)
        lines = [line.text for line in classified_lines]
        keyword_text = self._normalized_keyword_text(raw_text)

        merchant_name = self.merchant_resolver.resolve(
            text_lines=classified_lines,
            fallback_lines=lines,
            original_file_name=original_file_name,
            user_id=user_id,
        )
        document_type = self._classify_document_type(lines, source_type)
        document_date = self._parse_document_date(classified_lines)
        due_date = self._parse_due_date(classified_lines)
        subtotal = self._find_keyword_amount(classified_lines, "subtotal")
        tax = self._find_keyword_amount(classified_lines, "tax")
        tip = self._find_keyword_amount(classified_lines, "tip")
        total = self._find_total(classified_lines, subtotal=subtotal, tax=tax, tip=tip)
        line_items = self._parse_line_items(classified_lines)
        payment_status = self._derive_payment_status(
            document_type=document_type,
            due_date=due_date.value if due_date else None,
            raw_text=keyword_text,
        )

        return ParsedExpenseDraft(
            merchant_name=merchant_name,
            document_type=document_type,
            document_date=document_date,
            due_date=due_date,
            subtotal=subtotal,
            tax=tax,
            tip=tip,
            total=total,
            payment_status=payment_status,
            category_hint=None,
            reimbursement_flag=False,
            tax_related_flag=self._contains_keyword(raw_text, ("vat", "gst", "tax invoice")),
            recurring_bill_flag=self._contains_keyword(
                raw_text,
                ("monthly", "autopay", "recurring", "subscription"),
            ),
            line_items=line_items,
            extracted_lines=classified_lines,
            field_candidates=self._build_field_candidates(
                merchant_name=merchant_name,
                document_date=document_date,
                due_date=due_date,
                subtotal=subtotal,
                tax=tax,
                tip=tip,
                total=total,
            ),
        )

    def _classified_lines(
        self,
        *,
        raw_text: str,
        text_lines: list[ExtractedTextLine] | None,
    ) -> list[ExtractedTextLine]:
        if text_lines:
            base_lines = [
                ExtractedTextLine(
                    text=re.sub(r"\s+", " ", line.text).strip(),
                    page_index=line.page_index,
                    bbox=line.bbox,
                    confidence=line.confidence,
                    source=line.source,
                    line_index=index,
                )
                for index, line in enumerate(text_lines)
                if line.text.strip()
            ]
        else:
            base_lines = [
                ExtractedTextLine(
                    text=re.sub(r"\s+", " ", raw_line).strip(),
                    page_index=0,
                    source="plain_text",
                    line_index=index,
                )
                for index, raw_line in enumerate(raw_text.splitlines())
                if raw_line.strip()
            ]
        return self.line_role_classifier.classify(base_lines)

    def _classify_document_type(self, lines: list[str], source_type: str) -> str | None:
        joined = " ".join(lines)
        if source_type in {"receipt", "invoice", "bill"}:
            return source_type
        if self._contains_keyword(joined, ("invoice", "invoice #", "invoice number")):
            return "invoice"
        if self._contains_keyword(
            joined,
            (
                "amount due",
                "balance due",
                "payment due",
                "minimum payment due",
                "statement",
                "bill",
            ),
        ):
            return "bill"
        if self._contains_keyword(joined, ("receipt", "thank you", "order summary")):
            return "receipt"
        return "other"

    def _parse_document_date(self, lines: list[ExtractedTextLine]) -> ParsedDate | None:
        labelled_date = self._find_labelled_date(
            lines,
            labels=DOCUMENT_DATE_KEYWORDS,
            same_line_confidence=0.94,
            nearby_confidence=0.84,
            excluded_labels=DUE_KEYWORDS,
        )
        if labelled_date is not None:
            return labelled_date

        fallback_dates: list[ParsedDate] = []
        for line in lines:
            if line.role in {"contact", "document_chrome", "noise"}:
                continue
            if self._line_has_keyword(line.text, DUE_KEYWORDS):
                continue
            parsed = self._extract_first_date(line.text)
            if parsed is None:
                continue
            confidence = 0.72 + min(line.role_confidence or 0.0, 0.08)
            fallback_dates.append(
                ParsedDate(value=parsed, source_line=line.text, confidence=min(confidence, 0.84))
            )
        return fallback_dates[0] if fallback_dates else None

    def _parse_due_date(self, lines: list[ExtractedTextLine]) -> ParsedDate | None:
        return self._find_labelled_date(
            lines,
            labels=DUE_KEYWORDS,
            same_line_confidence=0.96,
            nearby_confidence=0.88,
        )

    def _find_keyword_amount(
        self,
        lines: list[ExtractedTextLine],
        target: str,
    ) -> ParsedAmount | None:
        keywords = [key for key, mapped in SUMMARY_KEYWORDS.items() if mapped == target]
        subtotal_keywords = ("subtotal", "sub total")

        for index, line in enumerate(lines):
            if line.role in {"contact", "document_chrome", "noise"}:
                continue
            if self._line_has_future_charge_language(line.text):
                continue
            if target == "total" and self._line_has_keyword(line.text, subtotal_keywords):
                continue
            if (
                not self._line_has_keyword(line.text, keywords)
                and f"summary_{target}" not in line.tags
            ):
                continue

            amount = self._extract_amount_from_line(line.text)
            if amount is not None:
                confidence = 0.93
                if line.role == "summary":
                    confidence += 0.03
                if f"summary_{target}" in line.tags:
                    confidence += 0.02
                return ParsedAmount(
                    amount_minor=amount,
                    source_line=line.text,
                    confidence=min(confidence, 0.98),
                )

            nearby_amount = self._extract_amount_nearby(lines, index=index, target=target)
            if nearby_amount is not None:
                return nearby_amount

        return None

    def _find_total(
        self,
        lines: list[ExtractedTextLine],
        *,
        subtotal: ParsedAmount | None,
        tax: ParsedAmount | None,
        tip: ParsedAmount | None,
    ) -> ParsedAmount | None:
        explicit_amount = self._find_explicit_total_amount(lines)
        if explicit_amount is not None:
            return explicit_amount

        keyword_total = self._find_keyword_amount(lines, "total")
        if keyword_total is not None:
            return keyword_total

        scored_candidate = self._best_amount_candidate(lines)
        if scored_candidate is not None:
            return scored_candidate

        if subtotal or tax or tip:
            combined = sum(
                entry.amount_minor
                for entry in (subtotal, tax, tip)
                if entry is not None
            )
            return ParsedAmount(amount_minor=combined, source_line="derived", confidence=0.5)
        return None

    def _parse_line_items(self, lines: list[ExtractedTextLine]) -> list[ParsedLineItem]:
        ignored_keywords = tuple(SUMMARY_KEYWORDS.keys()) + DUE_KEYWORDS + PAYMENT_PENDING_KEYWORDS
        items: list[ParsedLineItem] = []

        for line in lines:
            if line.role not in {"line_item", "payment_field", None}:
                continue
            if self._line_has_keyword(line.text, ignored_keywords):
                continue
            if self._matches_explicit_total_label(line.text):
                continue
            if self._looks_like_metadata_line(line):
                continue

            amount = self._extract_amount_from_line(line.text)
            if amount is None:
                continue
            if len(re.sub(r"[^A-Za-z]", "", line.text)) < 3:
                continue

            quantity_match = QUANTITY_PATTERN.search(line.text)
            quantity = float(quantity_match.group(1)) if quantity_match else None
            description = AMOUNT_PATTERN.sub("", line.text)
            description = QUANTITY_PATTERN.sub("", description).strip(" -:")
            if not description:
                continue

            items.append(
                ParsedLineItem(
                    description=description[:120],
                    quantity=quantity,
                    unit_price_minor=None,
                    line_total_minor=amount,
                )
            )
            if len(items) >= 12:
                break
        return items

    def _find_explicit_total_amount(self, lines: list[ExtractedTextLine]) -> ParsedAmount | None:
        for line in lines:
            if line.role in {"contact", "document_chrome", "noise"}:
                continue
            if self._line_has_future_charge_language(line.text):
                continue
            if not self._matches_explicit_total_label(line.text):
                continue
            amount = self._extract_amount_from_line(line.text)
            if amount is None:
                continue
            confidence = 0.97
            if line.role == "payment_field":
                confidence += 0.01
            return ParsedAmount(
                amount_minor=amount,
                source_line=line.text,
                confidence=min(confidence, 0.99),
            )
        return None

    def _best_amount_candidate(self, lines: list[ExtractedTextLine]) -> ParsedAmount | None:
        candidates: list[AmountCandidate] = []
        total_lines = max(len(lines), 1)
        amount_line_count = sum(
            1 for line in lines
            if self._extract_amount_from_line(line.text) is not None
        )

        for index, line in enumerate(lines):
            amount = self._extract_amount_from_line(line.text)
            if amount is None:
                continue
            if self._line_has_future_charge_language(line.text):
                continue

            summary_targets = self._summary_targets_in_line(line.text)
            score = 0.24

            if "$" in line.text or "€" in line.text or "£" in line.text:
                score += 0.06
            score += min((index / total_lines) * 0.14, 0.14)
            score += min(line.role_confidence or 0.0, 0.14)

            if self._matches_explicit_total_label(line.text):
                score += 0.48
            if line.role == "summary":
                score += 0.3
            if line.role == "payment_field":
                score += 0.16
            if "summary_total" in line.tags:
                score += 0.38
            if "summary_value" in line.tags:
                score += 0.18
            if (
                "summary_subtotal" in line.tags
                or "summary_tax" in line.tags
                or "summary_tip" in line.tags
            ):
                score -= 0.34
            if "total" in summary_targets:
                score += 0.4
            if summary_targets & {"subtotal", "tax", "tip"}:
                score -= 0.34
            if self._contains_keyword(line.text, FEE_KEYWORDS):
                score -= 0.2
            if self._contains_keyword(line.text, AMOUNT_NOISE_KEYWORDS):
                score -= 0.22
            if self._contains_keyword(line.text, MAIL_CHROME_KEYWORDS):
                score -= 0.35
            if self._looks_like_metadata_line(line):
                score -= 0.2
            if line.role in {"contact", "document_chrome", "noise"}:
                score -= 0.32
            if (
                self._looks_like_embedded_identifier_amount(line.text)
                and "total" not in summary_targets
            ):
                score -= 0.55
            if len(self._normalized_keyword_text(line.text).split()) <= 4:
                score += 0.05
            if self._line_has_total_neighbor(lines, index=index):
                score += 0.24
            if self._is_standalone_amount(line.text):
                score += 0.12
                if amount_line_count == 1:
                    score += 0.22
                if self._line_has_receipt_context_neighbor(lines, index=index):
                    score += 0.18
                if line.bbox is not None:
                    x0, y0, _, _ = line.bbox
                    if y0 <= 260:
                        score += 0.08
                    if x0 >= 320:
                        score += 0.06

            candidates.append(
                AmountCandidate(
                    amount_minor=amount,
                    source_line=line.text,
                    score=score,
                    strategy="scored_amount_candidate",
                )
            )

        if not candidates:
            return None

        best = max(candidates, key=lambda candidate: candidate.score)
        if best.score < 0.5:
            return None

        return ParsedAmount(
            amount_minor=best.amount_minor,
            source_line=best.source_line,
            confidence=max(0.56, min(0.94, best.score)),
        )

    def _derive_payment_status(
        self,
        *,
        document_type: str | None,
        due_date: str | None,
        raw_text: str,
    ) -> str | None:
        if document_type == "receipt":
            return "paid"
        if self._contains_keyword(raw_text, OVERDUE_KEYWORDS):
            return "overdue"
        if self._contains_keyword(raw_text, PAID_KEYWORDS) and not self._contains_keyword(
            raw_text,
            PAYMENT_PENDING_KEYWORDS,
        ):
            return "paid"
        if due_date:
            due_value = date.fromisoformat(due_date)
            days_until_due = (due_value - date.today()).days
            if days_until_due < 0:
                return "overdue"
            if days_until_due <= 7:
                return "due_soon"
            return "pending"
        if document_type in {"bill", "invoice"} or self._contains_keyword(
            raw_text,
            PAYMENT_PENDING_KEYWORDS,
        ):
            return "pending"
        return "paid"

    def _is_standalone_amount(self, text: str) -> bool:
        return re.fullmatch(
            r"\s*[$€£]?\s?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}\s*",
            text,
        ) is not None

    def _line_has_receipt_context_neighbor(
        self,
        lines: list[ExtractedTextLine],
        *,
        index: int,
    ) -> bool:
        receipt_context_keywords = (
            "receipt",
            "transaction receipt",
            "order summary",
            "payment confirmation",
            "card sale",
        )
        for nearby_index in self._nearby_indexes(index, len(lines), max_distance=3):
            nearby_line = lines[nearby_index]
            if self._line_has_keyword(nearby_line.text, receipt_context_keywords):
                return True
        return False

    def _find_labelled_date(
        self,
        lines: list[ExtractedTextLine],
        *,
        labels: tuple[str, ...],
        same_line_confidence: float,
        nearby_confidence: float,
        excluded_labels: tuple[str, ...] = (),
    ) -> ParsedDate | None:
        for index, line in enumerate(lines):
            if line.role in {"document_chrome", "contact", "noise"}:
                continue
            if excluded_labels and self._line_has_keyword(line.text, excluded_labels):
                continue
            if not self._line_has_keyword(line.text, labels):
                continue

            parsed = self._extract_first_date(line.text)
            if parsed is not None:
                confidence = same_line_confidence + min(line.role_confidence or 0.0, 0.02)
                return ParsedDate(
                    value=parsed,
                    source_line=line.text,
                    confidence=min(confidence, 0.99),
                )

            for nearby_index in self._nearby_indexes(index, len(lines)):
                nearby_line = lines[nearby_index]
                if nearby_line.role in {"document_chrome", "contact", "noise"}:
                    continue
                parsed = self._extract_first_date(nearby_line.text)
                if parsed is None:
                    continue
                confidence = nearby_confidence
                if nearby_line.role == "date":
                    confidence += 0.03
                return ParsedDate(
                    value=parsed,
                    source_line=f"{line.text} | {nearby_line.text}",
                    confidence=min(confidence, 0.95),
                )
        return None

    def _extract_amount_nearby(
        self,
        lines: list[ExtractedTextLine],
        *,
        index: int,
        target: str,
    ) -> ParsedAmount | None:
        for nearby_index in self._nearby_indexes(index, len(lines)):
            nearby_line = lines[nearby_index]
            if not self._line_can_supply_amount(nearby_line, target):
                continue

            amount = self._extract_amount_from_line(nearby_line.text)
            if amount is None:
                continue

            confidence = 0.88
            if nearby_line.role == "summary":
                confidence += 0.03
            return ParsedAmount(
                amount_minor=amount,
                source_line=f"{lines[index].text} | {nearby_line.text}",
                confidence=min(confidence, 0.94),
            )
        return None

    def _nearby_indexes(
        self,
        index: int,
        total_lines: int,
        *,
        max_distance: int = 2,
    ) -> list[int]:
        candidates: list[int] = []
        for distance in range(1, max_distance + 1):
            for offset in (distance, -distance):
                nearby_index = index + offset
                if 0 <= nearby_index < total_lines:
                    candidates.append(nearby_index)
        return candidates

    def _summary_targets_in_line(self, line: str) -> set[str]:
        matched_targets: set[str] = set()
        has_subtotal = self._line_has_keyword(line, ("subtotal", "sub total"))

        for keyword, target in SUMMARY_KEYWORDS.items():
            if target == "total" and keyword == "total" and has_subtotal:
                continue
            if self._line_has_keyword(line, (keyword,)):
                matched_targets.add(target)

        return matched_targets

    def _line_can_supply_amount(self, line: ExtractedTextLine, target: str) -> bool:
        if line.role in {"contact", "document_chrome"}:
            return False
        if self._line_has_future_charge_language(line.text):
            return False
        if line.role == "noise" and not self._is_standalone_amount(line.text):
            return False
        matched_targets = self._summary_targets_in_line(line.text)
        return not matched_targets or matched_targets == {target}

    def _matches_explicit_total_label(self, line: str) -> bool:
        return EXPLICIT_TOTAL_LABEL_PATTERN.search(line) is not None

    def _line_has_total_neighbor(self, lines: list[ExtractedTextLine], *, index: int) -> bool:
        for nearby_index in self._nearby_indexes(index, len(lines)):
            nearby_line = lines[nearby_index]
            if self._matches_explicit_total_label(nearby_line.text):
                return True
            if "total" in self._summary_targets_in_line(nearby_line.text):
                return True
            if "summary_total" in nearby_line.tags:
                return True
        return False

    def _looks_like_embedded_identifier_amount(self, line: str) -> bool:
        if "$" in line or "€" in line or "£" in line:
            return False
        return re.search(r"[A-Za-z]\d{5,}\.\d{2}", line) is not None

    def _looks_like_metadata_line(self, line: ExtractedTextLine) -> bool:
        lowered = line.text.lower()
        if line.role in {"metadata", "contact", "document_chrome", "noise"}:
            return True
        return any(keyword in lowered for keyword in FIELD_METADATA_KEYWORDS)

    def _line_has_future_charge_language(self, text: str) -> bool:
        normalized = self._normalized_keyword_text(text)
        return any(keyword in normalized for keyword in FUTURE_CHARGE_KEYWORDS)

    def _build_field_candidates(
        self,
        *,
        merchant_name,
        document_date: ParsedDate | None,
        due_date: ParsedDate | None,
        subtotal: ParsedAmount | None,
        tax: ParsedAmount | None,
        tip: ParsedAmount | None,
        total: ParsedAmount | None,
    ) -> list[ParsedFieldCandidate]:
        candidates: list[ParsedFieldCandidate] = []
        if merchant_name.value:
            candidates.append(
                ParsedFieldCandidate(
                    field_name="merchant_name",
                    value=merchant_name.value,
                    confidence=merchant_name.confidence,
                    strategy=merchant_name.note or "merchant_resolution",
                    source_line=None,
                    line_role=None,
                )
            )

        for field_name, parsed_value in (
            ("document_date", document_date),
            ("due_date", due_date),
        ):
            if parsed_value is None:
                continue
            candidates.append(
                ParsedFieldCandidate(
                    field_name=field_name,
                    value=parsed_value.value,
                    confidence=parsed_value.confidence,
                    strategy=(
                        "labelled_date"
                        if "|" in parsed_value.source_line or ":" in parsed_value.source_line
                        else "date_candidate"
                    ),
                    source_line=parsed_value.source_line,
                    line_role="date",
                )
            )

        for field_name, parsed_value in (
            ("subtotal", subtotal),
            ("tax", tax),
            ("tip", tip),
            ("total", total),
        ):
            if parsed_value is None:
                continue
            candidates.append(
                ParsedFieldCandidate(
                    field_name=field_name,
                    value=str(parsed_value.amount_minor),
                    confidence=parsed_value.confidence,
                    strategy="amount_candidate",
                    source_line=parsed_value.source_line,
                    line_role="summary",
                )
            )
        return candidates

    def _line_has_keyword(self, line: str, keywords: tuple[str, ...] | list[str]) -> bool:
        return self._contains_keyword(line, tuple(keywords))

    def _contains_keyword(self, text: str, keywords: tuple[str, ...]) -> bool:
        normalized_text = self._normalized_keyword_text(text)
        compact_text = normalized_text.replace(" ", "")

        for keyword in keywords:
            normalized_keyword = self._normalized_keyword_text(keyword)
            if not normalized_keyword:
                continue
            compact_keyword = normalized_keyword.replace(" ", "")
            if normalized_keyword in normalized_text or compact_keyword in compact_text:
                return True
        return False

    def _normalized_keyword_text(self, text: str) -> str:
        return normalize_text(text, ocr_replacements=OCR_KEYWORD_REPLACEMENTS)

    def _extract_first_date(self, line: str) -> str | None:
        for pattern in DATE_PATTERNS:
            match = pattern.search(line)
            if match is None:
                continue
            token = match.group(0).replace("Sept", "Sep")
            if re.search(r"\d{1,2}:\d{2}", token):
                token = re.split(r"(?=\d{1,2}:\d{2})", token, maxsplit=1)[0]
            parsed = self._parse_date_token(token)
            if parsed is not None:
                return parsed
        return None

    def _parse_date_token(self, token: str) -> str | None:
        normalized = token.replace(",", "")
        attempts = {token, normalized}
        for candidate in attempts:
            for fmt in DATE_FORMATS:
                try:
                    return datetime.strptime(candidate, fmt).date().isoformat()
                except ValueError:
                    continue
        return None

    def _extract_amount_from_line(self, line: str) -> int | None:
        matches = AMOUNT_PATTERN.findall(line)
        if not matches:
            return None

        raw_value = (
            matches[-1]
            .replace("$", "")
            .replace("€", "")
            .replace("£", "")
            .replace(",", "")
        )
        try:
            return int(round(float(raw_value) * 100))
        except ValueError:
            return None
