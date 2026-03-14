from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.core.config import Settings
from app.core.security import (
    create_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.repositories.base import AppRepository, SessionIdentity, UserIdentity
from app.schemas.auth import LoginRequest, RegisterRequest


@dataclass(frozen=True)
class AuthenticatedSession:
    token: str
    session: SessionIdentity


class AuthService:
    def __init__(self, *, repository: AppRepository, settings: Settings) -> None:
        self.repository = repository
        self.settings = settings

    @property
    def session_cookie_name(self) -> str:
        return self.settings.session_cookie_name

    @property
    def session_ttl(self) -> timedelta:
        return timedelta(days=self.settings.session_ttl_days)

    def register(
        self,
        request: RegisterRequest,
        *,
        user_agent: str | None,
        ip_address: str | None,
    ) -> AuthenticatedSession:
        try:
            self.repository.get_user_by_email(email=request.email)
        except LookupError:
            pass
        else:
            raise ValueError("An account with that email already exists.")

        user = self.repository.create_user(
            email=request.email,
            password_hash=hash_password(request.password),
            display_name=request.display_name.strip() if request.display_name else None,
        )
        return self._create_authenticated_session(
            user=user,
            user_agent=user_agent,
            ip_address=ip_address,
        )

    def login(
        self,
        request: LoginRequest,
        *,
        user_agent: str | None,
        ip_address: str | None,
    ) -> AuthenticatedSession:
        try:
            password_hash = self.repository.get_password_hash_by_email(email=request.email)
            user = self.repository.get_user_by_email(email=request.email)
        except LookupError as exc:
            raise ValueError("Email or password is incorrect.") from exc

        if not verify_password(request.password, password_hash):
            raise ValueError("Email or password is incorrect.")

        return self._create_authenticated_session(
            user=user,
            user_agent=user_agent,
            ip_address=ip_address,
        )

    def authenticate(self, token: str) -> SessionIdentity:
        session = self.repository.get_session_by_token_hash(token_hash=hash_session_token(token))
        if session.expires_at <= datetime.now(tz=UTC):
            self.repository.delete_session_by_token_hash(token_hash=hash_session_token(token))
            raise LookupError("Session has expired.")
        return self.repository.touch_session(session_id=session.id)

    def logout(self, token: str) -> None:
        self.repository.delete_session_by_token_hash(token_hash=hash_session_token(token))

    def _create_authenticated_session(
        self,
        *,
        user: UserIdentity,
        user_agent: str | None,
        ip_address: str | None,
    ) -> AuthenticatedSession:
        token = create_session_token()
        session = self.repository.create_session(
            user_id=user.id,
            token_hash=hash_session_token(token),
            expires_at=datetime.now(tz=UTC) + self.session_ttl,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        return AuthenticatedSession(token=token, session=session)
