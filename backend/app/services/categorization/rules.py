from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from difflib import SequenceMatcher
from typing import Protocol

from app.schemas.merchants import MerchantProfile
from app.services.categorization.catalog import OTHER_CATEGORY_LABEL
from app.services.categorization.knowledge import CATEGORY_LEXICONS, CategoryLexicon
from app.services.text_utils import (
    core_name,
    extract_domain_terms,
    is_generic_domain_term,
    looks_like_generic_field_label,
    merge_unique_casefolded,
    normalize_text,
    tokenize_text,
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


class MerchantProfileRepository(Protocol):
    def save_merchant_profile(
        self,
        *,
        user_id: str,
        profile: MerchantProfile,
    ) -> MerchantProfile: ...

    def get_merchant_profile(self, *, user_id: str, normalized_name: str) -> MerchantProfile: ...

    def list_merchant_profiles(self, *, user_id: str) -> list[MerchantProfile]: ...


@dataclass(frozen=True)
class ProfileMatch:
    similarity: float
    match_type: str


class CategorySuggester:
    def __init__(
        self,
        *,
        repository: MerchantProfileRepository | None = None,
    ) -> None:
        self.repository = repository

    def suggest(
        self,
        merchant_name: str | None,
        *,
        user_id: str | None = None,
        raw_text: str | None = None,
        document_type: str | None = None,
    ) -> str | None:
        if not merchant_name and not raw_text:
            return None
        if document_type == "income":
            return "Income"

        merchant_name = (
            None
            if looks_like_generic_field_label(merchant_name or "")
            else merchant_name
        )
        merchant = self._normalize(merchant_name or "")
        context = self._normalize(" ".join(part for part in (merchant_name, raw_text) if part))
        merchant_tokens = self._tokenize(merchant)
        domain_signals = self._extract_domain_signals(raw_text or "")

        scores = self._score_seed_knowledge(
            merchant=merchant,
            context=context,
            merchant_tokens=merchant_tokens,
            domain_signals=domain_signals,
            document_type=document_type,
        )
        self._merge_scores(
            scores,
            self._score_learned_profiles(
                user_id=user_id,
                merchant=merchant,
                merchant_tokens=merchant_tokens,
                domain_signals=domain_signals,
            ),
        )

        if not scores:
            return OTHER_CATEGORY_LABEL

        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        best_label, best_score = ranked[0]
        runner_up = ranked[1][1] if len(ranked) > 1 else 0.0

        if best_score >= 0.56:
            return best_label
        if best_score >= 0.48 and (best_score - runner_up) >= 0.08:
            return best_label
        return OTHER_CATEGORY_LABEL

    def learn(
        self,
        *,
        user_id: str | None,
        merchant_name: str | None,
        category_label: str | None,
        raw_text: str | None = None,
        observed_aliases: list[str] | None = None,
        repository: MerchantProfileRepository | None = None,
    ) -> None:
        profile_repository = repository or self.repository
        if profile_repository is None or user_id is None or not merchant_name or not category_label:
            return
        if category_label == OTHER_CATEGORY_LABEL:
            return

        normalized_name = self._normalize(merchant_name)
        if looks_like_generic_field_label(merchant_name):
            return
        if len(normalized_name) < 3:
            return

        try:
            existing = profile_repository.get_merchant_profile(
                user_id=user_id,
                normalized_name=normalized_name,
            )
        except LookupError:
            existing = None

        category_counts = dict(existing.category_counts) if existing else {}
        category_counts[category_label] = category_counts.get(category_label, 0) + 1

        aliases = self._merge_unique_casefolded(
            existing.aliases if existing else [],
            [merchant_name.strip(), *(observed_aliases or [])],
        )
        domains = self._merge_unique_casefolded(
            existing.domains if existing else [],
            sorted(self._extract_domain_signals(raw_text or "")),
        )

        profile = MerchantProfile(
            normalized_name=normalized_name,
            canonical_name=(
                merchant_name.strip()
                or (existing.canonical_name if existing else normalized_name)
            ),
            aliases=aliases,
            domains=domains,
            category_counts=category_counts,
            sample_count=(existing.sample_count if existing else 0) + 1,
            last_category_label=category_label,
            last_seen_at=datetime.now(tz=UTC),
        )
        profile_repository.save_merchant_profile(user_id=user_id, profile=profile)

    def _score_learned_profiles(
        self,
        *,
        user_id: str | None,
        merchant: str,
        merchant_tokens: set[str],
        domain_signals: set[str],
    ) -> dict[str, float]:
        if self.repository is None or user_id is None or (not merchant and not domain_signals):
            return {}

        scores: dict[str, float] = {}
        for profile in self.repository.list_merchant_profiles(user_id=user_id):
            match = self._profile_match(
                merchant=merchant,
                merchant_tokens=merchant_tokens,
                domain_signals=domain_signals,
                profile=profile,
            )
            if match.similarity < 0.78:
                continue

            total_samples = sum(profile.category_counts.values()) or 1
            match_bonus = {
                "exact": 0.28,
                "core_exact": 0.22,
                "alias_exact": 0.22,
                "domain": 0.18,
                "phrase": 0.12,
                "fuzzy": 0.0,
            }.get(match.match_type, 0.0)
            base_score = (
                0.26
                + (match.similarity * 0.2)
                + min(profile.sample_count * 0.02, 0.12)
                + match_bonus
            )

            for label, count in profile.category_counts.items():
                support = count / total_samples
                score = base_score + (support * 0.18)
                if label == profile.last_category_label:
                    score += 0.02
                scores[label] = max(scores.get(label, 0.0), min(score, 0.99))

        return scores

    def _profile_match(
        self,
        *,
        merchant: str,
        merchant_tokens: set[str],
        domain_signals: set[str],
        profile: MerchantProfile,
    ) -> ProfileMatch:
        names = [profile.normalized_name]
        names.extend(self._normalize(alias) for alias in profile.aliases if alias.strip())
        names = list(dict.fromkeys(name for name in names if name))
        normalized_domains = {self._normalize(value) for value in profile.domains}

        merchant_core = self._core_name(merchant)
        best = ProfileMatch(similarity=0.0, match_type="fuzzy")

        for candidate in names:
            candidate_core = self._core_name(candidate)
            if merchant and merchant == candidate:
                match_type = "exact" if candidate == profile.normalized_name else "alias_exact"
                return ProfileMatch(similarity=1.0, match_type=match_type)
            if merchant_core and candidate_core and merchant_core == candidate_core:
                best = self._best_match(
                    best,
                    ProfileMatch(similarity=0.96, match_type="core_exact"),
                )
            if merchant and (
                self._contains_phrase(merchant, candidate)
                or self._contains_phrase(candidate, merchant)
            ):
                best = self._best_match(
                    best,
                    ProfileMatch(similarity=0.9, match_type="phrase"),
                )

            ratio = self._match_ratio(merchant, candidate)
            core_ratio = self._match_ratio(merchant_core, candidate_core)
            token_overlap = self._token_overlap(merchant_tokens, self._tokenize(candidate))
            fuzzy_similarity = max(ratio, core_ratio, token_overlap)
            if fuzzy_similarity >= 0.78:
                best = self._best_match(
                    best,
                    ProfileMatch(similarity=fuzzy_similarity, match_type="fuzzy"),
                )

        for domain in domain_signals:
            if domain in normalized_domains:
                best = self._best_match(best, ProfileMatch(similarity=0.93, match_type="domain"))

        return best

    def _score_seed_knowledge(
        self,
        *,
        merchant: str,
        context: str,
        merchant_tokens: set[str],
        domain_signals: set[str],
        document_type: str | None,
    ) -> dict[str, float]:
        scores: dict[str, float] = {}

        for lexicon in CATEGORY_LEXICONS:
            score = self._score_lexicon(
                lexicon,
                merchant=merchant,
                context=context,
                merchant_tokens=merchant_tokens,
                domain_signals=domain_signals,
                document_type=document_type,
            )
            if score > 0:
                scores[lexicon.label] = max(scores.get(lexicon.label, 0.0), score)

        return scores

    def _score_lexicon(
        self,
        lexicon: CategoryLexicon,
        *,
        merchant: str,
        context: str,
        merchant_tokens: set[str],
        domain_signals: set[str],
        document_type: str | None,
    ) -> float:
        score = 0.0

        for alias in lexicon.merchant_aliases:
            normalized_alias = self._normalize(alias)
            if merchant == normalized_alias:
                score = max(score, 0.95)
            elif merchant and self._contains_phrase(merchant, normalized_alias):
                score = max(score, 0.8)
            elif context and self._contains_phrase(context, normalized_alias):
                score = max(score, 0.62)

        merchant_hits = len(merchant_tokens & set(lexicon.merchant_tokens))
        if merchant_hits:
            score = max(score, min(0.42 + (merchant_hits * 0.15), 0.8))

        context_hits = sum(
            1
            for keyword in lexicon.context_keywords
            if self._contains_phrase(context, self._normalize(keyword))
        )
        if context_hits:
            score = max(score, min(0.28 + (context_hits * 0.09), 0.58))

        domain_hits = sum(
            1
            for signal in lexicon.domain_signals
            if self._domain_has_signal(domain_signals, signal)
            or self._contains_phrase(context, self._normalize(signal))
        )
        if domain_hits:
            score = max(score, min(0.46 + (domain_hits * 0.14), 0.82))

        if merchant_hits and context_hits:
            score += 0.08
        if merchant_hits and domain_hits:
            score += 0.06
        if (
            document_type == "bill"
            and lexicon.label == "Utilities"
            and (merchant_hits or context_hits)
        ):
            score += 0.06
        if lexicon.label == "Rent":
            property_management = self._normalize("property management")
            has_property_management = self._contains_phrase(
                context,
                property_management,
            )
            has_resident_context = any(
                self._contains_phrase(context, self._normalize(keyword))
                for keyword in ("resident name", "tenant", "lease", "leasing office")
            )
            has_recurring_payment_context = (
                self._contains_phrase(context, self._normalize("autopay"))
                and self._contains_phrase(context, self._normalize("monthly"))
            )
            if has_property_management and has_resident_context:
                score += 0.18
            if has_property_management and has_recurring_payment_context:
                score += 0.1

        return min(score, 0.94)

    def _best_match(self, current: ProfileMatch, candidate: ProfileMatch) -> ProfileMatch:
        if candidate.similarity > current.similarity:
            return candidate
        return current

    def _merge_scores(self, target: dict[str, float], incoming: dict[str, float]) -> None:
        for label, score in incoming.items():
            target[label] = max(target.get(label, 0.0), score)

    def _extract_domain_signals(self, raw_text: str) -> set[str]:
        return extract_domain_terms(raw_text, normalizer=self._normalize)

    def _domain_has_signal(self, domains: set[str], signal: str) -> bool:
        normalized_signal = self._normalize(signal)
        if is_generic_domain_term(normalized_signal, normalizer=self._normalize):
            return False
        return any(
            normalized_signal in domain or domain in normalized_signal
            for domain in domains
            if not is_generic_domain_term(domain, normalizer=self._normalize)
        )

    def _token_overlap(self, left: set[str], right: set[str]) -> float:
        if not left or not right:
            return 0.0
        overlap = len(left & right)
        return overlap / max(len(left), len(right))

    def _match_ratio(self, left: str, right: str) -> float:
        if not left or not right:
            return 0.0
        return SequenceMatcher(a=left, b=right).ratio()

    def _core_name(self, value: str) -> str:
        return core_name(value, legal_suffix_tokens=LEGAL_SUFFIX_TOKENS)

    def _merge_unique_casefolded(self, current: list[str], incoming: list[str]) -> list[str]:
        return merge_unique_casefolded(current, incoming, normalizer=self._normalize)

    def _contains_phrase(self, haystack: str, needle: str) -> bool:
        if not haystack or not needle:
            return False
        return re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", haystack) is not None

    def _tokenize(self, value: str) -> set[str]:
        return tokenize_text(value)

    def _normalize(self, value: str) -> str:
        return normalize_text(value)
