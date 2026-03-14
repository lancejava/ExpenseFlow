from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.schemas.documents import DocumentRecord, ExtractionDraft
from app.schemas.expenses import ExpenseRecord
from app.schemas.exports import ExportJob
from app.schemas.merchants import MerchantProfile


@dataclass(frozen=True)
class UserIdentity:
    id: str
    email: str
    display_name: str | None
    created_at: datetime


@dataclass(frozen=True)
class SessionIdentity:
    id: str
    user: UserIdentity
    expires_at: datetime
    created_at: datetime
    last_seen_at: datetime | None = None


@dataclass
class JobRecord:
    id: str
    user_id: str
    job_type: str
    document_id: str
    status: str
    attempt_count: int
    queued_at: datetime
    claimed_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


class RepositoryTransaction(Protocol):
    def save_document(self, *, user_id: str, document: DocumentRecord) -> DocumentRecord: ...

    def get_document(self, *, user_id: str, document_id: str) -> DocumentRecord: ...

    def list_documents(
        self,
        *,
        user_id: str,
        status: str | None = None,
    ) -> list[DocumentRecord]: ...

    def delete_document(self, *, user_id: str, document_id: str) -> None: ...

    def update_document_status(
        self,
        *,
        user_id: str,
        document_id: str,
        status: str,
        processing_error: str | None = None,
        page_count: int | None = None,
        document_type: str | None = None,
    ) -> DocumentRecord: ...

    def save_draft(self, *, user_id: str, draft: ExtractionDraft) -> ExtractionDraft: ...

    def get_draft(self, *, user_id: str, document_id: str) -> ExtractionDraft: ...

    def save_expense(self, *, user_id: str, expense: ExpenseRecord) -> ExpenseRecord: ...

    def list_expenses(self, *, user_id: str) -> list[ExpenseRecord]: ...

    def save_merchant_profile(
        self,
        *,
        user_id: str,
        profile: MerchantProfile,
    ) -> MerchantProfile: ...

    def get_merchant_profile(self, *, user_id: str, normalized_name: str) -> MerchantProfile: ...

    def list_merchant_profiles(self, *, user_id: str) -> list[MerchantProfile]: ...

    def save_export(
        self,
        *,
        user_id: str,
        export_job: ExportJob,
        storage_key: str,
    ) -> ExportJob: ...

    def list_exports(self, *, user_id: str) -> list[ExportJob]: ...

    def get_export(self, *, user_id: str, export_id: str) -> ExportJob: ...

    def get_export_storage_key(self, *, user_id: str, export_id: str) -> str: ...

    def enqueue_job(self, *, user_id: str, job_type: str, document_id: str) -> JobRecord: ...

    def claim_next_job(self, job_type: str) -> JobRecord | None: ...

    def complete_job(self, job_id: str) -> JobRecord: ...

    def fail_job(self, job_id: str, error_message: str) -> JobRecord: ...


class AppRepository(RepositoryTransaction, Protocol):
    def transaction(self) -> AbstractContextManager[RepositoryTransaction]: ...

    def create_user(
        self,
        *,
        email: str,
        password_hash: str,
        display_name: str | None,
    ) -> UserIdentity: ...

    def get_user_by_email(self, *, email: str) -> UserIdentity: ...

    def get_user_by_id(self, *, user_id: str) -> UserIdentity: ...

    def create_session(
        self,
        *,
        user_id: str,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None,
        ip_address: str | None,
    ) -> SessionIdentity: ...

    def get_password_hash_by_email(self, *, email: str) -> str: ...

    def get_session_by_token_hash(self, *, token_hash: str) -> SessionIdentity: ...

    def touch_session(self, *, session_id: str) -> SessionIdentity: ...

    def delete_session_by_token_hash(self, *, token_hash: str) -> None: ...
