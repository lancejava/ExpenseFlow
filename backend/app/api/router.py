from fastapi import APIRouter

from app.api.routes import auth, categories, documents, expenses, exports, health

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(categories.router, prefix="/categories", tags=["categories"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(expenses.router, prefix="/expenses", tags=["expenses"])
api_router.include_router(exports.router, prefix="/exports", tags=["exports"])
