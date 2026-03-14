import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

from app.services.ocr.base import OcrResult, OcrTextLine

OCR_PRIORITY_KEYWORDS = (
    "total",
    "subtotal",
    "tax",
    "tip",
    "amount due",
    "balance due",
    "payment due",
    "due date",
    "pay by",
    "invoice",
    "receipt",
)


class TesseractOcrService:
    def __init__(self) -> None:
        self.binary_path = shutil.which("tesseract")

    @property
    def available(self) -> bool:
        return self.binary_path is not None

    def extract(self, image: Image.Image) -> OcrResult:
        if not self.available:
            return OcrResult(raw_text="", lines=[])

        candidates: list[tuple[float, str]] = []
        for variant in self._prepare_images(image):
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
                temp_path = Path(handle.name)
                variant.save(temp_path, format="PNG")

            try:
                for psm in ("6", "4", "11"):
                    candidate = self._run_tesseract(temp_path, psm=psm)
                    if candidate.strip():
                        candidates.append((self._score_candidate(candidate), candidate))
            finally:
                temp_path.unlink(missing_ok=True)

        if not candidates:
            return OcrResult(raw_text="", lines=[])

        best_candidate = max(candidates, key=lambda entry: entry[0])[1]
        raw_text = best_candidate.strip()
        return OcrResult(
            raw_text=raw_text,
            lines=[
                OcrTextLine(text=line.strip())
                for line in raw_text.splitlines()
                if line.strip()
            ],
        )

    def extract_text_from_image(self, image: Image.Image) -> str:
        return self.extract(image).raw_text

    def _prepare_images(self, image: Image.Image) -> list[Image.Image]:
        normalized = ImageOps.exif_transpose(image).convert("L")
        width, height = normalized.size
        scale = 1
        if max(width, height) < 2000:
            scale = 2
        resized = normalized.resize(
            (width * scale, height * scale),
            resample=Image.Resampling.LANCZOS,
        )
        contrasted = ImageOps.autocontrast(resized)
        denoised = contrasted.filter(ImageFilter.MedianFilter(size=3))
        sharpened = denoised.filter(
            ImageFilter.UnsharpMask(radius=1.6, percent=190, threshold=2)
        )
        thresholded = sharpened.point(lambda value: 255 if value > 172 else 0)

        return [
            ImageOps.expand(sharpened, border=18, fill=255),
            ImageOps.expand(thresholded, border=18, fill=255),
        ]

    def _run_tesseract(self, image_path: Path, *, psm: str) -> str:
        result = subprocess.run(
            [
                self.binary_path or "tesseract",
                str(image_path),
                "stdout",
                "--oem",
                "1",
                "--psm",
                psm,
                "-l",
                "eng",
                "-c",
                "preserve_interword_spaces=1",
            ],
            capture_output=True,
            check=False,
            text=True,
        )
        if result.returncode != 0:
            return ""
        return result.stdout

    def _score_candidate(self, text: str) -> float:
        normalized = " ".join(text.lower().split())
        keyword_score = sum(
            18
            for keyword in OCR_PRIORITY_KEYWORDS
            if keyword in normalized
        )
        amount_score = text.count("$") * 8
        decimal_score = text.count(".") * 2
        digit_score = sum(character.isdigit() for character in text) * 0.8
        alpha_score = sum(character.isalpha() for character in text) * 0.2
        return keyword_score + amount_score + decimal_score + digit_score + alpha_score
