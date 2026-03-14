from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image

from app.services.ocr.base import OcrResult, OcrTextLine

try:
    from rapidocr import RapidOCR
except Exception:  # pragma: no cover - import guard for optional dependency
    RapidOCR = None  # type: ignore[assignment]


class RapidOcrService:
    def __init__(self, *, text_score: float = 0.45) -> None:
        self.text_score = text_score
        self._engine: Any | None = None
        self._disabled = False

    @property
    def available(self) -> bool:
        return RapidOCR is not None and not self._disabled

    def extract(self, image: Image.Image) -> OcrResult:
        if not self.available:
            return OcrResult(raw_text="", lines=[])

        try:
            output = self._get_engine()(
                np.array(image.convert("RGB")),
                text_score=self.text_score,
            )
        except Exception:
            self._disabled = True
            return OcrResult(raw_text="", lines=[])

        if not getattr(output, "txts", None):
            return OcrResult(raw_text="", lines=[])

        lines = [
            OcrTextLine(
                text=text.strip(),
                confidence=float(score) if score is not None else None,
                bbox=self._box_to_bounds(box),
            )
            for box, text, score in zip(output.boxes, output.txts, output.scores)
            if text and text.strip()
        ]
        ordered_lines = sorted(lines, key=self._line_sort_key)
        return OcrResult(
            raw_text="\n".join(line.text for line in ordered_lines),
            lines=ordered_lines,
        )

    def _get_engine(self) -> Any:
        if self._engine is None:
            try:
                self._engine = RapidOCR()
            except Exception:
                self._disabled = True
                raise
        return self._engine

    def _box_to_bounds(
        self,
        box: list[list[float]] | tuple[tuple[float, float], ...] | np.ndarray,
    ) -> tuple[float, float, float, float] | None:
        if box is None:
            return None
        points = np.array(box, dtype=float)
        if points.size == 0:
            return None
        return (
            float(points[:, 0].min()),
            float(points[:, 1].min()),
            float(points[:, 0].max()),
            float(points[:, 1].max()),
        )

    def _line_sort_key(self, line: OcrTextLine) -> tuple[float, float]:
        if line.bbox is None:
            return (10_000.0, 10_000.0)
        x0, y0, _, _ = line.bbox
        return (y0, x0)
