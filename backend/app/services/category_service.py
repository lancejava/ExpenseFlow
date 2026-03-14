from app.schemas.categories import CategoryRecord
from app.services.categorization.catalog import SYSTEM_CATEGORIES


class CategoryService:
    def list_categories(self) -> list[CategoryRecord]:
        return [
            CategoryRecord(
                id=category.id,
                label=category.label,
                color_token=category.color_token,
                is_system=True,
                is_active=True,
            )
            for category in SYSTEM_CATEGORIES
        ]
