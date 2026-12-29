from fastapi import APIRouter, Depends, Query

from app.core.security import AuthenticatedUser, require_roles
from app.schemas.vision import (
    GenerateImageDescriptionResponse,
    ImageReviewItem,
    ReviewImageRequest,
    StudentVerifiedImageItem,
)
from app.services.vision.service import (
    generate_ai_image_description,
    get_student_verified_images,
    list_exam_images_for_review,
    review_image_description,
)

router = APIRouter(tags=["ai-visual-interpretation"])


@router.get(
    "/faculty/exams/{exam_id}/images",
    response_model=list[ImageReviewItem],
    summary="List all question images in an exam for AI description review",
)
async def get_exam_images(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> list[ImageReviewItem]:
    return list_exam_images_for_review(current_user, exam_id)


@router.post(
    "/faculty/exams/images/{image_id}/interpret",
    response_model=GenerateImageDescriptionResponse,
    summary="Generate (or return cached) Gemini AI visual description draft",
)
async def post_interpret_image(
    image_id: str,
    regenerate: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> GenerateImageDescriptionResponse:
    return generate_ai_image_description(current_user, image_id, regenerate=regenerate)


@router.patch(
    "/faculty/exams/images/{image_id}/review",
    response_model=ImageReviewItem,
    summary="Edit, approve (verify), or reject an image description",
)
async def patch_review_image(
    image_id: str,
    payload: ReviewImageRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ImageReviewItem:
    return review_image_description(current_user, image_id, payload)


@router.get(
    "/student/exams/{exam_id}/images",
    response_model=list[StudentVerifiedImageItem],
    summary="Get verified accessible image descriptions for an assigned published exam",
)
async def get_verified_student_images(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
) -> list[StudentVerifiedImageItem]:
    return get_student_verified_images(current_user, exam_id)
