from dataclasses import dataclass

from app.core.config import Settings


@dataclass(frozen=True)
class SupabaseIntegration:
    url: str | None
    anon_key_present: bool
    service_role_key_present: bool
    storage_bucket: str

    @property
    def configured(self) -> bool:
        return bool(self.url and self.anon_key_present and self.service_role_key_present)


def build_supabase_integration(settings: Settings) -> SupabaseIntegration:
    return SupabaseIntegration(
        url=settings.supabase_url,
        anon_key_present=bool(settings.supabase_anon_key),
        service_role_key_present=bool(settings.supabase_service_role_key),
        storage_bucket=settings.storage_bucket
    )
