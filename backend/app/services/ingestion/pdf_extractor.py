import io
from dataclasses import dataclass, field
from uuid import uuid4

import fitz  # PyMuPDF
from PIL import Image

from app.schemas.ingestion import ExtractedPageSummary, ExtractedTableDraft
from app.services.ingestion.ocr import is_tesseract_available, run_ocr_on_image_bytes
from app.services.ingestion.parser import SourceBlock

SCANNED_CHAR_THRESHOLD = 40
MIN_IMAGE_DIMENSION_PX = 24


@dataclass
class RawExtractedImage:
    temp_id: str
    filename: str
    png_bytes: bytes
    page_number: int
    width: int
    height: int
    source_location: str


@dataclass
class RawDocumentExtraction:
    page_count: int
    blocks: list[SourceBlock] = field(default_factory=list)
    pages: list[ExtractedPageSummary] = field(default_factory=list)
    tables: list[ExtractedTableDraft] = field(default_factory=list)
    images: list[RawExtractedImage] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    ocr_used: bool = False
    ocr_confidences: list[float] = field(default_factory=list)


def _to_png_bytes(raw_bytes: bytes) -> tuple[bytes, int, int] | None:
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            width, height = img.size
            if width < MIN_IMAGE_DIMENSION_PX or height < MIN_IMAGE_DIMENSION_PX:
                return None
            out = io.BytesIO()
            img.convert("RGB").save(out, format="PNG")
            return out.getvalue(), width, height
    except Exception:
        return None


def extract_pdf(pdf_bytes: bytes) -> RawDocumentExtraction:
    """Extract text, layout, tables, embedded images, and OCR scanned pages via PyMuPDF."""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Corrupted or unreadable PDF file: {exc}") from exc

    if doc.is_encrypted:
        doc.close()
        raise ValueError("Password-protected PDFs are not supported. Upload an unlocked PDF.")

    extraction = RawDocumentExtraction(page_count=len(doc))
    tesseract_ready = is_tesseract_available()
    seen_xrefs: set[int] = set()

    try:
        for page_index in range(len(doc)):
            page = doc[page_index]
            page_num = page_index + 1

            # Sort text blocks top-to-bottom, left-to-right for reading order.
            raw_blocks = page.get_text("blocks") or []
            text_blocks = [
                b for b in raw_blocks if len(b) >= 7 and b[6] == 0 and (b[4] or "").strip()
            ]
            text_blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))

            selectable_text = "\n".join(b[4].strip() for b in text_blocks)
            char_count = len("".join(selectable_text.split()))

            # Detect embedded images on the page.
            page_images = page.get_images(full=True) or []
            extracted_img_count = 0
            for img_info in page_images:
                xref = img_info[0]
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    base_img = doc.extract_image(xref)
                    raw_img_bytes = base_img.get("image")
                except Exception:
                    extraction.warnings.append(f"Page {page_num}: could not extract an embedded image.")
                    continue
                if not raw_img_bytes:
                    continue
                converted = _to_png_bytes(raw_img_bytes)
                if not converted:
                    continue
                png_bytes, width, height = converted
                extracted_img_count += 1
                extraction.images.append(
                    RawExtractedImage(
                        temp_id=f"img_{uuid4().hex[:10]}",
                        filename=f"page_{page_num}_img_{extracted_img_count}.png",
                        png_bytes=png_bytes,
                        page_number=page_num,
                        width=width,
                        height=height,
                        source_location=f"Page {page_num}, Image {extracted_img_count}",
                    )
                )

            # Extract structured tables if supported by PyMuPDF version.
            page_table_count = 0
            if hasattr(page, "find_tables"):
                try:
                    found_tables = page.find_tables()
                    for tbl in getattr(found_tables, "tables", []) or []:
                        rows = [
                            [("" if cell is None else str(cell).strip()) for cell in row]
                            for row in (tbl.extract() or [])
                        ]
                        if rows:
                            page_table_count += 1
                            extraction.tables.append(
                                ExtractedTableDraft(page_number=page_num, rows=rows)
                            )
                except Exception:
                    extraction.warnings.append(f"Page {page_num}: table extraction skipped due to layout error.")

            is_scanned = char_count < SCANNED_CHAR_THRESHOLD and (
                len(page_images) > 0 or char_count == 0
            )
            page_ocr_used = False
            page_ocr_conf: float | None = None
            page_warning: str | None = None

            if is_scanned:
                if tesseract_ready:
                    pix = page.get_pixmap(dpi=250)
                    ocr_res = run_ocr_on_image_bytes(pix.tobytes("png"))
                    page_ocr_used = True
                    extraction.ocr_used = True
                    page_ocr_conf = ocr_res.confidence
                    if ocr_res.confidence is not None:
                        extraction.ocr_confidences.append(ocr_res.confidence)
                    if ocr_res.warning:
                        page_warning = ocr_res.warning
                        extraction.warnings.append(f"Page {page_num}: {ocr_res.warning}")
                    if ocr_res.text.strip():
                        extraction.blocks.append(
                            SourceBlock(
                                text=ocr_res.text,
                                page_number=page_num,
                                stem_source="ocr",
                                ocr_confidence=ocr_res.confidence,
                                source_location=f"Page {page_num} (OCR)",
                            )
                        )
                        char_count = len("".join(ocr_res.text.split()))
                else:
                    page_warning = (
                        "Scanned or image-based page detected, but Tesseract OCR is not installed on the server."
                    )
                    extraction.warnings.append(f"Page {page_num}: {page_warning}")
                    if selectable_text.strip():
                        extraction.blocks.append(
                            SourceBlock(
                                text=selectable_text,
                                page_number=page_num,
                                stem_source="pdf_text",
                                source_location=f"Page {page_num}",
                            )
                        )
            else:
                extraction.blocks.append(
                    SourceBlock(
                        text=selectable_text,
                        page_number=page_num,
                        stem_source="pdf_text",
                        source_location=f"Page {page_num}",
                    )
                )

            extraction.pages.append(
                ExtractedPageSummary(
                    page_number=page_num,
                    char_count=char_count,
                    is_scanned=is_scanned,
                    ocr_used=page_ocr_used,
                    ocr_confidence=page_ocr_conf,
                    image_count=extracted_img_count,
                    table_count=page_table_count,
                    warning=page_warning,
                )
            )
    finally:
        doc.close()

    return extraction
