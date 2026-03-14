from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user, get_expense_service
from app.repositories.base import UserIdentity
from app.schemas.expenses import ExpenseRecord
from app.services.expense_service import ExpenseService

router = APIRouter()


@router.get("", response_model=list[ExpenseRecord])
def list_expenses(
    expense_service: ExpenseService = Depends(get_expense_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> list[ExpenseRecord]:
    return expense_service.list_expenses(user_id=current_user.id)
