from app.services.extraction.text_extractor import DocumentTextExtractor
from app.services.extraction.types import ExtractedTextLine


class _UnavailableOcrService:
    @property
    def available(self) -> bool:
        return False

    def extract(self, image):  # pragma: no cover - not used in this test
        raise AssertionError("OCR should not be called in this test")


def test_text_extractor_preserves_repeated_amount_lines_in_different_positions() -> None:
    extractor = DocumentTextExtractor(ocr_service=_UnavailableOcrService())

    merged = extractor._merge_text_lines(
        [
            ExtractedTextLine(
                text="Invoice from LinkedIn Corporation",
                page_index=0,
                bbox=(10.0, 20.0, 200.0, 40.0),
                source="pdf_text",
            ),
            ExtractedTextLine(
                text="Invoice from LinkedIn Corporation",
                page_index=0,
                bbox=(30.0, 70.0, 600.0, 130.0),
                source="ocr",
            ),
            ExtractedTextLine(
                text="$0.00",
                page_index=0,
                bbox=(400.0, 500.0, 450.0, 520.0),
                source="ocr",
            ),
            ExtractedTextLine(
                text="$0.00",
                page_index=0,
                bbox=(400.0, 620.0, 450.0, 640.0),
                source="ocr",
            ),
        ]
    )

    assert [line.text for line in merged].count("Invoice from LinkedIn Corporation") == 1
    assert [line.text for line in merged].count("$0.00") == 2
