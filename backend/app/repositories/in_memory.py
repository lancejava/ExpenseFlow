from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from app.schemas.documents import DocumentRecord, ExtractionDraft
from app.schemas.expenses import ExpenseRecord
from app.schemas.exports import ExportJob
from app.schemas.merchants import MerchantProfile


def utcnow() -> datetime:
    return datetime.now(tz=UTC)


@dataclass
class JobRecord:
    id: str
    job_type: str
    document_id: str
    status: str
    attempt_count: int
    queued_at: datetime
    claimed_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


class InMemoryRepository:
    def __init__(self) -> None:
        self.documents: dict[str, DocumentRecord] = {}
        self.drafts: dict[str, ExtractionDraft] = {}
        self.expenses: dict[str, ExpenseRecord] = {}
        self.exports: dict[str, ExportJob] = {}
        self.jobs: dict[str, JobRecord] = {}
        self.merchant_profiles: dict[tuple[str, str], MerchantProfile] = {}

    def save_document(self, document: DocumentRecord) -> DocumentRecord:
        self.documents[document.id] = document
        return document

    def get_document(self, document_id: str) -> DocumentRecord:
        if document_id not in self.documents:
            raise LookupError(f"Document '{document_id}' was not found.")
        return self.documents[document_id]

    def update_document_status(self, document_id: str, status: str) -> DocumentRecord:
        document = self.get_document(document_id)
        updated_document = document.model_copy(
            update={"status": status, "updated_at": utcnow()}
        )
        self.documents[document_id] = updated_document
        return updated_document

    def save_draft(self, draft: ExtractionDraft) -> ExtractionDraft:
        self.drafts[draft.document_id] = draft
        return draft

    def get_draft(self, document_id: str) -> ExtractionDraft:
        if document_id not in self.drafts:
            raise LookupError(f"Draft for document '{document_id}' is not ready yet.")
        return self.drafts[document_id]

    def save_expense(self, expense: ExpenseRecord) -> ExpenseRecord:
        self.expenses[expense.id] = expense
        return expense

    def list_expenses(self) -> list[ExpenseRecord]:
        return list(self.expenses.values())

    def save_merchant_profile(
        self,
        *,
        user_id: str,
        profile: MerchantProfile,
    ) -> MerchantProfile:
        self.merchant_profiles[(user_id, profile.normalized_name)] = profile
        return profile

    def get_merchant_profile(self, *, user_id: str, normalized_name: str) -> MerchantProfile:
        key = (user_id, normalized_name)
        if key not in self.merchant_profiles:
            raise LookupError(f"Merchant profile '{normalized_name}' was not found.")
        return self.merchant_profiles[key]

    def list_merchant_profiles(self, *, user_id: str) -> list[MerchantProfile]:
        return sorted(
            [
                profile
                for (profile_user_id, _), profile in self.merchant_profiles.items()
                if profile_user_id == user_id
            ],
            key=lambda profile: (
                profile.sample_count,
                profile.last_seen_at or datetime.min.replace(tzinfo=UTC),
            ),
            reverse=True,
        )

    def save_export(self, export_job: ExportJob) -> ExportJob:
        self.exports[export_job.id] = export_job
        return export_job

    def get_export(self, export_id: str) -> ExportJob:
        if export_id not in self.exports:
            raise LookupError(f"Export '{export_id}' was not found.")
        return self.exports[export_id]

    def enqueue_job(self, *, job_type: str, document_id: str) -> JobRecord:
        now = utcnow()
        job = JobRecord(
            id=str(uuid4()),
            job_type=job_type,
            document_id=document_id,
            status="queued",
            attempt_count=0,
            queued_at=now
        )
        self.jobs[job.id] = job
        return job

    def claim_next_job(self, job_type: str) -> JobRecord | None:
        queued_jobs = [
            job for job in self.jobs.values()
            if job.job_type == job_type and job.status == "queued"
        ]
        if not queued_jobs:
            return None

        job = sorted(queued_jobs, key=lambda entry: entry.queued_at)[0]
        job.status = "claimed"
        job.attempt_count += 1
        job.claimed_at = utcnow()
        return job

    def complete_job(self, job_id: str) -> JobRecord:
        job = self.jobs[job_id]
        job.status = "completed"
        job.completed_at = utcnow()
        return job

    def fail_job(self, job_id: str, error_message: str) -> JobRecord:
        job = self.jobs[job_id]
        job.status = "failed"
        job.error_message = error_message
        return job
