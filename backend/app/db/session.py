from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base


def _prepare_database_url(database_url: str) -> tuple[str, dict[str, object]]:
    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        relative_marker = "///./"
        if relative_marker in database_url:
            relative_path = database_url.split(relative_marker, maxsplit=1)[1]
            Path(relative_path).parent.mkdir(parents=True, exist_ok=True)
        connect_args["check_same_thread"] = False
    return database_url, connect_args


class DatabaseSessionManager:
    def __init__(self, *, database_url: str, echo: bool = False) -> None:
        normalized_url, connect_args = _prepare_database_url(database_url)
        self.engine: Engine = create_engine(
            normalized_url,
            echo=echo,
            future=True,
            connect_args=connect_args,
            pool_pre_ping=not normalized_url.startswith("sqlite"),
        )
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )

    def ensure_schema(self) -> None:
        Base.metadata.create_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        with self.session_factory() as session:
            yield session
