from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Protocol

from app.schemas.merchants import MerchantProfile
from app.services.extraction.types import ExtractedTextLine, ParsedField
from app.services.text_utils import (
    core_name,
    extract_domain_terms,
    is_generic_domain_term,
    looks_like_generic_field_label,
    normalize_text,
    split_labeled_value,
)

BUSINESS_HINTS = (
    "inc",
    "llc",
    "ltd",
    "corp",
    "co",
    "company",
    "group",
    "holdings",
    "energy",
    "electric",
    "gas",
    "utilities",
    "wireless",
    "internet",
    "pharmacy",
    "medical",
    "hospital",
    "insurance",
    "market",
    "store",
    "shop",
    "cafe",
    "coffee",
    "restaurant",
    "airlines",
    "hotel",
    "foods",
    "bank",
)

LEGAL_SUFFIX_TOKENS = frozenset(
    {
        "co",
        "company",
        "corp",
        "corporation",
        "inc",
        "incorporated",
        "llc",
        "ltd",
        "limited",
        "pllc",
        "lp",
    }
)

STOPWORDS = (
    "receipt",
    "invoice",
    "billing statement",
    "statement",
    "bill",
    "date",
    "due",
    "total",
    "subtotal",
    "tax",
    "tip",
    "description",
    "amount",
    "payment",
    "account",
    "customer",
    "service address",
    "bill to",
    "ship to",
    "page",
    "thank you",
)

ADDRESS_HINTS = (
    "street",
    "st ",
    " road",
    " rd",
    " avenue",
    " ave",
    " blvd",
    " boulevard",
    " suite",
    " ste",
    " apt",
    "po box",
    "floor",
    "fl ",
)

CONTACT_HINTS = (
    "@",
    "www.",
    ".com",
    ".net",
    ".org",
    "phone",
    "call",
    "support",
)

MAIL_CLIENT_HINTS = (
    "inbox",
    "to me",
    "via ",
    "automated response",
    "do not reply",
    "unsubscribe",
    "gmail",
    "outlook",
)

PERSONAL_HINTS = (
    "dear ",
    "resident name",
    "customer name",
    "tenant name",
    "member name",
    "patient name",
    "account holder",
    "bill to",
    "ship to",
    "bank account ending",
)

DETAIL_FIELD_HINTS = (
    "property name",
    "payment made by",
    "payment frequency",
    "authorization date",
)

DESCRIPTION_LABEL_HINTS = (
    "description",
    "transaction description",
    "memo",
)
LEADING_DESCRIPTION_PATTERN = re.compile(
    r"^\s*(?:description|transaction description|memo)\s+(?P<value>.+?)\s*$",
    re.I,
)

DEPARTMENT_HINTS = (
    "health and beauty",
    "grocery",
    "produce",
    "frozen",
    "deli",
    "bakery",
    "pharmacy",
    "electronics",
    "apparel",
    "personal care",
    "home decor",
    "home essentials",
    "beauty",
)

EXPLICIT_MERCHANT_PATTERNS = (
    (
        re.compile(
            r"^\s*(?:invoice|receipt|statement|bill)\s+from\s+(?P<value>.+?)\s*$",
            re.I,
        ),
        "Resolved from the document header merchant.",
        0.995,
    ),
    (
        re.compile(
            r"^\s*(?:merchant|merchant name|vendor|seller|payee|billed as|descriptor)"
            r"\s*[:\-]\s*(?P<value>.+?)\s*$",
            re.I,
        ),
        "Resolved from explicit merchant field.",
        0.99,
    ),
    (
        re.compile(
            r"statement will show\s+(?P<value>.+?)\s+for this transaction",
            re.I,
        ),
        "Resolved from statement descriptor field.",
        0.97,
    ),
)

MERCHANT_FIELD_NOTES = {
    "merchant_context": "Resolved from an explicit biller/company field.",
    "merchant_field": "Resolved from an explicit merchant/provider field.",
}


class MerchantProfileRepository(Protocol):
    def list_merchant_profiles(self, *, user_id: str) -> list[MerchantProfile]: ...


@dataclass(frozen=True)
class MerchantCandidate:
    value: str
    score: float
    note: str
    source: str


