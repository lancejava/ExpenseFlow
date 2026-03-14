from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse

from app.api.dependencies import get_current_user, get_document_service, get_review_service
from app.repositories.base import UserIdentity
from app.schemas.documents import (
    DocumentRecord,
    DocumentStatus,
    DocumentUploadRequest,
    ExtractionDraft,
    ExtractionDraftUpdate,
)
from app.schemas.expenses import ExpenseRecord, ReviewedExpenseSaveRequest
from app.services.document_service import DocumentService
from app.services.review_service import ReviewService
from app.storage.base import sanitize_file_name

router = APIRouter()


@router.get("", response_model=list[DocumentRecord])
def list_documents(
    status: DocumentStatus | None = Query(default=None),
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> list[DocumentRecord]:
    return document_service.list_documents(user_id=current_user.id, status=status)


@router.post("", response_model=DocumentRecord, status_code=status.HTTP_201_CREATED)
def create_document(
    request: DocumentUploadRequest,
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> DocumentRecord:
    return document_service.create_document(current_user.id, request)


@router.post("/upload", response_model=DocumentRecord, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    source_type: str = Form(...),
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> DocumentRecord:
    file_content = await file.read()
    try:
        return document_service.upload_document(
            user_id=current_user.id,
            source_type=source_type,
            original_file_name=file.filename or "document",
            content_type=file.content_type or "application/octet-stream",
            file_content=file_content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{document_id}", response_model=DocumentRecord)
def get_document(
    document_id: str,
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> DocumentRecord:
    try:
        return document_service.get_document(current_user.id, document_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{document_id}/file")
def get_document_file(
    document_id: str,
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> Response:
    try:
        preview = document_service.get_document_preview(current_user.id, document_id)
        if preview.path is not None:
            response: Response = FileResponse(
                path=preview.path,
                media_type=preview.media_type,
            )
        else:
            response = Response(content=preview.content, media_type=preview.media_type)
        response.headers["Content-Disposition"] = (
            f'inline; filename="{sanitize_file_name(preview.file_name)}"'
        )
        return response
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{document_id}/download")
def download_document_file(
    document_id: str,
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> FileResponse:
    try:
        document = document_service.get_document(current_user.id, document_id)
        return FileResponse(
            path=document_service.resolve_document_path(current_user.id, document_id),
            media_type=document.content_type,
            filename=sanitize_file_name(document.original_file_name),
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{document_id}/draft", response_model=ExtractionDraft)
def get_document_draft(
    document_id: str,
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> ExtractionDraft:
    try:
        return document_service.get_draft(current_user.id, document_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/{document_id}/draft", response_model=ExtractionDraft)
def update_document_draft(
    document_id: str,
    request: ExtractionDraftUpdate,
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> ExtractionDraft:
    try:
        return document_service.update_draft(current_user.id, document_id, request)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{document_id}/save", response_model=ExpenseRecord)
def save_reviewed_document(
    document_id: str,
    request: ReviewedExpenseSaveRequest,
    review_service: ReviewService = Depends(get_review_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> ExpenseRecord:
    try:
        return review_service.save_reviewed_expense(current_user.id, document_id, request)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    document_service: DocumentService = Depends(get_document_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> Response:
    try:
        document_service.delete_document(current_user.id, document_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
