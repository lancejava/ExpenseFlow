from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Iterator
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import (
    DocumentRow,
    DraftRow,
    ExpenseRow,
    ExportRow,
    JobRow,
    MerchantProfileRow,
    SessionRow,
    UserRow,
)
from app.repositories.base import (
    AppRepository,
    JobRecord,
    RepositoryTransaction,
    SessionIdentity,
    UserIdentity,
)
from app.schemas.documents import DocumentRecord, ExtractionDraft
from app.schemas.expenses import ExpenseRecord
from app.schemas.exports import ExportJob
from app.schemas.merchants import MerchantProfile


def utcnow() -> datetime:
    return datetime.now(tz=UTC)


def _coerce_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class SqlRepository(AppRepository):
    def __init__(self, *, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    @contextmanager
    def transaction(self) -> Iterator[RepositoryTransaction]:
        with self.session_factory.begin() as session:
            yield SqlRepositoryTransaction(session)

    def create_user(
        self,
        *,
        email: str,
        password_hash: str,
        display_name: str | None,
    ) -> UserIdentity:
        with self.session_factory.begin() as session:
            row = UserRow(
                id=str(uuid4()),
                email=email,
                password_hash=password_hash,
                display_name=display_name,
                created_at=utcnow(),
                updated_at=utcnow(),
            )
            session.add(row)
            session.flush()
            return _user_identity(row)

    def get_user_by_email(self, *, email: str) -> UserIdentity:
        with self.session_factory() as session:
            row = session.execute(
                select(UserRow).where(UserRow.email == email)
            ).scalar_one_or_none()
            if row is None:
                raise LookupError(f"User '{email}' was not found.")
            return _user_identity(row)

    def get_user_by_id(self, *, user_id: str) -> UserIdentity:
        with self.session_factory() as session:
            row = session.get(UserRow, user_id)
            if row is None:
                raise LookupError(f"User '{user_id}' was not found.")
            return _user_identity(row)

    def get_password_hash_by_email(self, *, email: str) -> str:
        with self.session_factory() as session:
            row = session.execute(
                select(UserRow).where(UserRow.email == email)
            ).scalar_one_or_none()
            if row is None:
                raise LookupError(f"User '{email}' was not found.")
            return row.password_hash

    def create_session(
        self,
        *,
        user_id: str,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None,
        ip_address: str | None,
    ) -> SessionIdentity:
        with self.session_factory.begin() as session:
            user_row = session.get(UserRow, user_id)
            if user_row is None:
                raise LookupError(f"User '{user_id}' was not found.")
            session_row = SessionRow(
                id=str(uuid4()),
                user_id=user_id,
                token_hash=token_hash,
                expires_at=expires_at,
                created_at=utcnow(),
                last_seen_at=utcnow(),
                user_agent=user_agent,
                ip_address=ip_address,
            )
            session.add(session_row)
            session.flush()
            return _session_identity(session_row, user_row)

    def get_session_by_token_hash(self, *, token_hash: str) -> SessionIdentity:
        with self.session_factory() as session:
            row = session.execute(
                select(SessionRow, UserRow)
                .join(UserRow, UserRow.id == SessionRow.user_id)
                .where(SessionRow.token_hash == token_hash)
            ).one_or_none()
            if row is None:
                raise LookupError("Session was not found.")
            session_row, user_row = row
            if _coerce_utc(session_row.expires_at) <= utcnow():
                raise LookupError("Session has expired.")
            return _session_identity(session_row, user_row)

    def touch_session(self, *, session_id: str) -> SessionIdentity:
        with self.session_factory.begin() as session:
            row = session.execute(
                select(SessionRow, UserRow)
                .join(UserRow, UserRow.id == SessionRow.user_id)
                .where(SessionRow.id == session_id)
            ).one_or_none()
            if row is None:
                raise LookupError("Session was not found.")
            session_row, user_row = row
            session_row.last_seen_at = utcnow()
            session.flush()
            return _session_identity(session_row, user_row)

    def delete_session_by_token_hash(self, *, token_hash: str) -> None:
        with self.session_factory.begin() as session:
            row = session.execute(
                select(SessionRow).where(SessionRow.token_hash == token_hash)
            ).scalar_one_or_none()
            if row is not None:
                session.delete(row)

    def save_document(self, *, user_id: str, document: DocumentRecord) -> DocumentRecord:
        with self.transaction() as repository:
            return repository.save_document(user_id=user_id, document=document)

    def get_document(self, *, user_id: str, document_id: str) -> DocumentRecord:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).get_document(
                user_id=user_id,
                document_id=document_id,
            )

    def list_documents(
        self,
        *,
        user_id: str,
        status: str | None = None,
    ) -> list[DocumentRecord]:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).list_documents(user_id=user_id, status=status)

    def delete_document(self, *, user_id: str, document_id: str) -> None:
        with self.transaction() as repository:
            repository.delete_document(user_id=user_id, document_id=document_id)

    def update_document_status(
        self,
        *,
        user_id: str,
        document_id: str,
        status: str,
        processing_error: str | None = None,
        page_count: int | None = None,
        document_type: str | None = None,
    ) -> DocumentRecord:
        with self.transaction() as repository:
            return repository.update_document_status(
                user_id=user_id,
                document_id=document_id,
                status=status,
                processing_error=processing_error,
                page_count=page_count,
                document_type=document_type,
            )

    def save_draft(self, *, user_id: str, draft: ExtractionDraft) -> ExtractionDraft:
        with self.transaction() as repository:
            return repository.save_draft(user_id=user_id, draft=draft)

    def get_draft(self, *, user_id: str, document_id: str) -> ExtractionDraft:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).get_draft(
                user_id=user_id,
                document_id=document_id,
            )

    def save_expense(self, *, user_id: str, expense: ExpenseRecord) -> ExpenseRecord:
        with self.transaction() as repository:
            return repository.save_expense(user_id=user_id, expense=expense)

    def list_expenses(self, *, user_id: str) -> list[ExpenseRecord]:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).list_expenses(user_id=user_id)

    def save_merchant_profile(
        self,
        *,
        user_id: str,
        profile: MerchantProfile,
    ) -> MerchantProfile:
        with self.transaction() as repository:
            return repository.save_merchant_profile(user_id=user_id, profile=profile)

    def get_merchant_profile(self, *, user_id: str, normalized_name: str) -> MerchantProfile:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).get_merchant_profile(
                user_id=user_id,
                normalized_name=normalized_name,
            )

    def list_merchant_profiles(self, *, user_id: str) -> list[MerchantProfile]:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).list_merchant_profiles(user_id=user_id)

    def save_export(
        self,
        *,
        user_id: str,
        export_job: ExportJob,
        storage_key: str,
    ) -> ExportJob:
        with self.transaction() as repository:
            return repository.save_export(
                user_id=user_id,
                export_job=export_job,
                storage_key=storage_key,
            )

    def list_exports(self, *, user_id: str) -> list[ExportJob]:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).list_exports(user_id=user_id)

    def get_export(self, *, user_id: str, export_id: str) -> ExportJob:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).get_export(
                user_id=user_id,
                export_id=export_id,
            )

    def get_export_storage_key(self, *, user_id: str, export_id: str) -> str:
        with self.session_factory() as session:
            return SqlRepositoryTransaction(session).get_export_storage_key(
                user_id=user_id,
                export_id=export_id,
            )

    def enqueue_job(self, *, user_id: str, job_type: str, document_id: str) -> JobRecord:
        with self.transaction() as repository:
            return repository.enqueue_job(
                user_id=user_id,
                job_type=job_type,
                document_id=document_id,
            )

    def claim_next_job(self, job_type: str) -> JobRecord | None:
        with self.transaction() as repository:
            return repository.claim_next_job(job_type)

    def complete_job(self, job_id: str) -> JobRecord:
        with self.transaction() as repository:
            return repository.complete_job(job_id)

    def fail_job(self, job_id: str, error_message: str) -> JobRecord:
        with self.transaction() as repository:
            return repository.fail_job(job_id, error_message)


