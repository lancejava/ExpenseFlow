from pathlib import Path

from app.integrations.supabase import SupabaseIntegration
from app.storage.base import StorageHealth, StorageService, StoredObject


class SupabaseStorageService(StorageService):
    backend_name = "supabase"

    def __init__(self, *, integration: SupabaseIntegration) -> None:
        self.integration = integration

    def health(self) -> StorageHealth:
        return StorageHealth(
            backend=self.backend_name,
            configured=self.integration.configured,
            bucket=self.integration.storage_bucket
        )

    def save_document(
        self,
        *,
        user_id: str,
        document_id: str,
        file_name: str,
        content: bytes
    ) -> StoredObject:
        raise NotImplementedError("Supabase document storage is not implemented yet.")

    def save_export(
        self,
        *,
        user_id: str,
        export_id: str,
        file_name: str,
        content: bytes
    ) -> StoredObject:
        raise NotImplementedError("Supabase export storage is not implemented yet.")

    def resolve_path(self, storage_key: str) -> Path:
        raise NotImplementedError("Supabase path resolution is not implemented yet.")
