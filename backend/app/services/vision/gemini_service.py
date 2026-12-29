import base64
import json
import re

from fastapi import HTTPException, status
from google import genai
from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.vision import VisualInterpretationDraft

MAX_INLINE_IMAGE_BYTES = 15 * 1024 * 1024  # Safe buffer below 20 MB inline limit

_RESPONSE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "short_alt_text": {
            "type": "string",
            "description": "Concise accessible alt text (max 180 chars).",
        },
        "detailed_description": {
            "type": "string",
            "description": (
                "Factual accessible narration communicating labels, relationships, "
                "numerical values, trends, and structure needed to answer the exam question."
            ),
        },
        "labels_and_annotations": {
            "type": "array",
            "items": {"type": "string"},
        },
        "numerical_values_and_trends": {
            "type": "array",
            "items": {"type": "string"},
        },
        "uses_color_alone": {
            "type": "boolean",
            "description": "True if distinguishing elements appears to rely on color alone.",
        },
        "color_dependent_details": {"type": "string"},
        "color_remediation_suggestion": {"type": "string"},
        "uncertainty_notes": {
            "type": "string",
            "description": "Any blurry, cropped, or illegible parts that could not be identified.",
        },
    },
    "required": [
        "short_alt_text",
        "detailed_description",
        "labels_and_annotations",
        "numerical_values_and_trends",
        "uses_color_alone",
    ],
}

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_CTRL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _sanitize_text(value: str, max_len: int) -> str:
    cleaned = _HTML_TAG_RE.sub("", value or "")
    cleaned = _CTRL_CHAR_RE.sub("", cleaned).strip()
    return cleaned[:max_len]


def _build_prompt(question_stem: str | None) -> str:
    context = f"\nQuestion context: {question_stem.strip()[:800]}" if question_stem else ""
    return (
        "You are assisting faculty in writing factual accessibility descriptions for an exam figure "
        "used by blind, low-vision, and colorblind students.\n"
        "STRICT RULES:\n"
        "1. Describe ONLY what is clearly visible in the image. Never invent numbers, labels, or facts.\n"
        "2. If text, axes, or symbols are blurry or illegible, say so explicitly in uncertainty_notes.\n"
        "3. Capture key labels, relationships, flow direction (for flowcharts/diagrams), axes, "
        "numerical values, and trends (for charts/graphs).\n"
        "4. Identify whether any distinction appears to rely on color alone (without patterns, shapes, or labels).\n"
        "5. Do not reveal or guess the answer to the exam question—only describe the visual facts.\n"
        "6. Output plain text only (no HTML or Markdown headings)."
        f"{context}"
    )


def parse_and_sanitize_vlm_output(raw_text: str | None) -> VisualInterpretationDraft:
    """Validate and sanitize raw JSON returned by Gemini Vision."""
    if not raw_text or not raw_text.strip():
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini API returned an empty response.",
        )

    cleaned_raw = raw_text.strip()
    if cleaned_raw.startswith("```"):
        cleaned_raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned_raw, flags=re.IGNORECASE).strip()

    try:
        parsed = json.loads(cleaned_raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini API returned invalid JSON for the visual description.",
        ) from exc

    if not isinstance(parsed, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini API returned an unexpected response structure.",
        )

    sanitized = {
        "short_alt_text": _sanitize_text(str(parsed.get("short_alt_text", "")), 300),
        "detailed_description": _sanitize_text(str(parsed.get("detailed_description", "")), 3000),
        "labels_and_annotations": [
            _sanitize_text(str(item), 200)
            for item in (parsed.get("labels_and_annotations") or [])
            if str(item).strip()
        ][:30],
        "numerical_values_and_trends": [
            _sanitize_text(str(item), 250)
            for item in (parsed.get("numerical_values_and_trends") or [])
            if str(item).strip()
        ][:30],
        "uses_color_alone": bool(parsed.get("uses_color_alone", False)),
        "color_dependent_details": _sanitize_text(
            str(parsed.get("color_dependent_details", "")), 1000
        ),
        "color_remediation_suggestion": _sanitize_text(
            str(parsed.get("color_remediation_suggestion", "")), 1000
        ),
        "uncertainty_notes": _sanitize_text(str(parsed.get("uncertainty_notes", "")), 1000),
    }

    try:
        return VisualInterpretationDraft(**sanitized)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini API response was missing required description fields.",
        ) from exc


def interpret_image_with_gemini(
    image_bytes: bytes,
    mime_type: str,
    question_stem: str | None = None,
) -> tuple[VisualInterpretationDraft, str]:
    """Call Gemini Interactions API with inline base64 image bytes and structured JSON output."""
    settings = get_settings()
    api_key = settings.resolved_gemini_api_key
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Gemini API is not configured. Add GEMINI_API_KEY in backend/.env "
                "and restart FastAPI."
            ),
        )

    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image file is empty.",
        )
    if len(image_bytes) > MAX_INLINE_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image exceeds the 15 MB inline limit for visual interpretation.",
        )

    model_name = settings.gemini_model.strip() or "gemini-3.8-flash"
    safe_mime = mime_type if mime_type in ("image/png", "image/jpeg", "image/webp") else "image/png"

    try:
        client = genai.Client(api_key=api_key)
        interaction = client.interactions.create(
            model=model_name,
            input=[
                {"type": "text", "text": _build_prompt(question_stem)},
                {
                    "type": "image",
                    "data": base64.b64encode(image_bytes).decode("utf-8"),
                    "mime_type": safe_mime,
                },
            ],
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": _RESPONSE_JSON_SCHEMA,
            },
        )
        raw_output = getattr(interaction, "output_text", None)
    except HTTPException:
        raise
    except Exception as exc:
        msg = str(exc)
        lower = msg.lower()
        if "429" in lower or "rate limit" in lower or "quota" in lower or "resource_exhausted" in lower:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Gemini API rate limit or quota reached. Please wait and try again.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini API call failed: {msg[:240]}",
        ) from exc

    draft = parse_and_sanitize_vlm_output(raw_output)
    return draft, model_name
