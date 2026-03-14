from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
def health_check(request: Request) -> dict[str, object]:
    container = request.app.state.container
    return {
        "status": "ok",
        "service": container.settings.app_name,
        "environment": container.settings.environment
    }


@router.get("/health/live")
def health_live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
def health_ready(request: Request) -> dict[str, object]:
    container = request.app.state.container
    storage_health = container.storage_service.health()
    database_engine = container.database.engine.dialect.name
    return {
        "status": "ok",
        "checks": {
            "database_configured": container.settings.database_configured,
            "database_engine": database_engine,
            "supabase_configured": container.settings.supabase_configured,
            "storage_backend": storage_health.backend,
            "storage_configured": storage_health.configured,
            "storage_bucket": storage_health.bucket,
            "storage_path": storage_health.writable_path,
            "ai_fallback_enabled": container.settings.ai_fallback_enabled
        }
    }
