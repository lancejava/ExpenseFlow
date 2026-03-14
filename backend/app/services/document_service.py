from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from app.repositories.base import AppRepository
from app.repositories.sql import utcnow
from app.schemas.documents import (
    DocumentRecord,
    DocumentUploadRequest,
    ExtractionDraft,
    ExtractionDraftUpdate,
)
from app.services.extraction.pipeline import ExtractionPipeline
from app.services.image_utils import load_raster_image, render_preview_image
from app.storage.base import StorageService


@dataclass(frozen=True)
class DocumentPreview:
    media_type: str
    file_name: str
    path: str | None = None
    content: bytes | None = None


class DocumentService:
    def __init__(
        self,
        *,
        repository: AppRepository,
        storage_service: StorageService,
        extraction_pipeline: ExtractionPipeline
    ) -> None:
        self.repository = repository
        self.storage_service = storage_service
        self.extraction_pipeline = extraction_pipeline

    def create_document(
        self,
        user_id: str,
        request: DocumentUploadRequest,
        *,
        file_content: bytes = b""
    ) -> DocumentRecord:
        now = utcnow()
        document_id = str(uuid4())
        stored_object = self.storage_service.save_document(
            user_id=user_id,
            document_id=document_id,
            file_name=request.original_file_name,
            content=file_content,
        )
        job = self.repository.enqueue_job(
            user_id=user_id,
            job_type="document_extraction",
            document_id=document_id,
        )
        document = DocumentRecord(
            id=document_id,
            status="queued",
            document_type=None,
            original_file_name=request.original_file_name,
            content_type=request.content_type,
            source_type=request.source_type,
            file_size_bytes=request.file_size_bytes,
            page_count=None,
            storage_key=stored_object.storage_key,
            file_url=f"/documents/{document_id}/download",
            preview_url=f"/documents/{document_id}/file",
            processing_error=None,
            extraction_job_id=job.id,
            uploaded_at=now,
            updated_at=now
        )
        self.repository.save_document(user_id=user_id, document=document)
        return document

    def upload_document(
        self,
        *,
        user_id: str,
        source_type: str,
        original_file_name: str,
        content_type: str,
        file_content: bytes
    ) -> DocumentRecord:
        document = self.create_document(
            user_id,
            DocumentUploadRequest(
                original_file_name=original_file_name,
                content_type=content_type,
                source_type=source_type,
                file_size_bytes=len(file_content),
            ),
            file_content=file_content,
        )
        try:
            self.process_document(user_id, document.id)
        except Exception as exc:
            self.repository.fail_job(document.extraction_job_id, str(exc))
            raise
        self.repository.complete_job(document.extraction_job_id)
        return self.repository.get_document(user_id=user_id, document_id=document.id)

    def get_document(self, user_id: str, document_id: str) -> DocumentRecord:
        return self.repository.get_document(user_id=user_id, document_id=document_id)

    def list_documents(self, *, user_id: str, status: str | None = None) -> list[DocumentRecord]:
        return self.repository.list_documents(user_id=user_id, status=status)

    def get_draft(self, user_id: str, document_id: str) -> ExtractionDraft:
        return self.repository.get_draft(user_id=user_id, document_id=document_id)

    def update_draft(
        self,
        user_id: str,
        document_id: str,
        request: ExtractionDraftUpdate,
    ) -> ExtractionDraft:
        existing_draft = self.repository.get_draft(user_id=user_id, document_id=document_id)
        update_payload = request.model_dump(exclude_unset=True)
        updated_draft = existing_draft.model_copy(update=update_payload)
        self.repository.save_draft(user_id=user_id, draft=updated_draft)
        return updated_draft

    def delete_document(self, user_id: str, document_id: str) -> None:
        self.repository.get_document(user_id=user_id, document_id=document_id)
        self.repository.delete_document(user_id=user_id, document_id=document_id)

    def resolve_document_path(self, user_id: str, document_id: str) -> str:
        document = self.repository.get_document(user_id=user_id, document_id=document_id)
        return str(self.storage_service.resolve_path(document.storage_key))

    def get_document_preview(self, user_id: str, document_id: str) -> DocumentPreview:
        document = self.repository.get_document(user_id=user_id, document_id=document_id)
        document_path = self.resolve_document_path(user_id, document_id)
        lowered_name = document.original_file_name.lower()

        if document.content_type == "application/pdf" or lowered_name.endswith(".pdf"):
            return DocumentPreview(
                media_type=document.content_type,
                file_name=document.original_file_name,
                path=document_path,
            )

        if document.content_type.startswith("image/"):
            image = load_raster_image(document_path)
            preview_bytes = render_preview_image(image)
            preview_name = f"{Path(document.original_file_name).stem or 'preview'}.jpg"
            return DocumentPreview(
                media_type="image/jpeg",
                file_name=preview_name,
                content=preview_bytes,
            )

        return DocumentPreview(
            media_type=document.content_type,
            file_name=document.original_file_name,
            path=document_path,
        )

    def process_document(self, user_id: str, document_id: str) -> DocumentRecord:
        document = self.repository.update_document_status(
            user_id=user_id,
            document_id=document_id,
            status="processing",
            processing_error=None,
        )
        try:
            draft = self.extraction_pipeline.build_draft(
                user_id=user_id,
                document=document,
                document_path=self.resolve_document_path(user_id, document_id),
            )
            self.repository.save_draft(user_id=user_id, draft=draft)
            return self.repository.update_document_status(
                user_id=user_id,
                document_id=document_id,
                status="ready_for_review",
                page_count=draft.source_metadata.page_count if draft.source_metadata else None,
                document_type=draft.document_type,
            )
        except Exception as exc:  # pragma: no cover - defensive for worker shell
            self.repository.update_document_status(
                user_id=user_id,
                document_id=document_id,
                status="failed",
                processing_error=str(exc),
            )
            raise

    def process_next_extraction_job(self) -> bool:
        job = self.repository.claim_next_job("document_extraction")
        if job is None:
            return False

        try:
            self.process_document(job.user_id, job.document_id)
            self.repository.complete_job(job.id)
            return True
        except Exception as exc:  # pragma: no cover - defensive for worker shell
            self.repository.fail_job(job.id, str(exc))
            raise
