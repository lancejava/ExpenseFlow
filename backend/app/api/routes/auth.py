from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.api.dependencies import get_auth_service
from app.repositories.base import UserIdentity
from app.schemas.auth import AuthUser, LoginRequest, RegisterRequest, SessionResponse
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/register", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def register(
    request: RegisterRequest,
    response: Response,
    http_request: Request,
    auth_service: AuthService = Depends(get_auth_service),
) -> SessionResponse:
    try:
        authenticated = auth_service.register(
            request,
            user_agent=http_request.headers.get("user-agent"),
            ip_address=http_request.client.host if http_request.client else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    _set_session_cookie(response, auth_service, authenticated.token)
    return _session_response(authenticated.session.user, authenticated.session.expires_at)


@router.post("/login", response_model=SessionResponse)
def login(
    request: LoginRequest,
    response: Response,
    http_request: Request,
    auth_service: AuthService = Depends(get_auth_service),
) -> SessionResponse:
    try:
        authenticated = auth_service.login(
            request,
            user_agent=http_request.headers.get("user-agent"),
            ip_address=http_request.client.host if http_request.client else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    _set_session_cookie(response, auth_service, authenticated.token)
    return _session_response(authenticated.session.user, authenticated.session.expires_at)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    http_request: Request,
    auth_service: AuthService = Depends(get_auth_service),
) -> Response:
    token = http_request.cookies.get(auth_service.session_cookie_name)
    if token:
        auth_service.logout(token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        key=auth_service.session_cookie_name,
        httponly=True,
        secure=auth_service.settings.environment != "development",
        samesite="lax",
        path="/",
    )
    return response


@router.get("/me", response_model=SessionResponse)
def get_me(
    request: Request,
    auth_service: AuthService = Depends(get_auth_service),
) -> SessionResponse:
    token = request.cookies.get(auth_service.session_cookie_name)
    if not token:
        return SessionResponse(user=None, expires_at=None)

    try:
        session = auth_service.authenticate(token)
    except LookupError:
        return SessionResponse(user=None, expires_at=None)

    return _session_response(session.user, session.expires_at)


def _session_response(user: UserIdentity, expires_at) -> SessionResponse:
    return SessionResponse(
        user=AuthUser(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            created_at=user.created_at,
        ),
        expires_at=expires_at,
    )


def _set_session_cookie(response: Response, auth_service: AuthService, token: str) -> None:
    secure = auth_service.settings.environment != "development"
    response.set_cookie(
        key=auth_service.session_cookie_name,
        value=token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=int(auth_service.session_ttl.total_seconds()),
        path="/",
    )
