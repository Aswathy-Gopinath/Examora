from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, require_roles
from app.schemas.ingestion import (
    CommitExtractionRequest,
    CommitExtractionResponse,
    ExtractionPreviewResponse,
    IngestionCapabilitiesResponse,
)
from app.services.ingestion.docx_extractor import is_libreoffice_available
from app.services.ingestion.ocr import is_tesseract_available
from app.services.ingestion.pipeline import (
    commit_extracted_questions,
    extract_exam_source_file,
)

router = APIRouter(prefix="/faculty/exams", tags=["document-ingestion"])


@router.get(
    "/ingestion/capabilities",
    response_model=IngestionCapabilitiesResponse,
    summary="Check available server OCR and DOC conversion binaries",
)
async def get_capabilities(
    _current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> IngestionCapabilitiesResponse:
    return IngestionCapabilitiesResponse(
        tesseract_available=is_tesseract_available(),
        libreoffice_available=is_libreoffice_available(),
        supported_types=["pdf", "docx", "doc"],
    )


@router.post(
    "/{exam_id}/files/{file_id}/extract",
    response_model=ExtractionPreviewResponse,
    summary="Run PyMuPDF / DOCX / Tesseract extraction for faculty review",
)
async def post_extract_file(
    exam_id: str,
    file_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExtractionPreviewResponse:
    return extract_exam_source_file(current_user, exam_id, file_id)


@router.post(
    "/{exam_id}/files/{file_id}/commit",
    response_model=CommitExtractionResponse,
    summary="Save faculty-approved extracted questions into the exam",
)
async def post_commit_extracted(
    exam_id: str,
    file_id: str,
    payload: CommitExtractionRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> CommitExtractionResponse:
    return commit_extracted_questions(current_user, exam_id, file_id, payload)
