from datetime import datetime

from pydantic import Field

from app.schemas.common import StrictModel


class MerchantProfile(StrictModel):
    normalized_name: str
    canonical_name: str
    aliases: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    category_counts: dict[str, int] = Field(default_factory=dict)
    sample_count: int = 0
    last_category_label: str | None = None
    last_seen_at: datetime | None = None
