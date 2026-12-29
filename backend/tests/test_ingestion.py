import io

import fitz
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.auth import ProfileSummary
from app.schemas.ingestion import ApprovedQuestionInput, CommitExtractionRequest
from app.services.ingestion.docx_extractor import (
    convert_doc_to_docx,
    extract_docx,
    is_libreoffice_available,
)
from app.services.ingestion.ocr import is_tesseract_available, run_ocr_on_image_bytes
from app.services.ingestion.parser import parse_blocks_into_questions
from app.services.ingestion.pdf_extractor import extract_pdf
from app.services.ingestion import pipeline as pipeline_service

client = TestClient(app)


def _make_png_bytes(width: int = 80, height: int = 60) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(40, 90, 160)).save(buf, format="PNG")
    return buf.getvalue()


def _make_user(role: str, uid: str = "00000000-0000-0000-0000-000000000050") -> AuthenticatedUser:
    profile = ProfileSummary(
        id=uid,
        role=role,  # type: ignore[arg-type]
        full_name="Test User",
        email=f"{role}@examora.test",
        is_active=True,
        must_change_password=False,
    )
    return AuthenticatedUser(
        id=profile.id,
        email=profile.email,
        role=profile.role,
        access_token="token",
        profile=profile,
    )


def test_multipage_text_pdf_extraction_and_parsing():
    doc = fitz.open()
    p1 = doc.new_page()
    p1.insert_text(
        (72, 72),
        "PART A\n"
        "Q1. What is the time complexity of binary search? [2 marks]\n"
        "A) O(1)\n"
        "B) O(log n)\n"
        "C) O(n)\n"
        "D) O(n log n)\n",
    )
    p2 = doc.new_page()
    p2.insert_text(
        (72, 72),
        "Q2. Simplify $\\frac{x^2 - 1}{x - 1}$ and explain your steps. [10 marks]\n",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    raw = extract_pdf(pdf_bytes)
    assert raw.page_count == 2
    assert len(raw.pages) == 2
    assert all(not p.is_scanned for p in raw.pages)

    parsed = parse_blocks_into_questions(raw.blocks)
    assert "PART A" in parsed.headings
    assert len(parsed.questions) == 2
    q1, q2 = parsed.questions
    assert q1.question_type == "mcq"
    assert q1.marks == 2.0
    assert [o.label for o in q1.options] == ["A", "B", "C", "D"]
    assert q2.question_type == "descriptive"
    assert q2.marks == 10.0
    assert q2.page_number == 2
    assert any("\\frac" in eq.latex_source for eq in q2.equations)


def test_pdf_with_embedded_image_and_table():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Q1. Refer to the diagram and table below. [5 marks]")
    page.insert_image(fitz.Rect(50, 80, 180, 170), stream=_make_png_bytes())

    # Draw a simple 2x2 grid table with visible borders.
    shape = page.new_shape()
    for y in (200, 230, 260):
        shape.draw_line((50, y), (250, y))
    for x in (50, 150, 250):
        shape.draw_line((x, 200), (x, 260))
    shape.finish(color=(0, 0, 0), width=1)
    shape.commit()
    page.insert_text((60, 220), "Key")
    page.insert_text((160, 220), "Value")
    page.insert_text((60, 250), "Alpha")
    page.insert_text((160, 250), "42")

    pdf_bytes = doc.tobytes()
    doc.close()

    raw = extract_pdf(pdf_bytes)
    assert len(raw.images) == 1
    assert raw.images[0].width == 80
    assert raw.images[0].height == 60
    assert raw.pages[0].image_count == 1
    assert len(raw.tables) >= 1


def test_scanned_pdf_detection_and_ocr_fallback():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(50, 50, 400, 300), stream=_make_png_bytes(350, 250))
    pdf_bytes = doc.tobytes()
    doc.close()

    raw = extract_pdf(pdf_bytes)
    assert raw.pages[0].is_scanned is True
    if not is_tesseract_available():
        assert raw.ocr_used is False
        assert any("Tesseract OCR" in w for w in raw.warnings)
    else:
        assert raw.ocr_used is True


