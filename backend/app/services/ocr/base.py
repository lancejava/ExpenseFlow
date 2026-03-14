from dataclasses import dataclass, field
from typing import Protocol

from PIL import Image


@dataclass(frozen=True)
class OcrTextLine:
    text: str
    confidence: float | None = None
    bbox: tuple[float, float, float, float] | None = None


@dataclass(frozen=True)
class OcrResult:
    raw_text: str
    lines: list[OcrTextLine] = field(default_factory=list)


class OcrService(Protocol):
    @property
    def available(self) -> bool: ...

    def extract(self, image: Image.Image) -> OcrResult: ...
