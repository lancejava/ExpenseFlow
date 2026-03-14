from pathlib import Path

from app.storage.base import (
    StorageHealth,
    StorageService,
    StoredObject,
    ensure_directory,
    sanitize_file_name,
)


class LocalStorageService(StorageService):
    backend_name = "local"

    def __init__(self, *, root_path: str) -> None:
        self.root_path = ensure_directory(root_path)
        self.documents_root = ensure_directory(str(self.root_path / "documents"))
        self.exports_root = ensure_directory(str(self.root_path / "exports"))

    def health(self) -> StorageHealth:
        return StorageHealth(
            backend=self.backend_name,
            configured=True,
            writable_path=str(self.root_path)
        )

    def save_document(
        self,
        *,
        user_id: str,
        document_id: str,
        file_name: str,
        content: bytes
    ) -> StoredObject:
        safe_name = sanitize_file_name(file_name)
        directory = ensure_directory(str(self.documents_root / user_id / document_id))
        path = directory / safe_name
        path.write_bytes(content)
        return StoredObject(
            storage_key=str(Path("documents") / user_id / document_id / safe_name),
            absolute_path=str(path),
            size_bytes=len(content)
        )

    def save_export(
        self,
        *,
        user_id: str,
        export_id: str,
        file_name: str,
        content: bytes
    ) -> StoredObject:
        safe_name = sanitize_file_name(file_name)
        directory = ensure_directory(str(self.exports_root / user_id / export_id))
        path = directory / safe_name
        path.write_bytes(content)
        return StoredObject(
            storage_key=str(Path("exports") / user_id / export_id / safe_name),
            absolute_path=str(path),
            size_bytes=len(content)
        )

    def resolve_path(self, storage_key: str) -> Path:
        return self.root_path / storage_key