def test_corrupted_pdf_raises_value_error():
    try:
        extract_pdf(b"not a real pdf stream")
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "PDF" in str(exc)


def test_docx_extraction_with_text_table_and_image():
    doc = Document()
    doc.add_paragraph("SECTION I")
    doc.add_paragraph("1. Define deadlock in operating systems. [4 marks]")
    doc.add_picture(io.BytesIO(_make_png_bytes(100, 80)))
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Process"
    tbl.cell(0, 1).text = "State"
    tbl.cell(1, 0).text = "P1"
    tbl.cell(1, 1).text = "Waiting"

    buf = io.BytesIO()
    doc.save(buf)

    raw, _omml = extract_docx(buf.getvalue())
    assert len(raw.images) == 1
    assert len(raw.tables) == 1
    assert raw.tables[0].rows[0] == ["Process", "State"]

    parsed = parse_blocks_into_questions(raw.blocks)
    assert "SECTION I" in parsed.headings
    assert len(parsed.questions) == 1
    assert parsed.questions[0].marks == 4.0
    assert parsed.questions[0].stem_source == "docx_text"


def test_corrupted_docx_raises_value_error():
    try:
        extract_docx(b"corrupted zip bytes")
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "DOCX" in str(exc)


def test_legacy_doc_reports_missing_libreoffice_cleanly():
    if not is_libreoffice_available():
        try:
            convert_doc_to_docx(b"fake doc")
            assert False, "Expected ValueError"
        except ValueError as exc:
            assert "LibreOffice" in str(exc)


def test_ocr_reports_missing_binary_without_fake_text():
    if not is_tesseract_available():
        res = run_ocr_on_image_bytes(_make_png_bytes())
        assert res.text == ""
        assert res.low_confidence is True
        assert res.warning is not None


def test_ingestion_endpoints_enforce_auth_and_roles():
    assert client.get("/api/v1/faculty/exams/ingestion/capabilities").status_code == 401
    assert client.post("/api/v1/faculty/exams/ex-1/files/f-1/extract").status_code == 401

    app.dependency_overrides[get_current_user] = lambda: _make_user("student")
    try:
        assert client.get("/api/v1/faculty/exams/ingestion/capabilities").status_code == 403
        assert client.post("/api/v1/faculty/exams/ex-1/files/f-1/extract").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_commit_skips_duplicate_questions(monkeypatch):
    inserted: list[dict] = []

    class _Res:
        def __init__(self, data):
            self.data = data

    class _Query:
        def __init__(self, table_name):
            self._table = table_name
            self._op = "select"

        def select(self, *_a):
            return self

        def eq(self, *_a):
            return self

        def in_(self, *_a):
            return self

        def order(self, *_a):
            return self

        def insert(self, payload):
            self._op = "insert"
            self._payload = payload
            return self

        def upsert(self, payload, **_kw):
            self._op = "upsert"
            self._payload = payload
            return self

        def execute(self):
            if self._table == "questions" and self._op == "select":
                return _Res(
                    [
                        {
                            "id": "q-existing",
                            "stem_text": "What is RAM?",
                            "question_type": "descriptive",
                            "order_index": 0,
                        }
                    ]
                )
            if self._table == "questions" and self._op == "insert":
                inserted.append(self._payload)
                return _Res([{"id": "q-new"}])
            return _Res([])

    class _FakeDB:
        def table(self, name):
            return _Query(name)

    monkeypatch.setattr(pipeline_service, "_get_db_client", lambda _u: _FakeDB())
    monkeypatch.setattr(pipeline_service, "_assert_exam_owner", lambda *_a: {"id": "ex-1"})

    payload = CommitExtractionRequest(
        replace_existing_extracted=False,
        questions=[
            ApprovedQuestionInput(question_type="descriptive", stem_text="  what   is RAM? ", marks=2),
            ApprovedQuestionInput(question_type="descriptive", stem_text="Explain virtual memory.", marks=5),
        ],
    )
    res = pipeline_service.commit_extracted_questions(_make_user("faculty"), "ex-1", "f-1", payload)
    assert res.inserted_questions == 1
    assert res.skipped_duplicates == 1
    assert len(inserted) == 1
