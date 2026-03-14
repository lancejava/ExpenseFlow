from fastapi import APIRouter, Depends

from app.api.dependencies import get_category_service
from app.schemas.categories import CategoryRecord
from app.services.category_service import CategoryService

router = APIRouter()


@router.get("", response_model=list[CategoryRecord])
def list_categories(
    category_service: CategoryService = Depends(get_category_service)
) -> list[CategoryRecord]:
    return category_service.list_categories()
