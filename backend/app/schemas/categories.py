from app.schemas.common import StrictModel


class CategoryRecord(StrictModel):
    id: str
    label: str
    color_token: str | None = None
    is_system: bool = True
    is_active: bool = True