class SqlRepositoryTransaction(RepositoryTransaction):
    def __init__(self, session: Session) -> None:
        self.session = session

    def save_document(self, *, user_id: str, document: DocumentRecord) -> DocumentRecord:
        row = self.session.get(DocumentRow, document.id)
        if row is None:
            row = DocumentRow(id=document.id, user_id=user_id)
            self.session.add(row)
        elif row.user_id != user_id:
            raise LookupError(f"Document '{document.id}' was not found.")

        payload = document.model_dump(mode="json")
        row.status = document.status
        row.document_type = document.document_type
        row.source_type = document.source_type
        row.original_file_name = document.original_file_name
        row.content_type = document.content_type
        row.storage_key = document.storage_key
        row.uploaded_at = document.uploaded_at
        row.updated_at = document.updated_at
        row.payload = payload
        self.session.flush()
        return document

    def get_document(self, *, user_id: str, document_id: str) -> DocumentRecord:
        row = _require_document_row(self.session, user_id=user_id, document_id=document_id)
        return DocumentRecord.model_validate(row.payload)

    def list_documents(
        self,
        *,
        user_id: str,
        status: str | None = None,
    ) -> list[DocumentRecord]:
        statement = select(DocumentRow).where(DocumentRow.user_id == user_id)
        if status is not None:
            statement = statement.where(DocumentRow.status == status)
        rows = self.session.execute(
            statement.order_by(DocumentRow.uploaded_at.desc())
        ).scalars()
        return [DocumentRecord.model_validate(row.payload) for row in rows]

    def delete_document(self, *, user_id: str, document_id: str) -> None:
        row = _require_document_row(self.session, user_id=user_id, document_id=document_id)
        self.session.delete(row)
        self.session.flush()

    def update_document_status(
        self,
        *,
        user_id: str,
        document_id: str,
        status: str,
        processing_error: str | None = None,
        page_count: int | None = None,
        document_type: str | None = None,
    ) -> DocumentRecord:
        row = _require_document_row(self.session, user_id=user_id, document_id=document_id)
        current = DocumentRecord.model_validate(row.payload)
        update_payload: dict[str, object] = {"status": status, "updated_at": utcnow()}
        if processing_error is not None:
            update_payload["processing_error"] = processing_error
        if page_count is not None:
            update_payload["page_count"] = page_count
        if document_type is not None:
            update_payload["document_type"] = document_type
        updated = current.model_copy(update=update_payload)
        return self.save_document(user_id=user_id, document=updated)

    def save_draft(self, *, user_id: str, draft: ExtractionDraft) -> ExtractionDraft:
        _require_document_row(self.session, user_id=user_id, document_id=draft.document_id)
        row = self.session.get(DraftRow, draft.document_id)
        if row is None:
            row = DraftRow(document_id=draft.document_id, user_id=user_id)
            self.session.add(row)
        elif row.user_id != user_id:
            raise LookupError(f"Draft for document '{draft.document_id}' is not ready yet.")

        row.merchant_name = draft.merchant_name
        row.document_type = draft.document_type
        row.review_status = draft.review_status
        row.payload = draft.model_dump(mode="json")
        self.session.flush()
        return draft

    def get_draft(self, *, user_id: str, document_id: str) -> ExtractionDraft:
        row = self.session.get(DraftRow, document_id)
        if row is None or row.user_id != user_id:
            raise LookupError(f"Draft for document '{document_id}' is not ready yet.")
        return ExtractionDraft.model_validate(row.payload)

    def save_expense(self, *, user_id: str, expense: ExpenseRecord) -> ExpenseRecord:
        _require_document_row(self.session, user_id=user_id, document_id=expense.document_id)
        row = self.session.get(ExpenseRow, expense.id)
        if row is None:
            row = ExpenseRow(id=expense.id, user_id=user_id, document_id=expense.document_id)
            self.session.add(row)
        elif row.user_id != user_id:
            raise LookupError(f"Expense '{expense.id}' was not found.")

        row.merchant_name = expense.merchant_name
        row.document_type = expense.document_type
        row.category_label = expense.category_label
        row.payment_status = expense.payment_status
        row.document_date = expense.document_date
        row.total_amount_minor = expense.total.amount_minor
        row.currency_code = expense.total.currency_code
        row.saved_at = expense.saved_at
        row.payload = expense.model_dump(mode="json")
        self.session.flush()
        return expense

    def list_expenses(self, *, user_id: str) -> list[ExpenseRecord]:
        rows = self.session.execute(
            select(ExpenseRow)
            .where(ExpenseRow.user_id == user_id)
            .order_by(ExpenseRow.saved_at.desc())
        ).scalars()
        return [ExpenseRecord.model_validate(row.payload) for row in rows]

    def save_merchant_profile(
        self,
        *,
        user_id: str,
        profile: MerchantProfile,
    ) -> MerchantProfile:
        row = self.session.get(MerchantProfileRow, (profile.normalized_name, user_id))
        if row is None:
            row = MerchantProfileRow(normalized_name=profile.normalized_name, user_id=user_id)
            self.session.add(row)

        row.canonical_name = profile.canonical_name
        row.sample_count = profile.sample_count
        row.last_category_label = profile.last_category_label
        row.last_seen_at = profile.last_seen_at
        row.payload = profile.model_dump(mode="json")
        self.session.flush()
        return profile

    def get_merchant_profile(self, *, user_id: str, normalized_name: str) -> MerchantProfile:
        row = self.session.get(MerchantProfileRow, (normalized_name, user_id))
        if row is None:
            raise LookupError(f"Merchant profile '{normalized_name}' was not found.")
        return MerchantProfile.model_validate(row.payload)

    def list_merchant_profiles(self, *, user_id: str) -> list[MerchantProfile]:
        rows = self.session.execute(
            select(MerchantProfileRow)
            .where(MerchantProfileRow.user_id == user_id)
            .order_by(
                MerchantProfileRow.sample_count.desc(),
                MerchantProfileRow.last_seen_at.desc(),
            )
        ).scalars()
        return [MerchantProfile.model_validate(row.payload) for row in rows]

    def save_export(
        self,
        *,
        user_id: str,
        export_job: ExportJob,
        storage_key: str,
    ) -> ExportJob:
        row = self.session.get(ExportRow, export_job.id)
        if row is None:
            row = ExportRow(id=export_job.id, user_id=user_id)
            self.session.add(row)
        elif row.user_id != user_id:
            raise LookupError(f"Export '{export_job.id}' was not found.")

        row.status = export_job.status
        row.export_type = export_job.export_type
        row.requested_at = export_job.requested_at
        row.completed_at = export_job.completed_at
        row.file_name = export_job.file_name
        row.row_count = export_job.row_count
        row.storage_key = storage_key
        row.payload = export_job.model_dump(mode="json")
        self.session.flush()
        return export_job

    def list_exports(self, *, user_id: str) -> list[ExportJob]:
        rows = self.session.execute(
            select(ExportRow)
            .where(ExportRow.user_id == user_id)
            .order_by(ExportRow.requested_at.desc())
        ).scalars()
        return [ExportJob.model_validate(row.payload) for row in rows]

    def get_export(self, *, user_id: str, export_id: str) -> ExportJob:
        row = _require_export_row(self.session, user_id=user_id, export_id=export_id)
        return ExportJob.model_validate(row.payload)

    def get_export_storage_key(self, *, user_id: str, export_id: str) -> str:
        row = _require_export_row(self.session, user_id=user_id, export_id=export_id)
        if row.storage_key is None:
            raise LookupError(f"Export '{export_id}' does not have a file.")
        return row.storage_key

    def enqueue_job(self, *, user_id: str, job_type: str, document_id: str) -> JobRecord:
        now = utcnow()
        row = JobRow(
            id=str(uuid4()),
            user_id=user_id,
            job_type=job_type,
            document_id=document_id,
            status="queued",
            attempt_count=0,
            queued_at=now,
        )
        self.session.add(row)
        self.session.flush()
        return _job_record(row)

    def claim_next_job(self, job_type: str) -> JobRecord | None:
        statement = (
            select(JobRow)
            .where(JobRow.job_type == job_type, JobRow.status == "queued")
            .order_by(JobRow.queued_at.asc())
            .limit(1)
        )
        if self.session.bind is not None and self.session.bind.dialect.name == "postgresql":
            statement = statement.with_for_update(skip_locked=True)

        row = self.session.execute(statement).scalar_one_or_none()
        if row is None:
            return None

        row.status = "claimed"
        row.attempt_count += 1
        row.claimed_at = utcnow()
        self.session.flush()
        return _job_record(row)

    def complete_job(self, job_id: str) -> JobRecord:
        row = self.session.get(JobRow, job_id)
        if row is None:
            raise LookupError(f"Job '{job_id}' was not found.")
        row.status = "completed"
        row.completed_at = utcnow()
        self.session.flush()
        return _job_record(row)

    def fail_job(self, job_id: str, error_message: str) -> JobRecord:
        row = self.session.get(JobRow, job_id)
        if row is None:
            raise LookupError(f"Job '{job_id}' was not found.")
        row.status = "failed"
        row.error_message = error_message
        self.session.flush()
        return _job_record(row)


