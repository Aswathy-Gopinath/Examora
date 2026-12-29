import io
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import Image

from app.core.config import get_settings
from app.schemas.ingestion import (
    ExtractedEquationDraft,
    ExtractedPageSummary,
    ExtractedTableDraft,
)
from app.services.ingestion.parser import SourceBlock
from app.services.ingestion.pdf_extractor import (
    MIN_IMAGE_DIMENSION_PX,
    RawDocumentExtraction,
    RawExtractedImage,
)

_WINDOWS_LIBREOFFICE_PATHS = (
    Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
    Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
)

_MATH_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_DRAWING_BLIP_TAG = qn("a:blip")
_EMBED_ATTR = qn("r:embed")


def resolve_libreoffice_cmd() -> str | None:
    configured = get_settings().libreoffice_cmd.strip()
    if configured and Path(configured).is_file():
        return configured
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    for candidate in _WINDOWS_LIBREOFFICE_PATHS:
        if candidate.is_file():
            return str(candidate)
    return None


def is_libreoffice_available() -> bool:
    return bool(resolve_libreoffice_cmd())


def convert_doc_to_docx(doc_bytes: bytes) -> bytes:
    """Convert legacy .doc bytes to .docx using headless LibreOffice."""
    cmd = resolve_libreoffice_cmd()
    if not cmd:
        raise ValueError(
            "Legacy .doc conversion requires LibreOffice (soffice) on the server. "
            "Install LibreOffice (or set LIBREOFFICE_CMD in backend/.env), or upload the paper as .docx or .pdf."
        )

    with tempfile.TemporaryDirectory() as tmpdir:
        src = Path(tmpdir) / "input.doc"
        src.write_bytes(doc_bytes)
        proc = subprocess.run(
            [cmd, "--headless", "--convert-to", "docx", "--outdir", tmpdir, str(src)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        out = Path(tmpdir) / "input.docx"
        if proc.returncode != 0 or not out.is_file():
            raise ValueError(
                f"LibreOffice failed to convert .doc file: {proc.stderr.strip() or proc.stdout.strip() or 'unknown error'}"
            )
        return out.read_bytes()


def _extract_omml_equations(paragraph_elem) -> list[ExtractedEquationDraft]:
    equations: list[ExtractedEquationDraft] = []
    for math_el in paragraph_elem.iter():
        if math_el.tag in (f"{_MATH_NS}oMath", f"{_MATH_NS}oMathPara"):
            text_parts = [el.text for el in math_el.iter() if el.tag == f"{_MATH_NS}t" and el.text]
            expr = "".join(text_parts).strip()
            if expr:
                equations.append(
                    ExtractedEquationDraft(
                        position_token=f"[[EQ_{len(equations) + 1}]]",
                        latex_source=expr,
                        source_type="docx_omml",
                    )
                )
    return equations


def _iter_body_items(doc: Document):
    """Yield Paragraph and Table objects in exact XML reading order."""
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield Table(child, doc)


def extract_docx(docx_bytes: bytes) -> tuple[RawDocumentExtraction, list[ExtractedEquationDraft]]:
    """Extract ordered paragraphs, tables, embedded images, and OMML math from a DOCX file."""
    try:
        doc = Document(io.BytesIO(docx_bytes))
    except Exception as exc:
        raise ValueError(f"Corrupted or unreadable DOCX file: {exc}") from exc

    extraction = RawDocumentExtraction(page_count=1)
    detected_equations: list[ExtractedEquationDraft] = []
    seen_rids: set[str] = set()
    total_chars = 0
    img_idx = 0
    table_idx = 0

    for item in _iter_body_items(doc):
        if isinstance(item, Paragraph):
            text = (item.text or "").strip()
            omml_eqs = _extract_omml_equations(item._p)
            if omml_eqs:
                detected_equations.extend(omml_eqs)
                if not text:
                    text = " ".join(eq.latex_source for eq in omml_eqs)
            if text:
                total_chars += len("".join(text.split()))
                extraction.blocks.append(
                    SourceBlock(
                        text=text,
                        page_number=1,
                        stem_source="docx_text",
                        source_location="DOCX body",
                    )
                )

            # Extract inline images referenced by this paragraph.
            for blip in item._p.iter(_DRAWING_BLIP_TAG):
                rid = blip.get(_EMBED_ATTR)
                if not rid or rid in seen_rids:
                    continue
                part = doc.part.related_parts.get(rid)
                if part is None:
                    continue
                seen_rids.add(rid)
                try:
                    with Image.open(io.BytesIO(part.blob)) as img:
                        width, height = img.size
                        if width < MIN_IMAGE_DIMENSION_PX or height < MIN_IMAGE_DIMENSION_PX:
                            continue
                        buf = io.BytesIO()
                        img.convert("RGB").save(buf, format="PNG")
                        png_bytes = buf.getvalue()
                except Exception:
                    extraction.warnings.append("Could not decode an embedded DOCX image.")
                    continue
                img_idx += 1
                extraction.images.append(
                    RawExtractedImage(
                        temp_id=f"img_{uuid4().hex[:10]}",
                        filename=f"docx_img_{img_idx}.png",
                        png_bytes=png_bytes,
                        page_number=1,
                        width=width,
                        height=height,
                        source_location=f"DOCX Image {img_idx}",
                    )
                )

        elif isinstance(item, Table):
            rows = [
                [cell.text.strip().replace("\n", " ") for cell in row.cells]
                for row in item.rows
            ]
            if rows:
                table_idx += 1
                extraction.tables.append(
                    ExtractedTableDraft(page_number=1, rows=rows)
                )

    extraction.pages.append(
        ExtractedPageSummary(
            page_number=1,
            char_count=total_chars,
            is_scanned=False,
            ocr_used=False,
            ocr_confidence=None,
            image_count=img_idx,
            table_count=table_idx,
        )
    )
    return extraction, detected_equations
