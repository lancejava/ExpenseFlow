from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SystemCategoryDefinition:
    id: str
    label: str
    color_token: str | None = None


SYSTEM_CATEGORIES: tuple[SystemCategoryDefinition, ...] = (
    SystemCategoryDefinition(id="uncategorized", label="Other", color_token="slate"),
    SystemCategoryDefinition(id="shopping", label="Shopping", color_token="blue"),
    SystemCategoryDefinition(id="meals", label="Meals", color_token="amber"),
    SystemCategoryDefinition(id="groceries", label="Groceries", color_token="emerald"),
    SystemCategoryDefinition(id="transport", label="Transport", color_token="cyan"),
    SystemCategoryDefinition(id="utilities", label="Utilities", color_token="indigo"),
    SystemCategoryDefinition(id="rent", label="Rent", color_token="rose"),
    SystemCategoryDefinition(id="office", label="Office", color_token="stone"),
    SystemCategoryDefinition(id="travel", label="Travel", color_token="sky"),
    SystemCategoryDefinition(id="entertainment", label="Entertainment", color_token="violet"),
    SystemCategoryDefinition(id="healthcare", label="Healthcare", color_token="red"),
)

CATEGORY_LABEL_BY_ID = {
    category.id: category.label
    for category in SYSTEM_CATEGORIES
}

OTHER_CATEGORY_LABEL = CATEGORY_LABEL_BY_ID["uncategorized"]
