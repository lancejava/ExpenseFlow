from dataclasses import dataclass, field


@dataclass(frozen=True)
class ExtractedTextLine:
    text: str
    page_index: int = 0
    bbox: tuple[float, float, float, float] | None = None
    confidence: float | None = None
    source: str = "ocr"
    line_index: int = 0
    role: str | None = None
    role_confidence: float | None = None
    role_scores: dict[str, float] = field(default_factory=dict)
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExtractedText:
    raw_text: str
    raw_ocr_output: str
    extraction_method: str
    page_count: int | None = None
    text_lines: list[ExtractedTextLine] = field(default_factory=list)


@dataclass(frozen=True)
class ParsedAmount:
    amount_minor: int
    source_line: str
    confidence: float


@dataclass(frozen=True)
class ParsedDate:
    value: str
    source_line: str
    confidence: float


@dataclass(frozen=True)
class ParsedField:
    value: str | None
    confidence: float
    note: str | None = None


@dataclass(frozen=True)
class ParsedLineItem:
    description: str
    quantity: float | None = None
    unit_price_minor: int | None = None
    line_total_minor: int | None = None


@dataclass(frozen=True)
class ParsedFieldCandidate:
    field_name: str
    value: str
    confidence: float
    strategy: str
    source_line: str | None = None
    line_role: str | None = None


@dataclass(frozen=True)
class ParsedExpenseDraft:
    merchant_name: ParsedField
    document_type: str | None
    document_date: ParsedDate | None
    due_date: ParsedDate | None
    subtotal: ParsedAmount | None
    tax: ParsedAmount | None
    tip: ParsedAmount | None
    total: ParsedAmount | None
    payment_status: str | None
    category_hint: str | None
    reimbursement_flag: bool = False
    tax_related_flag: bool = False
    recurring_bill_flag: bool = False
    line_items: list[ParsedLineItem] = field(default_factory=list)
    extracted_lines: list[ExtractedTextLine] = field(default_factory=list)
    field_candidates: list[ParsedFieldCandidate] = field(default_factory=list)