def _require_document_row(session: Session, *, user_id: str, document_id: str) -> DocumentRow:
    row = session.get(DocumentRow, document_id)
    if row is None or row.user_id != user_id:
        raise LookupError(f"Document '{document_id}' was not found.")
    return row


def _require_export_row(session: Session, *, user_id: str, export_id: str) -> ExportRow:
    row = session.get(ExportRow, export_id)
    if row is None or row.user_id != user_id:
        raise LookupError(f"Export '{export_id}' was not found.")
    return row


def _user_identity(row: UserRow) -> UserIdentity:
    return UserIdentity(
        id=row.id,
        email=row.email,
        display_name=row.display_name,
        created_at=_coerce_utc(row.created_at),
    )


def _session_identity(session_row: SessionRow, user_row: UserRow) -> SessionIdentity:
    return SessionIdentity(
        id=session_row.id,
        user=_user_identity(user_row),
        expires_at=_coerce_utc(session_row.expires_at),
        created_at=_coerce_utc(session_row.created_at),
        last_seen_at=_coerce_utc(session_row.last_seen_at) if session_row.last_seen_at else None,
    )


def _job_record(row: JobRow) -> JobRecord:
    return JobRecord(
        id=row.id,
        user_id=row.user_id,
        job_type=row.job_type,
        document_id=row.document_id,
        status=row.status,
        attempt_count=row.attempt_count,
        queued_at=_coerce_utc(row.queued_at),
        claimed_at=_coerce_utc(row.claimed_at) if row.claimed_at else None,
        completed_at=_coerce_utc(row.completed_at) if row.completed_at else None,
        error_message=row.error_message,
    )
