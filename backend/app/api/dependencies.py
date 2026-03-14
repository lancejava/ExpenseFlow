from fastapi import Depends, HTTPException, Request, status

from app.core.container import AppContainer
from app.repositories.base import SessionIdentity, UserIdentity
from app.services.auth_service import AuthService
from app.services.category_service import CategoryService
from app.services.document_service import DocumentService
from app.services.expense_service import ExpenseService
from app.services.export_service import ExportService
from app.services.review_service import ReviewService


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


def get_document_service(request: Request) -> DocumentService:
    return get_container(request).document_service


def get_category_service(request: Request) -> CategoryService:
    return get_container(request).category_service


def get_auth_service(request: Request) -> AuthService:
    return get_container(request).auth_service


def get_current_session(
    request: Request,
    auth_service: AuthService = Depends(get_auth_service),
) -> SessionIdentity:
    token = request.cookies.get(auth_service.session_cookie_name)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue.",
        )
    try:
        return auth_service.authenticate(token)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Please sign in again.",
        ) from exc


def get_current_user(
    current_session: SessionIdentity = Depends(get_current_session),
) -> UserIdentity:
    return current_session.user


def get_review_service(request: Request) -> ReviewService:
    return get_container(request).review_service


def get_expense_service(request: Request) -> ExpenseService:
    return get_container(request).expense_service


def get_export_service(request: Request) -> ExportService:
    return get_container(request).export_service
