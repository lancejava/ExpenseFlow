from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from app.api.dependencies import get_current_user, get_export_service
from app.repositories.base import UserIdentity
from app.schemas.exports import ExportJob, ExportRequest
from app.services.export_service import ExportService

router = APIRouter()


@router.get("", response_model=list[ExportJob])
def list_exports(
    export_service: ExportService = Depends(get_export_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> list[ExportJob]:
    return export_service.list_exports(user_id=current_user.id)


@router.post("", response_model=ExportJob, status_code=status.HTTP_201_CREATED)
def create_export(
    request: ExportRequest,
    export_service: ExportService = Depends(get_export_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> ExportJob:
    return export_service.create_export(user_id=current_user.id, request=request)


@router.get("/{export_id}", response_model=ExportJob)
def get_export(
    export_id: str,
    export_service: ExportService = Depends(get_export_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> ExportJob:
    try:
        return export_service.get_export(user_id=current_user.id, export_id=export_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{export_id}/download")
def download_export(
    export_id: str,
    export_service: ExportService = Depends(get_export_service),
    current_user: UserIdentity = Depends(get_current_user),
) -> FileResponse:
    try:
        export_job = export_service.get_export(user_id=current_user.id, export_id=export_id)
        return FileResponse(
            path=export_service.resolve_export_path(user_id=current_user.id, export_id=export_id),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=export_job.file_name or f"{export_id}.xlsx",
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
