import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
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


class LocalJsonRepository:
    def __init__(self, *, store_path: str) -> None:
        self.store_path = Path(store_path)
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_store()

    def save_document(self, document: DocumentRecord) -> DocumentRecord:
        store = self._read_store()
        store["documents"][document.id] = document.model_dump(mode="json")
        self._write_store(store)
        return document

    def get_document(self, document_id: str) -> DocumentRecord:
        store = self._read_store()
        payload = store["documents"].get(document_id)
        if payload is None:
            raise LookupError(f"Document '{document_id}' was not found.")
        return DocumentRecord.model_validate(payload)

    def list_documents(self, *, status: str | None = None) -> list[DocumentRecord]:
        store = self._read_store()
        documents = [
            DocumentRecord.model_validate(payload)
            for payload in store["documents"].values()
        ]
        if status is not None:
            documents = [document for document in documents if document.status == status]
        return sorted(documents, key=lambda document: document.uploaded_at, reverse=True)

    def delete_document(self, document_id: str) -> None:
        store = self._read_store()
        if document_id not in store["documents"]:
            raise LookupError(f"Document '{document_id}' was not found.")
        store["documents"].pop(document_id, None)
        store["drafts"].pop(document_id, None)
        for expense_id, expense_payload in list(store["expenses"].items()):
            if expense_payload.get("document_id") == document_id:
                store["expenses"].pop(expense_id, None)
        self._write_store(store)

    def update_document_status(
        self,
        document_id: str,
        status: str,
        *,
        processing_error: str | None = None,
        page_count: int | None = None,
        document_type: str | None = None
    ) -> DocumentRecord:
        document = self.get_document(document_id)
        update_payload: dict[str, object] = {"status": status, "updated_at": utcnow()}
        if processing_error is not None:
            update_payload["processing_error"] = processing_error
        if page_count is not None:
            update_payload["page_count"] = page_count
        if document_type is not None:
            update_payload["document_type"] = document_type

        updated_document = document.model_copy(update=update_payload)
        self.save_document(updated_document)
        return updated_document

    def save_draft(self, draft: ExtractionDraft) -> ExtractionDraft:
        store = self._read_store()
        store["drafts"][draft.document_id] = draft.model_dump(mode="json")
        self._write_store(store)
        return draft

    def get_draft(self, document_id: str) -> ExtractionDraft:
        store = self._read_store()
        payload = store["drafts"].get(document_id)
        if payload is None:
            raise LookupError(f"Draft for document '{document_id}' is not ready yet.")
        return ExtractionDraft.model_validate(payload)

    def save_expense(self, expense: ExpenseRecord) -> ExpenseRecord:
        store = self._read_store()
        store["expenses"][expense.id] = expense.model_dump(mode="json")
        self._write_store(store)
        return expense

    def list_expenses(self) -> list[ExpenseRecord]:
        store = self._read_store()
        expenses = [
            ExpenseRecord.model_validate(payload)
            for payload in store["expenses"].values()
        ]
        return sorted(expenses, key=lambda expense: expense.saved_at, reverse=True)

    def save_merchant_profile(self, profile: MerchantProfile) -> MerchantProfile:
        store = self._read_store()
        store["merchant_profiles"][profile.normalized_name] = profile.model_dump(mode="json")
        self._write_store(store)
        return profile

    def get_merchant_profile(self, normalized_name: str) -> MerchantProfile:
        store = self._read_store()
        payload = store["merchant_profiles"].get(normalized_name)
        if payload is None:
            raise LookupError(f"Merchant profile '{normalized_name}' was not found.")
        return MerchantProfile.model_validate(payload)

    def list_merchant_profiles(self) -> list[MerchantProfile]:
        store = self._read_store()
        profiles = [
            MerchantProfile.model_validate(payload)
            for payload in store["merchant_profiles"].values()
        ]
        return sorted(
            profiles,
            key=lambda profile: (
                profile.sample_count,
                profile.last_seen_at or datetime.min.replace(tzinfo=UTC),
            ),
            reverse=True,
        )

    def save_export(self, export_job: ExportJob) -> ExportJob:
        store = self._read_store()
        store["exports"][export_job.id] = export_job.model_dump(mode="json")
        self._write_store(store)
        return export_job

    def list_exports(self) -> list[ExportJob]:
        store = self._read_store()
        exports = [
            ExportJob.model_validate(payload)
            for payload in store["exports"].values()
        ]
        return sorted(exports, key=lambda export_job: export_job.requested_at, reverse=True)

    def get_export(self, export_id: str) -> ExportJob:
        store = self._read_store()
        payload = store["exports"].get(export_id)
        if payload is None:
            raise LookupError(f"Export '{export_id}' was not found.")
        return ExportJob.model_validate(payload)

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
        store = self._read_store()
        store["jobs"][job.id] = self._job_to_payload(job)
        self._write_store(store)
        return job

    def claim_next_job(self, job_type: str) -> JobRecord | None:
        store = self._read_store()
        queued_jobs = [
            self._payload_to_job(payload)
            for payload in store["jobs"].values()
            if payload["job_type"] == job_type and payload["status"] == "queued"
        ]
        if not queued_jobs:
            return None

        job = sorted(queued_jobs, key=lambda entry: entry.queued_at)[0]
        job.status = "claimed"
        job.attempt_count += 1
        job.claimed_at = utcnow()
        store["jobs"][job.id] = self._job_to_payload(job)
        self._write_store(store)
        return job

    def complete_job(self, job_id: str) -> JobRecord:
        store = self._read_store()
        job = self._payload_to_job(store["jobs"][job_id])
        job.status = "completed"
        job.completed_at = utcnow()
        store["jobs"][job.id] = self._job_to_payload(job)
        self._write_store(store)
        return job

    def fail_job(self, job_id: str, error_message: str) -> JobRecord:
        store = self._read_store()
        job = self._payload_to_job(store["jobs"][job_id])
        job.status = "failed"
        job.error_message = error_message
        store["jobs"][job.id] = self._job_to_payload(job)
        self._write_store(store)
        return job

    def _ensure_store(self) -> None:
        if self.store_path.exists():
            return
        self._write_store(self._empty_store())

    def _read_store(self) -> dict[str, dict[str, object]]:
        payload = json.loads(self.store_path.read_text())
        changed = False
        for key, default_value in self._empty_store().items():
            if key not in payload:
                payload[key] = default_value
                changed = True
        if changed:
            self._write_store(payload)
        return payload

    def _write_store(self, payload: dict[str, dict[str, object]]) -> None:
        self.store_path.write_text(json.dumps(payload, indent=2, sort_keys=True))

    def _empty_store(self) -> dict[str, dict[str, object]]:
        return {
            "documents": {},
            "drafts": {},
            "expenses": {},
            "exports": {},
            "jobs": {},
            "merchant_profiles": {},
        }

    def _job_to_payload(self, job: JobRecord) -> dict[str, object]:
        payload = asdict(job)
        for key in ("queued_at", "claimed_at", "completed_at"):
            value = payload[key]
            if isinstance(value, datetime):
                payload[key] = value.isoformat()
        return payload

    def _payload_to_job(self, payload: dict[str, object]) -> JobRecord:
        return JobRecord(
            id=str(payload["id"]),
            job_type=str(payload["job_type"]),
            document_id=str(payload["document_id"]),
            status=str(payload["status"]),
            attempt_count=int(payload["attempt_count"]),
            queued_at=datetime.fromisoformat(str(payload["queued_at"])),
            claimed_at=(
                datetime.fromisoformat(str(payload["claimed_at"]))
                if payload.get("claimed_at")
                else None
            ),
            completed_at=(
                datetime.fromisoformat(str(payload["completed_at"]))
                if payload.get("completed_at")
                else None
            ),
            error_message=str(payload["error_message"]) if payload.get("error_message") else None,
        )
