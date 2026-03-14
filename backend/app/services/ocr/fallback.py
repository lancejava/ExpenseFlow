from PIL import Image

from app.services.ocr.base import OcrResult, OcrService


class FallbackOcrService:
    def __init__(self, *, primary: OcrService, fallback: OcrService) -> None:
        self.primary = primary
        self.fallback = fallback

    @property
    def available(self) -> bool:
        return self.primary.available or self.fallback.available

    def extract(self, image: Image.Image) -> OcrResult:
        primary_result = self._safe_extract(self.primary, image)
        if self._has_text(primary_result):
            return primary_result

        fallback_result = self._safe_extract(self.fallback, image)
        if self._has_text(fallback_result):
            return fallback_result

        return primary_result if self.primary.available else fallback_result

    def _safe_extract(self, service: OcrService, image: Image.Image) -> OcrResult:
        if not service.available:
            return OcrResult(raw_text="", lines=[])
        try:
            return service.extract(image)
        except Exception:
            return OcrResult(raw_text="", lines=[])

    def _has_text(self, result: OcrResult) -> bool:
        return bool(result.raw_text.strip() or result.lines)
