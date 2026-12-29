import io
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from app.core.config import get_settings

try:
    import pytesseract
    from pytesseract import Output
except ImportError:  # pragma: no cover
    pytesseract = None
    Output = None

_WINDOWS_TESSERACT_PATHS = (
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
)

LOW_CONFIDENCE_THRESHOLD = 75.0


@dataclass
class OcrResult:
    text: str
    confidence: float | None
    low_confidence: bool
    warning: str | None = None


def resolve_tesseract_cmd() -> str | None:
    """Locate the Tesseract executable via settings, PATH, or standard install paths."""
    configured = get_settings().tesseract_cmd.strip()
    if configured and Path(configured).is_file():
        return configured
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in _WINDOWS_TESSERACT_PATHS:
        if candidate.is_file():
            return str(candidate)
    return None


def is_tesseract_available() -> bool:
    return bool(pytesseract is not None and resolve_tesseract_cmd())


def run_ocr_on_image_bytes(image_bytes: bytes, lang: str = "eng") -> OcrResult:
    """Execute Tesseract OCR on raw image bytes and return text + word-level confidence."""
    if pytesseract is None or Output is None:
        return OcrResult(
            text="",
            confidence=None,
            low_confidence=True,
            warning="pytesseract package is not installed.",
        )

    cmd = resolve_tesseract_cmd()
    if not cmd:
        return OcrResult(
            text="",
            confidence=None,
            low_confidence=True,
            warning=(
                "Tesseract OCR binary is not installed on this server. "
                "Install Tesseract OCR (or set TESSERACT_CMD in backend/.env) to extract scanned pages."
            ),
        )

    pytesseract.pytesseract.tesseract_cmd = cmd

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgb = img.convert("RGB")
            data = pytesseract.image_to_data(rgb, lang=lang, output_type=Output.DICT)
    except Exception as exc:
        return OcrResult(
            text="",
            confidence=None,
            low_confidence=True,
            warning=f"OCR failed: {exc}",
        )

    # Reconstruct lines in reading order using (block_num, par_num, line_num).
    lines: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []

    count = len(data.get("text", []))
    for i in range(count):
        word = (data["text"][i] or "").strip()
        if not word:
            continue
        raw_conf = data["conf"][i]
        try:
            conf_val = float(raw_conf)
        except (TypeError, ValueError):
            conf_val = -1.0
        if conf_val >= 0:
            confidences.append(conf_val)

        key = (
            int(data.get("block_num", [0] * count)[i]),
            int(data.get("par_num", [0] * count)[i]),
            int(data.get("line_num", [0] * count)[i]),
        )
        lines.setdefault(key, []).append(word)

    ordered_text = "\n".join(" ".join(lines[k]) for k in sorted(lines.keys()))
    avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else None
    is_low = avg_conf is None or avg_conf < LOW_CONFIDENCE_THRESHOLD
    warning = None
    if not ordered_text.strip():
        warning = "OCR completed but detected no readable text."
    elif avg_conf is not None and avg_conf < LOW_CONFIDENCE_THRESHOLD:
        warning = f"Low OCR confidence ({avg_conf}%). Review carefully before saving."

    return OcrResult(
        text=ordered_text,
        confidence=avg_conf,
        low_confidence=is_low,
        warning=warning,
    )
