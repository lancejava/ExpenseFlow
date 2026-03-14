from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "expense-manager"
    environment: str = "development"
    api_base_url: str = "http://127.0.0.1:8001"
    frontend_url: str = "http://127.0.0.1:3002"
    data_store_path: str = "./tmp/data/store.json"
    database_url: str = "sqlite+pysqlite:///./tmp/data/expense-manager.db"
    database_echo: bool = False
    database_auto_create: bool = True
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_service_role_key: str | None = None
    session_cookie_name: str = "expense_manager_session"
    session_ttl_days: int = 30
    storage_backend: str = "local"
    storage_bucket: str = "documents"
    local_storage_path: str = "./tmp/storage"
    default_currency_code: str = "USD"
    ocr_backend: str = "rapidocr"
    ai_fallback_enabled: bool = False

    model_config = SettingsConfigDict(
        env_prefix="EXPENSE_MANAGER_",
        extra="ignore"
    )

    @property
    def database_configured(self) -> bool:
        return bool(self.database_url)

    @property
    def supabase_configured(self) -> bool:
        return bool(
            self.supabase_url
            and self.supabase_anon_key
            and self.supabase_service_role_key
        )
