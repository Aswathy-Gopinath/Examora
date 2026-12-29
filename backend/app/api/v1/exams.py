from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.core.security import AuthenticatedUser, require_roles
from app.schemas.exams import (
    CreateExamRequest,
    EquationInput,
    ExamDetailResponse,
    ExamFileItem,
    ExamListItem,
    QuestionEquationItem,
    QuestionImageItem,
    QuestionInput,
    ReorderQuestionsRequest,
    UpdateExamRequest,
    UpdateImageDescriptionRequest,
)
from app.services.exams import (
    archive_exam,
    create_exam,
    create_question,
    create_question_equation,
    delete_draft_exam,
    delete_question,
    delete_question_equation,
    delete_question_image,
    delete_source_paper,
    get_exam_detail,
    list_faculty_exams,
    reorder_questions,
    restore_exam_to_draft,
    update_exam,
    update_question,
    update_question_image_description,
    upload_question_image,
    upload_source_paper,
)

router = APIRouter(prefix="/faculty/exams", tags=["faculty-exams"])


@router.get("", response_model=list[ExamListItem], summary="List faculty examinations")
async def get_exams(
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> list[ExamListItem]:
    return list_faculty_exams(current_user)


@router.post(
    "",
    response_model=ExamDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new draft examination",
)
async def post_exam(
    payload: CreateExamRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return create_exam(current_user, payload)


@router.get("/{exam_id}", response_model=ExamDetailResponse, summary="Get examination details and questions")
async def get_exam(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return get_exam_detail(current_user, exam_id)


@router.patch("/{exam_id}", response_model=ExamDetailResponse, summary="Update examination details and schedule")
async def patch_exam(
    exam_id: str,
    payload: UpdateExamRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return update_exam(current_user, exam_id, payload)


@router.post("/{exam_id}/draft", response_model=ExamDetailResponse, summary="Save examination as draft")
async def mark_draft(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return restore_exam_to_draft(current_user, exam_id)


@router.post("/{exam_id}/archive", response_model=ExamDetailResponse, summary="Archive examination")
async def post_archive(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return archive_exam(current_user, exam_id)


@router.delete("/{exam_id}", summary="Delete a draft examination")
async def remove_exam(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> dict[str, str]:
    return delete_draft_exam(current_user, exam_id)


@router.post(
    "/{exam_id}/files",
    response_model=ExamFileItem,
    status_code=status.HTTP_201_CREATED,
    summary="Upload PDF, DOC, or DOCX question paper",
)
async def post_source_paper(
    exam_id: str,
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamFileItem:
    return await upload_source_paper(current_user, exam_id, file)


@router.delete("/{exam_id}/files/{file_id}", summary="Delete an uploaded source paper")
async def remove_source_paper(
    exam_id: str,
    file_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> dict[str, str]:
    return delete_source_paper(current_user, exam_id, file_id)


@router.post(
    "/{exam_id}/questions",
    response_model=ExamDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a question (MCQ or descriptive)",
)
async def post_question(
    exam_id: str,
    payload: QuestionInput,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return create_question(current_user, exam_id, payload)


@router.post(
    "/{exam_id}/questions/reorder",
    response_model=ExamDetailResponse,
    summary="Reorder questions in an examination",
)
async def post_reorder_questions(
    exam_id: str,
    payload: ReorderQuestionsRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return reorder_questions(current_user, exam_id, payload.question_ids)


@router.patch(
    "/questions/{question_id}",
    response_model=ExamDetailResponse,
    summary="Edit a question",
)
async def patch_question(
    question_id: str,
    payload: QuestionInput,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return update_question(current_user, question_id, payload)


@router.delete(
    "/questions/{question_id}",
    response_model=ExamDetailResponse,
    summary="Delete a question",
)
async def remove_question(
    question_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ExamDetailResponse:
    return delete_question(current_user, question_id)


@router.post(
    "/questions/{question_id}/images",
    response_model=QuestionImageItem,
    status_code=status.HTTP_201_CREATED,
    summary="Upload an image, chart, or diagram for a question",
)
async def post_question_image(
    question_id: str,
    file: UploadFile = File(...),
    alt_text_short: str | None = Form(default=None),
    description_detailed: str | None = Form(default=None),
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> QuestionImageItem:
    return await upload_question_image(
        current_user, question_id, file, alt_text_short, description_detailed
    )


@router.patch("/images/{image_id}", summary="Update a question image description")
async def patch_image(
    image_id: str,
    payload: UpdateImageDescriptionRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> dict[str, str]:
    return update_question_image_description(current_user, image_id, payload)


@router.delete("/images/{image_id}", summary="Delete a question image")
async def remove_image(
    image_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> dict[str, str]:
    return delete_question_image(current_user, image_id)


@router.post(
    "/questions/{question_id}/equations",
    response_model=QuestionEquationItem,
    status_code=status.HTTP_201_CREATED,
    summary="Add a LaTeX equation to a question",
)
async def post_equation(
    question_id: str,
    payload: EquationInput,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> QuestionEquationItem:
    return create_question_equation(current_user, question_id, payload)


@router.delete("/equations/{equation_id}", summary="Delete a question equation")
async def remove_equation(
    equation_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> dict[str, str]:
    return delete_question_equation(current_user, equation_id)
