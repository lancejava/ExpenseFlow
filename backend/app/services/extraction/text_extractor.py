import re
from pathlib import Path

import fitz
from PIL import Image
from pypdf import PdfReader

from app.services.extraction.types import ExtractedText, ExtractedTextLine
from app.services.image_utils import load_raster_image
from app.services.ocr.base import OcrService


class DocumentTextExtractor:
    def __init__(self, *, ocr_service: OcrService) -> None:
        self.ocr_service = ocr_service

    def extract(
        self,
        *,
        document_path: str,
        content_type: str,
        original_file_name: str
    ) -> ExtractedText:
        path = Path(document_path)
        lowered_name = original_file_name.lower()

        if content_type == "application/pdf" or lowered_name.endswith(".pdf"):
            return self._extract_pdf(path)
        if content_type.startswith("image/"):
            return self._extract_image(path)

        text_lines = self._text_lines_from_plain_text(
            path.read_text(errors="ignore") if path.exists() else ""
        )
        return ExtractedText(
            raw_text="\n".join(line.text for line in text_lines),
            raw_ocr_output="",
            extraction_method="plain_text",
            page_count=1,
            text_lines=text_lines,
        )

    def _extract_pdf(self, path: Path) -> ExtractedText:
        embedded_text = self._extract_embedded_pdf_text(path)
        embedded_lines = self._extract_pdf_text_lines(path)

        document = fitz.open(path)
        ocr_lines: list[ExtractedTextLine] = []
        try:
            page_count = len(document)
            for index, page in enumerate(document):
                if index >= 5 or not self.ocr_service.available:
                    continue

                pixmap = page.get_pixmap(matrix=fitz.Matrix(3, 3), alpha=False)
                image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)
                ocr_result = self.ocr_service.extract(image)
                ocr_lines.extend(
                    ExtractedTextLine(
                        text=line.text,
                        page_index=index,
                        bbox=line.bbox,
                        confidence=line.confidence,
                        source="ocr",
                    )
                    for line in ocr_result.lines
                )
        finally:
            document.close()

        merged_lines = self._merge_text_lines([*embedded_lines, *ocr_lines])
        raw_ocr_output = "\n".join(line.text for line in ocr_lines)
        raw_text = "\n".join(line.text for line in merged_lines)

        extraction_method = "pdf_text"
        if embedded_lines and ocr_lines:
            extraction_method = "pdf_hybrid_ocr"
        elif ocr_lines:
            extraction_method = "pdf_ocr"
        elif embedded_text.strip():
            extraction_method = "pdf_text"

        return ExtractedText(
            raw_text=raw_text,
            raw_ocr_output=raw_ocr_output,
            extraction_method=extraction_method,
            page_count=page_count or None,
            text_lines=merged_lines,
        )

    def _extract_image(self, path: Path) -> ExtractedText:
        image = load_raster_image(path)
        ocr_result = self.ocr_service.extract(image)
        text_lines = [
            ExtractedTextLine(
                text=line.text,
                page_index=0,
                bbox=line.bbox,
                confidence=line.confidence,
                source="ocr",
            )
            for line in ocr_result.lines
        ]
        extraction_method = "image_ocr" if ocr_result.raw_text.strip() else "image_unreadable"
        return ExtractedText(
            raw_text=ocr_result.raw_text,
            raw_ocr_output=ocr_result.raw_text,
            extraction_method=extraction_method,
            page_count=1,
            text_lines=text_lines,
        )

    def _extract_embedded_pdf_text(self, path: Path) -> str:
        try:
            reader = PdfReader(str(path))
        except Exception:
            return ""

        text_parts: list[str] = []
        for page in reader.pages:
            try:
                page_text = page.extract_text() or ""
            except Exception:
                page_text = ""
            if page_text.strip():
                text_parts.append(page_text)
        return "\n\n".join(text_parts)

    def _extract_pdf_text_lines(self, path: Path) -> list[ExtractedTextLine]:
        document = fitz.open(path)
        lines: list[ExtractedTextLine] = []

        try:
            for page_index, page in enumerate(document):
                for block in page.get_text("blocks", sort=True):
                    x0, y0, x1, y1, text, *_ = block
                    if not text or not text.strip():
                        continue
                    for raw_line in text.splitlines():
                        line = re.sub(r"\s+", " ", raw_line).strip()
                        if not line:
                            continue
                        lines.append(
                            ExtractedTextLine(
                                text=line,
                                page_index=page_index,
                                bbox=(float(x0), float(y0), float(x1), float(y1)),
                                confidence=1.0,
                                source="pdf_text",
                            )
                        )
        finally:
            document.close()

        return lines

    def _text_lines_from_plain_text(self, raw_text: str) -> list[ExtractedTextLine]:
        return [
            ExtractedTextLine(text=line.strip(), page_index=0, source="plain_text")
            for line in raw_text.splitlines()
            if line.strip()
        ]

    def _merge_text_lines(self, lines: list[ExtractedTextLine]) -> list[ExtractedTextLine]:
        merged: list[ExtractedTextLine] = []
        seen: set[tuple[int, str] | tuple[int, str, str]] = set()

        for line in sorted(lines, key=self._line_sort_key):
            key = self._dedup_key(line)
            if not line.text.strip() or key in seen:
                continue
            seen.add(key)
            merged.append(line)
        return merged

    def _line_sort_key(self, line: ExtractedTextLine) -> tuple[int, int, float, float, str]:
        if line.bbox is None:
            return (
                line.page_index,
                self._source_priority(line.source),
                10_000.0,
                10_000.0,
                line.text,
            )
        x0, y0, _, _ = line.bbox
        return (line.page_index, self._source_priority(line.source), y0, x0, line.text)

    def _source_priority(self, source: str) -> int:
        if source == "pdf_text":
            return 0
        if source == "plain_text":
            return 1
        return 2

    def _normalized_key(self, text: str) -> str:
        return re.sub(r"\s+", " ", text.strip().lower())

    def _dedup_key(self, line: ExtractedTextLine) -> tuple[int, str] | tuple[int, str, str]:
        normalized = self._normalized_key(line.text)
        if not self._should_preserve_repeated_text(line.text):
            return (line.page_index, normalized)
        return (line.page_index, normalized, self._coarse_position_key(line))

    def _should_preserve_repeated_text(self, text: str) -> bool:
        normalized = self._normalized_key(text)
        if re.fullmatch(r"[$€£]?\s?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}", normalized):
            return True
        if re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", normalized):
            return True
        compact = normalized.replace(" ", "")
        alpha_count = sum(character.isalpha() for character in normalized)
        return len(compact) <= 10 and alpha_count <= 3

    def _coarse_position_key(self, line: ExtractedTextLine) -> str:
        if line.bbox is None:
            return f"{line.source}:{line.line_index}"
        _, y0, _, _ = line.bbox
        bucket = int(y0 // 40) if y0 >= 0 else line.line_index
        return f"{line.source}:{bucket}"
