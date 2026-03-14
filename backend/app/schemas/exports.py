from datetime import datetime
from typing import Literal

from app.schemas.common import StrictModel
from app.schemas.documents import PaymentStatus


class ExportFilters(StrictModel):
    category_label: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    payment_status: PaymentStatus | None = None
    reimbursement_flag: bool | None = None
    tax_related_flag: bool | None = None


class ExportRequest(StrictModel):
    format: Literal["xlsx"] = "xlsx"
    export_type: Literal["budgeting", "reimbursement", "bookkeeping", "tax"] = "budgeting"
    filters: ExportFilters | None = None


class ExportJob(StrictModel):
    id: str
    status: Literal["queued", "processing", "completed", "failed"]
    format: Literal["xlsx"]
    export_type: Literal["budgeting", "reimbursement", "bookkeeping", "tax"]
    requested_at: datetime
    completed_at: datetime | None = None
    download_url: str | None = None
    file_name: str | None = None
    row_count: int