class MerchantNameResolver:
    def __init__(
        self,
        *,
        repository: MerchantProfileRepository | None = None,
    ) -> None:
        self.repository = repository

    def resolve(
        self,
        *,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
        original_file_name: str,
        user_id: str | None = None,
    ) -> ParsedField:
        explicit_merchant = self._resolve_explicit_merchant_field(
            text_lines=text_lines,
            fallback_lines=fallback_lines,
        )
        if explicit_merchant is not None:
            return explicit_merchant

        candidate_pool: list[MerchantCandidate] = []
        for source, field in (
            (
                "description",
                self._resolve_description_merchant(
                    text_lines=text_lines,
                    fallback_lines=fallback_lines,
                ),
            ),
            (
                "learned_domain",
                self._resolve_learned_domain_merchant(
                    text_lines=text_lines,
                    fallback_lines=fallback_lines,
                    user_id=user_id,
                ),
            ),
            (
                "domain_aligned",
                self._resolve_domain_aligned_merchant(
                    text_lines=text_lines,
                    fallback_lines=fallback_lines,
                ),
            ),
            (
                "learned_profile",
                self._resolve_learned_merchant(
                    text_lines=text_lines,
                    fallback_lines=fallback_lines,
                    user_id=user_id,
                ),
            ),
        ):
            candidate = self._candidate_from_field(field, source=source)
            if candidate is not None:
                candidate_pool.append(candidate)

        candidate_pool.extend(self._collect_candidates(text_lines))

        resolved_candidate = self._aggregate_candidates(candidate_pool)
        if resolved_candidate is not None:
            confidence = max(0.55, min(0.99, resolved_candidate.score + 0.02))
            return ParsedField(
                value=resolved_candidate.value,
                confidence=confidence,
                note=resolved_candidate.note,
            )

        fallback = self._fallback_from_lines(fallback_lines)
        if fallback is not None:
            return fallback

        base_name = original_file_name.rsplit(".", maxsplit=1)[0]
        fallback_name = base_name.replace("-", " ").replace("_", " ").strip()
        return ParsedField(
            value=fallback_name or None,
            confidence=0.45,
            note="Fallback from file name.",
        )

    def _resolve_explicit_merchant_field(
        self,
        *,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
    ) -> ParsedField | None:
        for line in self._ordered_lines(text_lines):
            if not self._line_has_any_tags(line, ("merchant_field", "merchant_context")):
                continue
            _, value_text = split_labeled_value(line.text)
            candidate = self._clean_merchant_value(value_text or line.text)
            if candidate is None:
                continue
            note = next(
                (
                    MERCHANT_FIELD_NOTES[tag]
                    for tag in ("merchant_context", "merchant_field")
                    if tag in line.tags
                ),
                "Resolved from an explicit merchant/provider field.",
            )
            confidence = 0.995 if "merchant_context" in line.tags else 0.99
            return ParsedField(value=candidate, confidence=confidence, note=note)

        candidate_lines = [line.text for line in self._ordered_lines(text_lines)]
        candidate_lines.extend(fallback_lines)

        seen: set[str] = set()
        for line in candidate_lines[:40]:
            key = self._normalized_keyword_text(line)
            if not line.strip() or key in seen:
                continue
            seen.add(key)

            for pattern, note, confidence in EXPLICIT_MERCHANT_PATTERNS:
                match = pattern.search(line)
                if match is None:
                    continue
                candidate = self._clean_merchant_value(match.group("value"))
                if candidate is None:
                    continue
                return ParsedField(value=candidate, confidence=confidence, note=note)
        return None

    def _resolve_learned_merchant(
        self,
        *,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
        user_id: str | None,
    ) -> ParsedField | None:
        if self.repository is None or user_id is None:
            return None

        profiles = self.repository.list_merchant_profiles(user_id=user_id)
        if not profiles:
            return None

        candidate_lines = self._profile_candidate_lines(text_lines, fallback_lines)

        best_candidate: MerchantCandidate | None = None
        for profile in profiles:
            for candidate_line in candidate_lines:
                line_text = candidate_line.text
                cleaned_line = self._clean_merchant_value(line_text)
                if cleaned_line is None:
                    continue
                similarity = self._profile_similarity(profile, candidate_text=cleaned_line)
                if similarity < 0.9:
                    continue
                base_score = 0.88 + min((similarity - 0.9) * 0.6, 0.08)
                if candidate_line.role == "merchant":
                    base_score += 0.04
                if (
                    "merchant_value" in candidate_line.tags
                    or "descriptor_field" in candidate_line.tags
                ):
                    base_score += 0.03
                candidate = MerchantCandidate(
                    value=profile.canonical_name,
                    score=min(base_score + min(profile.sample_count * 0.01, 0.05), 0.99),
                    note="Resolved from a previously reviewed merchant profile.",
                    source="learned_profile",
                )
                best_candidate = self._best_candidate(best_candidate, candidate)

        if best_candidate is None:
            return None

        return ParsedField(
            value=best_candidate.value,
            confidence=max(0.8, min(best_candidate.score, 0.99)),
            note=best_candidate.note,
        )

    def _resolve_learned_domain_merchant(
        self,
        *,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
        user_id: str | None,
    ) -> ParsedField | None:
        if self.repository is None or user_id is None:
            return None

        profiles = self.repository.list_merchant_profiles(user_id=user_id)
        if not profiles:
            return None

        document_text = "\n".join(
            self._normalized_keyword_text(line.text)
            for line in self._ordered_lines(text_lines)
            if line.text.strip()
        )
        if not document_text:
            document_text = "\n".join(
                self._normalized_keyword_text(line)
                for line in fallback_lines
            )

        best_candidate: MerchantCandidate | None = None
        for profile in profiles:
            domain_score = self._profile_domain_score(profile, document_text=document_text)
            if domain_score < 0.92:
                continue
            candidate = MerchantCandidate(
                value=profile.canonical_name,
                score=min(0.99, domain_score + min(profile.sample_count * 0.01, 0.04)),
                note="Resolved from a previously reviewed merchant domain.",
                source="learned_domain",
            )
            best_candidate = self._best_candidate(best_candidate, candidate)

        if best_candidate is None:
            return None

        return ParsedField(
            value=best_candidate.value,
            confidence=max(0.88, min(best_candidate.score, 0.99)),
            note=best_candidate.note,
        )

    def _resolve_description_merchant(
        self,
        *,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
    ) -> ParsedField | None:
        ordered_lines = self._ordered_lines(text_lines)
        candidate_lines = ordered_lines or [
            ExtractedTextLine(text=line, page_index=0, line_index=index)
            for index, line in enumerate(fallback_lines[:20])
            if line.strip()
        ]

        for line in candidate_lines:
            label_text, value_text = split_labeled_value(line.text)
            description_value = None
            if label_text is not None and value_text is not None:
                normalized_label = self._normalized_keyword_text(label_text)
                if any(
                    self._contains_phrase(normalized_label, hint)
                    for hint in DESCRIPTION_LABEL_HINTS
                ):
                    description_value = value_text
            if description_value is None:
                match = LEADING_DESCRIPTION_PATTERN.match(line.text)
                if match is not None:
                    description_value = match.group("value")
            if description_value is None:
                continue
            candidate = self._merchant_from_description(description_value)
            if candidate is None:
                continue
            return ParsedField(
                value=candidate,
                confidence=0.93,
                note="Resolved from transaction description field.",
            )
        return None

    def _resolve_domain_aligned_merchant(
        self,
        *,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
    ) -> ParsedField | None:
        domain_labels = self._extract_domain_labels(
            text_lines=text_lines,
            fallback_lines=fallback_lines,
        )
        if not domain_labels:
            return None

        best_candidate: MerchantCandidate | None = None
        for rank, line in enumerate(self._domain_candidate_lines(text_lines, fallback_lines)[:16]):
            cleaned = self._clean_merchant_value(line.text)
            if cleaned is None:
                continue
            overlap = self._domain_overlap_score(cleaned, domain_labels=domain_labels)
            if overlap <= 0:
                continue

            score = 0.74 + overlap
            if line.role == "merchant":
                score += 0.08
            if line.role == "header":
                score += 0.03
            score += max(0.0, 0.06 - (rank * 0.01))
            score += min(line.role_confidence or 0.0, 0.04)
            best_candidate = self._best_candidate(
                best_candidate,
                MerchantCandidate(
                    value=cleaned,
                    score=min(score, 0.97),
                    note="Resolved from domain-aligned document signals.",
                    source="domain_aligned",
                ),
            )

        if best_candidate is None:
            return None

        return ParsedField(
            value=best_candidate.value,
            confidence=max(0.8, min(best_candidate.score, 0.97)),
            note=best_candidate.note,
        )

    def _collect_candidates(self, text_lines: list[ExtractedTextLine]) -> list[MerchantCandidate]:
        if not text_lines:
            return []

        ordered_lines = self._ordered_lines(text_lines)
        primary_lines = [
            line
            for line in ordered_lines
            if line.role not in {"summary", "date", "contact", "document_chrome", "noise"}
            and not self._line_has_any_tags(
                line,
                (
                    "recipient_field",
                    "greeting",
                    "section_header",
                    "metadata_field",
                    "storefront_domain",
                ),
            )
        ][:12]
        candidates: list[MerchantCandidate] = []

        for index, line in enumerate(primary_lines):
            cleaned = self._clean_merchant_value(line.text)
            if not cleaned:
                continue
            score = self._score_text(cleaned, line=line, rank=index)
            if score > 0:
                candidates.append(
                    MerchantCandidate(
                        value=cleaned,
                        score=score,
                        note="Resolved from document line-role classification.",
                        source="line_role",
                    )
                )

        for index in range(min(len(primary_lines) - 1, 4)):
            current = self._clean_merchant_value(primary_lines[index].text)
            next_line = self._clean_merchant_value(primary_lines[index + 1].text)
            if not current or not next_line:
                continue
            if self._looks_like_detail_line(current) or self._looks_like_detail_line(next_line):
                continue
            if primary_lines[index].role not in {"merchant", "header", "payment_field"}:
                continue
            if primary_lines[index + 1].role not in {"merchant", "header"}:
                continue
            combined = self._clean_text(f"{current} {next_line}")
            if not combined or len(combined) > 48:
                continue
            score = self._score_text(combined, line=primary_lines[index], rank=index) + 0.06
            if score > 0.58:
                candidates.append(
                    MerchantCandidate(
                        value=combined,
                        score=score,
                        note="Resolved from adjacent merchant/header lines.",
                        source="adjacent_header",
                    )
                )

        return candidates

    def _ordered_lines(self, text_lines: list[ExtractedTextLine]) -> list[ExtractedTextLine]:
        return sorted(
            [line for line in text_lines if line.page_index == 0 and line.text.strip()],
            key=self._line_sort_key,
        )

    def _line_sort_key(self, line: ExtractedTextLine) -> tuple[float, float]:
        if line.bbox is None:
            return (float(line.line_index), 10_000.0)
        x0, y0, _, _ = line.bbox
        return (y0, x0)

    def _score_text(self, text: str, *, line: ExtractedTextLine, rank: int) -> float:
        lowered = text.lower()
        alpha_count = sum(character.isalpha() for character in text)
        digit_count = sum(character.isdigit() for character in text)
        token_count = len(text.split())

        if alpha_count < 3:
            return -1

        score = 0.36
        score += max(0.0, 0.18 - (rank * 0.025))
        score += min((line.confidence or 0.75) * 0.12, 0.12)
        score += min(line.role_confidence or 0.0, 0.18)

        if line.role == "merchant":
            score += 0.25
        elif line.role == "payment_field":
            score += 0.14
        elif line.role == "header":
            score += 0.08
        elif line.role in {"metadata", "contact", "document_chrome"}:
            score -= 0.34

        if "merchant_value" in line.tags or "descriptor_field" in line.tags:
            score += 0.18
        if "merchant_context" in line.tags:
            score += 0.26
        if any(f" {hint} " in f" {lowered} " for hint in BUSINESS_HINTS):
            score += 0.16
        if digit_count == 0:
            score += 0.05
        if token_count <= 5:
            score += 0.05
        if line.bbox is not None and line.bbox[1] <= 150:
            score += 0.08

        if self._looks_like_detail_line(text):
            score -= 0.42
        if looks_like_generic_field_label(text):
            score -= 0.5
        if any(token in lowered for token in DEPARTMENT_HINTS):
            score -= 0.28
        if any(token in lowered for token in ADDRESS_HINTS):
            score -= 0.24
        if any(token in lowered for token in CONTACT_HINTS):
            score -= 0.18
        if any(token in lowered for token in MAIL_CLIENT_HINTS):
            score -= 0.38
        if self._line_has_any_tags(
            line,
            ("recipient_field", "greeting", "section_header", "metadata_field"),
        ):
            score -= 0.45
        if digit_count > 4:
            score -= 0.18
        if len(text) > 44:
            score -= 0.08

        return score

    def _looks_like_detail_line(self, text: str) -> bool:
        lowered = text.lower()
        if any(token in lowered for token in STOPWORDS):
            return True
        if any(token in lowered for token in PERSONAL_HINTS):
            return True
        if any(token in lowered for token in DETAIL_FIELD_HINTS):
            return True
        if re.search(r"\b\d{5}(?:-\d{4})?\b", text):
            return True
        if any(token in lowered for token in MAIL_CLIENT_HINTS):
            return True
        if re.search(r"\b\d{1,4}\s+\w+", text) and any(
            token in lowered for token in ADDRESS_HINTS
        ):
            return True
        return False

    def _fallback_from_lines(self, lines: list[str]) -> ParsedField | None:
        for rank, line in enumerate(lines[:8]):
            cleaned = self._clean_merchant_value(line)
            if not cleaned or self._looks_like_detail_line(cleaned):
                continue
            if sum(character.isdigit() for character in cleaned) > 4:
                continue
            score = 0.6 + max(0.0, 0.18 - (rank * 0.03))
            return ParsedField(
                value=cleaned,
                confidence=min(score, 0.85),
                note="Resolved from header text fallback.",
            )
        return None

    def _profile_candidate_lines(
        self,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
    ) -> list[ExtractedTextLine]:
        ordered_lines = self._ordered_lines(text_lines)
        candidates = [
            line
            for line in ordered_lines
            if line.role in {"merchant", "header", "payment_field", None}
            and line.role not in {"document_chrome", "contact", "noise"}
            and not self._line_has_any_tags(
                line,
                (
                    "recipient_field",
                    "greeting",
                    "section_header",
                    "metadata_field",
                    "storefront_domain",
                ),
            )
        ][:16]
        if candidates:
            return candidates
        return [
            ExtractedTextLine(text=line, page_index=0, line_index=index)
            for index, line in enumerate(fallback_lines[:12])
            if line.strip()
        ]

    def _domain_candidate_lines(
        self,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
    ) -> list[ExtractedTextLine]:
        ordered_lines = self._ordered_lines(text_lines)
        candidates = [
            line
            for line in ordered_lines
            if line.role not in {"contact", "document_chrome", "date", "summary"}
            and not self._line_has_any_tags(
                line,
                ("recipient_field", "greeting", "section_header"),
            )
        ]
        if candidates:
            return candidates
        return [
            ExtractedTextLine(text=line, page_index=0, line_index=index)
            for index, line in enumerate(fallback_lines[:16])
            if line.strip()
        ]

    def _profile_domain_score(
        self,
        profile: MerchantProfile,
        *,
        document_text: str,
    ) -> float:
        for domain in profile.domains:
            normalized_domain = self._normalized_keyword_text(domain)
            if is_generic_domain_term(normalized_domain, normalizer=self._normalize_name):
                continue
            if normalized_domain and normalized_domain in document_text:
                return 0.96
        return 0.0

    def _extract_domain_labels(
        self,
        *,
        text_lines: list[ExtractedTextLine],
        fallback_lines: list[str],
    ) -> set[str]:
        candidate_lines = [line.text for line in self._ordered_lines(text_lines)]
        candidate_lines.extend(fallback_lines)
        return extract_domain_terms(
            "\n".join(candidate_lines),
            normalizer=self._normalize_name,
            min_token_length=3,
        )

    def _domain_overlap_score(self, candidate_text: str, *, domain_labels: set[str]) -> float:
        candidate_tokens = [
            token
            for token in self._normalize_name(candidate_text).split()
            if len(token) >= 4 and token not in LEGAL_SUFFIX_TOKENS
        ]
        if not candidate_tokens:
            return 0.0

        matches = 0
        for token in candidate_tokens:
            if any(token in label or label in token for label in domain_labels):
                matches += 1
        if not matches:
            return 0.0
        return min((matches / len(candidate_tokens)) * 0.12, 0.12)

    def _profile_similarity(self, profile: MerchantProfile, *, candidate_text: str) -> float:
        normalized_candidate = self._normalize_name(candidate_text)
        candidate_core = self._core_name(normalized_candidate)
        names = [profile.normalized_name, *profile.aliases, profile.canonical_name]
        best = 0.0
        for name in names:
            normalized_name = self._normalize_name(name)
            name_core = self._core_name(normalized_name)
            if normalized_candidate == normalized_name:
                return 1.0
            if candidate_core and name_core and candidate_core == name_core:
                best = max(best, 0.98)
            if normalized_candidate and normalized_name:
                best = max(
                    best,
                    SequenceMatcher(
                        None,
                        normalized_candidate,
                        normalized_name,
                    ).ratio(),
                )
            if candidate_core and name_core:
                best = max(best, SequenceMatcher(None, candidate_core, name_core).ratio())
            if self._contains_phrase(normalized_candidate, normalized_name):
                best = max(best, 0.94)
        return best

    def _clean_merchant_value(self, text: str) -> str | None:
        cleaned = self._clean_text(text)
        if not cleaned:
            return None
        if looks_like_generic_field_label(cleaned):
            return None
        _, labeled_value = split_labeled_value(cleaned)
        if labeled_value:
            cleaned = self._clean_text(labeled_value)
        if looks_like_generic_field_label(cleaned):
            return None
        for pattern, _, _ in EXPLICIT_MERCHANT_PATTERNS:
            match = pattern.search(cleaned)
            if match is not None:
                cleaned = self._clean_text(match.group("value"))
        if looks_like_generic_field_label(cleaned):
            return None
        if cleaned.lower().startswith("statement will show "):
            cleaned = re.sub(
                r"(?i)^statement will show\s+(.+?)\s+for this transaction$",
                r"\1",
                cleaned,
            )
        if self._looks_like_detail_line(cleaned):
            return None
        if any(token in cleaned.lower() for token in MAIL_CLIENT_HINTS):
            return None
        return cleaned or None

    def _clean_text(self, text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text).strip(" -:|")
        return cleaned

    def _merchant_from_description(self, value: str) -> str | None:
        candidate = self._clean_text(value)
        if not candidate:
            return None

        candidate = re.sub(
            r"(?i)\s*[-|]\s*(?:order|invoice|receipt|transaction|txn|ref(?:erence)?)\b.*$",
            "",
            candidate,
        )
        candidate = re.sub(
            r"(?i)\b(?:order|invoice|receipt|transaction|txn|ref(?:erence)?)\b\s*[#:.-]*\s*[A-Z0-9-]+.*$",
            "",
            candidate,
        )
        candidate = self._clean_text(candidate)
        if not candidate:
            return None
        if self._looks_like_detail_line(candidate):
            return None
        if sum(character.isalpha() for character in candidate) < 3:
            return None
        return candidate

    def _normalized_keyword_text(self, text: str) -> str:
        return normalize_text(
            text,
            ocr_replacements=(("rn", "m"), ("vv", "w")),
        )

    def _normalize_name(self, text: str) -> str:
        return self._normalized_keyword_text(text).strip()

    def _core_name(self, text: str) -> str:
        return core_name(
            self._normalize_name(text),
            legal_suffix_tokens=LEGAL_SUFFIX_TOKENS,
        )

    def _contains_phrase(self, text: str, phrase: str) -> bool:
        if not text or not phrase:
            return False
        return phrase in text or phrase.replace(" ", "") in text.replace(" ", "")

    def _best_candidate(
        self,
        current: MerchantCandidate | None,
        candidate: MerchantCandidate,
    ) -> MerchantCandidate:
        if current is None or candidate.score > current.score:
            return candidate
        return current

    def _candidate_from_field(
        self,
        field: ParsedField | None,
        *,
        source: str,
    ) -> MerchantCandidate | None:
        if field is None or not field.value:
            return None
        return MerchantCandidate(
            value=field.value,
            score=field.confidence,
            note=field.note or "Resolved from merchant evidence.",
            source=source,
        )

    def _aggregate_candidates(
        self,
        candidates: list[MerchantCandidate],
    ) -> MerchantCandidate | None:
        if not candidates:
            return None

        groups: list[dict[str, object]] = []
        for candidate in candidates:
            normalized = self._normalize_name(candidate.value)
            if not normalized:
                continue
            core = self._core_name(candidate.value)
            slug = self._merchant_slug(candidate.value)

            matched_group = None
            for group in groups:
                if self._candidate_matches_group(
                    normalized=normalized,
                    core=core,
                    slug=slug,
                    group=group,
                ):
                    matched_group = group
                    break

            if matched_group is None:
                groups.append(
                    {
                        "value": candidate.value,
                        "normalized": normalized,
                        "core": core,
                        "slug": slug,
                        "best_score": candidate.score,
                        "best_note": candidate.note,
                        "best_source": candidate.source,
                        "sources": {candidate.source},
                        "values": [candidate.value],
                    }
                )
                continue

            matched_group["sources"].add(candidate.source)
            matched_group["values"].append(candidate.value)
            if candidate.score > matched_group["best_score"]:
                matched_group["best_score"] = candidate.score
                matched_group["best_note"] = candidate.note
                matched_group["best_source"] = candidate.source
            matched_group["value"] = self._preferred_display_value(
                current_value=matched_group["value"],
                candidate_value=candidate.value,
                best_source=matched_group["best_source"],
                candidate_source=candidate.source,
            )

        best_candidate: MerchantCandidate | None = None
        for group in groups:
            sources = group["sources"]
            combined_score = float(group["best_score"])
            combined_score += min((len(sources) - 1) * 0.06, 0.18)
            if "description" in sources and "domain_aligned" in sources:
                combined_score += 0.08
            if "description" in sources and "line_role" in sources:
                combined_score += 0.05
            if "learned_domain" in sources and (
                "description" in sources or "domain_aligned" in sources
            ):
                combined_score += 0.04
            if sources == {"learned_profile"}:
                combined_score -= 0.06

            candidate = MerchantCandidate(
                value=group["value"],
                score=min(combined_score, 0.99),
                note=(
                    "Resolved from corroborated document merchant signals."
                    if len(sources) > 1
                    else str(group["best_note"])
                ),
                source=str(group["best_source"]),
            )
            best_candidate = self._best_candidate(best_candidate, candidate)

        return best_candidate

    def _candidate_matches_group(
        self,
        *,
        normalized: str,
        core: str,
        slug: str,
        group: dict[str, object],
    ) -> bool:
        group_normalized = str(group["normalized"])
        group_core = str(group["core"])
        group_slug = str(group["slug"])

        if normalized == group_normalized:
            return True
        if core and group_core and core == group_core:
            return True
        if slug and group_slug and slug == group_slug:
            return True
        if slug and group_slug and (
            slug in group_slug or group_slug in slug
        ) and min(len(slug), len(group_slug)) >= 6:
            return True
        if self._contains_phrase(normalized, group_normalized) or self._contains_phrase(
            group_normalized,
            normalized,
        ):
            return True
        return max(
            SequenceMatcher(None, normalized, group_normalized).ratio(),
            SequenceMatcher(None, core or normalized, group_core or group_normalized).ratio(),
            SequenceMatcher(None, slug or normalized, group_slug or group_normalized).ratio(),
        ) >= 0.9

    def _preferred_display_value(
        self,
        *,
        current_value: str,
        candidate_value: str,
        best_source: str,
        candidate_source: str,
    ) -> str:
        source_priority = {
            "description": 5,
            "merchant_field": 5,
            "learned_domain": 4,
            "domain_aligned": 3,
            "line_role": 2,
            "adjacent_header": 1,
            "learned_profile": 0,
        }
        if (
            self._looks_like_domain_name(current_value)
            and not self._looks_like_domain_name(candidate_value)
        ):
            return candidate_value
        if source_priority.get(candidate_source, 0) > source_priority.get(best_source, 0):
            return candidate_value
        if (
            len(candidate_value) > len(current_value)
            and not self._looks_like_domain_name(candidate_value)
        ):
            return candidate_value
        return current_value

    def _merchant_slug(self, value: str) -> str:
        tokens = [
            token
            for token in self._normalize_name(value).split()
            if token not in LEGAL_SUFFIX_TOKENS and token not in {"com", "net", "org", "www"}
        ]
        return "".join(tokens)

    def _looks_like_domain_name(self, value: str) -> bool:
        return re.fullmatch(
            r"(?:www\.)?[a-z0-9-]+\.[a-z]{2,}(?:\.[a-z]{2,})?",
            value.strip().lower(),
        ) is not None

    def _line_has_any_tags(self, line: ExtractedTextLine, tags: tuple[str, ...]) -> bool:
        return any(tag in line.tags for tag in tags)
