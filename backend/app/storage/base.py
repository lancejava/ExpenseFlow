import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StorageHealth:
    backend: str
    configured: bool
    writable_path: str | None = None
    bucket: str | None = None


@dataclass(frozen=True)
class StoredObject:
    storage_key: str
    absolute_path: str | None = None
    size_bytes: int | None = None


class StorageService:
    backend_name = "unknown"

    def health(self) -> StorageHealth:
        raise NotImplementedError

    def save_document(
        self,
        *,
        user_id: str,
        document_id: str,
        file_name: str,
        content: bytes
    ) -> StoredObject:
        raise NotImplementedError

    def save_export(
        self,
        *,
        user_id: str,
        export_id: str,
        file_name: str,
        content: bytes
    ) -> StoredObject:
        raise NotImplementedError

    def resolve_path(self, storage_key: str) -> Path:
        raise NotImplementedError


def ensure_directory(path: str) -> Path:
    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def sanitize_file_name(file_name: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "-", file_name.strip())
    return normalized or "document"
