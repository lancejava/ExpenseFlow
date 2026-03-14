from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MoneyValue(StrictModel):
    amount_minor: int = Field(description="Integer amount in the minor unit for the currency.")
    currency_code: str = Field(min_length=3, max_length=3)


class FieldConfidence(StrictModel):
    field_name: str
    confidence_score: float = Field(ge=0.0, le=1.0)
    confidence_level: str
    source: str
    note: str | None = None
