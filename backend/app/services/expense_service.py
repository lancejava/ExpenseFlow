from app.repositories.base import AppRepository
from app.schemas.expenses import ExpenseRecord


class ExpenseService:
    def __init__(self, *, repository: AppRepository) -> None:
        self.repository = repository

    def list_expenses(self, *, user_id: str) -> list[ExpenseRecord]:
        return self.repository.list_expenses(user_id=user_id)
