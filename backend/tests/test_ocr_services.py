from PIL import Image

from app.services.ocr.base import OcrResult, OcrTextLine
from app.services.ocr.fallback import FallbackOcrService


class FakeOcrService:
    def __init__(
        self,
        *,
        available: bool = True,
        result: OcrResult | None = None,
        raises: bool = False,
    ) -> None:
        self.available = available
        self.result = result or OcrResult(raw_text="", lines=[])
        self.raises = raises

    def extract(self, image: Image.Image) -> OcrResult:
        if self.raises:
            raise RuntimeError("ocr failed")
        return self.result


def test_fallback_ocr_uses_secondary_when_primary_returns_no_text() -> None:
    service = FallbackOcrService(
        primary=FakeOcrService(result=OcrResult(raw_text="", lines=[])),
        fallback=FakeOcrService(
            result=OcrResult(
                raw_text="Sample Merchant",
                lines=[OcrTextLine(text="Sample Merchant", confidence=0.91)],
            )
        ),
    )

    result = service.extract(Image.new("RGB", (10, 10), "white"))

    assert result.raw_text == "Sample Merchant"
    assert len(result.lines) == 1


def test_fallback_ocr_uses_secondary_when_primary_raises() -> None:
    service = FallbackOcrService(
        primary=FakeOcrService(raises=True),
        fallback=FakeOcrService(
            result=OcrResult(
                raw_text="Sample Utility",
                lines=[OcrTextLine(text="Sample Utility", confidence=0.94)],
            )
        ),
    )

    result = service.extract(Image.new("RGB", (10, 10), "white"))

    assert result.raw_text == "Sample Utility"
