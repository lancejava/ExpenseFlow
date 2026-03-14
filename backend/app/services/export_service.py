from uuid import uuid4

from app.repositories.base import AppRepository
from app.repositories.sql import utcnow
from app.schemas.exports import ExportJob, ExportRequest
from app.services.export.workbook import ExportWorkbookBuilder
from app.storage.base import StorageService


class ExportService:
    def __init__(
        self,
        *,
        repository: AppRepository,
        storage_service: StorageService,
        workbook_builder: ExportWorkbookBuilder
    ) -> None:
        self.repository = repository
        self.storage_service = storage_service
        self.workbook_builder = workbook_builder

    def create_export(self, *, user_id: str, request: ExportRequest) -> ExportJob:
        expenses = self.repository.list_expenses(user_id=user_id)
        filtered_expenses = self._filter_expenses(expenses, request)
        workbook_bytes, row_count = self.workbook_builder.build_workbook(filtered_expenses)
        now = utcnow()
        export_id = str(uuid4())
        file_name = f"expense-export-{request.export_type}-{now.date().isoformat()}.xlsx"
        stored_object = self.storage_service.save_export(
            user_id=user_id,
            export_id=export_id,
            file_name=file_name,
            content=workbook_bytes,
        )
        export_job = ExportJob(
            id=export_id,
            status="completed",
            format=request.format,
            export_type=request.export_type,
            requested_at=now,
            completed_at=now,
            download_url=f"/exports/{export_id}/download",
            file_name=file_name,
            row_count=row_count
        )
        self.repository.save_export(
            user_id=user_id,
            export_job=export_job,
            storage_key=stored_object.storage_key,
        )
        return export_job

    def list_exports(self, *, user_id: str) -> list[ExportJob]:
        return self.repository.list_exports(user_id=user_id)

    def get_export(self, *, user_id: str, export_id: str) -> ExportJob:
        return self.repository.get_export(user_id=user_id, export_id=export_id)

    def resolve_export_path(self, *, user_id: str, export_id: str) -> str:
        storage_key = self.repository.get_export_storage_key(user_id=user_id, export_id=export_id)
        return str(self.storage_service.resolve_path(storage_key))

    def _filter_expenses(self, expenses: list, request: ExportRequest) -> list:
        if request.filters is None:
            return expenses

        filtered = expenses
        if request.filters.category_label:
            filtered = [
                expense for expense in filtered
                if expense.category_label == request.filters.category_label
            ]
        if request.filters.date_from:
            filtered = [
                expense for expense in filtered
                if expense.document_date and expense.document_date >= request.filters.date_from
            ]
        if request.filters.date_to:
            filtered = [
                expense for expense in filtered
                if expense.document_date and expense.document_date <= request.filters.date_to
            ]
        if request.filters.payment_status:
            filtered = [
                expense for expense in filtered
                if expense.payment_status == request.filters.payment_status
            ]
        if request.filters.reimbursement_flag is not None:
            filtered = [
                expense for expense in filtered
                if expense.reimbursement_flag == request.filters.reimbursement_flag
            ]
        if request.filters.tax_related_flag is not None:
            filtered = [
                expense for expense in filtered
                if expense.tax_related_flag == request.filters.tax_related_flag
            ]
        return filtered
