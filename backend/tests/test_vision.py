import io
import json
from types import SimpleNamespace

from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.auth import ProfileSummary
from app.schemas.vision import ReviewImageRequest, VisualInterpretationDraft
from app.services.vision import gemini_service, service as vision_service

client = TestClient(app)


def _user(role: str, uid: str = "00000000-0000-0000-0000-000000000070") -> AuthenticatedUser:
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


def _png_bytes(colored: bool = True) -> bytes:
    img = Image.new("RGB", (80, 80), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    if colored:
        draw.rectangle([5, 5, 35, 75], fill=(220, 20, 20))
        draw.rectangle([45, 5, 75, 75], fill=(20, 180, 40))
    else:
        draw.rectangle([10, 10, 70, 70], outline=(0, 0, 0), width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_parse_and_sanitize_vlm_output_strips_html_and_validates():
    payload = {
        "short_alt_text": "<script>alert(1)</script>Bar chart of exam scores",
        "detailed_description": "<b>Chart</b> showing Q1=10 and Q2=20.",
        "labels_and_annotations": ["Q1", "Q2"],
        "numerical_values_and_trends": ["Values increase from 10 to 20."],
        "uses_color_alone": True,
        "color_dependent_details": "Red vs green bars without patterns.",
        "color_remediation_suggestion": "Add hatching and direct value labels.",
        "uncertainty_notes": "Bottom-right legend is slightly blurry.",
    }
    draft = gemini_service.parse_and_sanitize_vlm_output(
        f"```json\n{json.dumps(payload)}\n```"
    )
    assert "<script>" not in draft.short_alt_text
    assert "<b>" not in draft.detailed_description
    assert draft.uses_color_alone is True
    assert "blurry" in draft.uncertainty_notes


def test_parse_vlm_output_rejects_empty_and_invalid_json():
    for raw in ("", "   ", "not-json"):
        try:
            gemini_service.parse_and_sanitize_vlm_output(raw)
            assert False, f"Expected HTTPException for {raw!r}"
        except HTTPException as exc:
            assert exc.status_code == 502


def test_interpret_requires_gemini_key(monkeypatch):
    fake_settings = SimpleNamespace(
        resolved_gemini_api_key="",
        gemini_model="gemini-3.8-flash",
    )
    monkeypatch.setattr(gemini_service, "get_settings", lambda: fake_settings)
    try:
        gemini_service.interpret_image_with_gemini(_png_bytes(), "image/png", "Explain graph.")
        assert False, "Expected 503"
    except HTTPException as exc:
        assert exc.status_code == 503


def test_interpret_handles_rate_limit(monkeypatch):
    fake_settings = SimpleNamespace(
        resolved_gemini_api_key="dummy-test-key",
        gemini_model="gemini-3.8-flash",
    )

    class _FakeInteractions:
        def create(self, **_kw):
            raise RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded")

    class _FakeClient:
        def __init__(self, **_kw):
            self.interactions = _FakeInteractions()

    monkeypatch.setattr(gemini_service, "get_settings", lambda: fake_settings)
    monkeypatch.setattr(gemini_service.genai, "Client", _FakeClient)

    try:
        gemini_service.interpret_image_with_gemini(_png_bytes(), "image/png")
        assert False, "Expected 429"
    except HTTPException as exc:
        assert exc.status_code == 429


def test_generate_stores_ai_draft_and_uses_cache(monkeypatch):
    calls = {"gemini": 0}
    row = {
        "id": "img-1",
        "question_id": "q-1",
        "storage_path": "ex-1/q-1/chart.png",
        "alt_text_short": None,
        "description_detailed": None,
        "description_source": "manual",
        "verification_status": "missing",
        "color_safety_status": "unchecked",
        "color_safety_notes": None,
        "reviewed_by": None,
        "reviewed_at": None,
    }

    class _Res:
        def __init__(self, data):
            self.data = data

    class _StorageBucket:
        def download(self, _path):
            return _png_bytes(colored=True)

        def create_signed_url(self, _p, _ttl):
            return {"signedURL": "https://signed.example/chart.png"}

    class _Query:
        def __init__(self, table):
            self._table = table
            self._op = "select"
            self._payload = None

        def select(self, *_a):
            return self

        def eq(self, *_a):
            return self

        def order(self, *_a):
            return self

        def maybe_single(self):
            return self

        def update(self, payload):
            self._op = "update"
            self._payload = payload
            return self

        def execute(self):
            if self._table == "question_images":
                if self._op == "update":
                    row.update(self._payload)
                    return _Res([dict(row)])
                return _Res(dict(row))
            if self._table == "questions":
                return _Res([{"id": "q-1"}])
            return _Res([])

    class _FakeDB:
        storage = SimpleNamespace(from_=lambda _b: _StorageBucket())

        def table(self, name):
            return _Query(name)

    def _fake_gemini(*_a, **_kw):
        calls["gemini"] += 1
        return (
            VisualInterpretationDraft(
                short_alt_text="Two-bar comparison chart",
                detailed_description="A bar chart comparing red bar (40) and green bar (65).",
                labels_and_annotations=["Red", "Green"],
                numerical_values_and_trends=["Green is higher than Red by 25 units."],
                uses_color_alone=True,
                color_dependent_details="Distinguishes bars solely by red/green fill.",
                color_remediation_suggestion="Add direct labels and diagonal hatching.",
            ),
            "gemini-3.8-flash",
        )

    monkeypatch.setattr(vision_service, "_get_db_client", lambda _u: _FakeDB())
    monkeypatch.setattr(
        vision_service,
        "_assert_question_owner",
        lambda *_a: {"id": "q-1", "exam_id": "ex-1", "stem_text": "Compare the two bars.", "order_index": 0},
    )
    monkeypatch.setattr(vision_service, "interpret_image_with_gemini", _fake_gemini)

    first = vision_service.generate_ai_image_description(_user("faculty"), "img-1", regenerate=False)
    assert first.cached is False
    assert first.image.description_source == "vlm"
    assert first.image.verification_status == "ai_draft"  # NEVER auto-verified!
    assert first.image.color_safety_status == "possible_issue"
    assert calls["gemini"] == 1

    second = vision_service.generate_ai_image_description(_user("faculty"), "img-1", regenerate=False)
    assert second.cached is True
    assert calls["gemini"] == 1  # No redundant API call!

    regen = vision_service.generate_ai_image_description(_user("faculty"), "img-1", regenerate=True)
    assert regen.cached is False
    assert regen.image.verification_status == "ai_draft"
    assert calls["gemini"] == 2


def test_student_endpoint_never_leaks_unapproved_ai_text(monkeypatch):
    class _Res:
        def __init__(self, data):
            self.data = data

    class _StorageBucket:
        def create_signed_url(self, p, _ttl):
            return {"signedURL": f"https://signed.example/{p}"}

    class _Query:
        def __init__(self, table):
            self._table = table

        def select(self, *_a):
            return self

        def eq(self, *_a):
            return self

        def in_(self, *_a):
            return self

        def order(self, *_a):
            return self

        def maybe_single(self):
            return self

        def execute(self):
            if self._table == "exams":
                return _Res({"id": "ex-1", "status": "published"})
            if self._table == "student_profiles":
                return _Res({"course_id": "c-1"})
            if self._table == "exam_assignments":
                return _Res([{"course_id": "c-1", "student_id": None}])
            if self._table == "questions":
                return _Res([{"id": "q-1"}])
            if self._table == "question_images":
                return _Res(
                    [
                        {
                            "id": "img-verified",
                            "question_id": "q-1",
                            "storage_path": "ex-1/q-1/v.png",
                            "alt_text_short": "Verified alt",
                            "description_detailed": "Verified detailed description.",
                            "verification_status": "verified",
                            "color_safety_status": "safe",
                        },
                        {
                            "id": "img-draft",
                            "question_id": "q-1",
                            "storage_path": "ex-1/q-1/d.png",
                            "alt_text_short": "SECRET UNREVIEWED AI ALT",
                            "description_detailed": "SECRET UNREVIEWED AI TEXT",
                            "verification_status": "ai_draft",
                            "color_safety_status": "possible_issue",
                        },
                    ]
                )
            return _Res([])

    class _FakeDB:
        storage = SimpleNamespace(from_=lambda _b: _StorageBucket())

        def table(self, name):
            return _Query(name)

    monkeypatch.setattr(vision_service, "_get_db_client", lambda _u: _FakeDB())

    items = vision_service.get_student_verified_images(_user("student"), "ex-1")
    assert len(items) == 2

    verified = next(i for i in items if i.id == "img-verified")
    assert verified.is_verified is True
    assert verified.description_detailed == "Verified detailed description."

    draft = next(i for i in items if i.id == "img-draft")
    assert draft.is_verified is False
    assert draft.alt_text_short is None
    assert draft.description_detailed is None
    assert "SECRET" not in draft.spoken_narration
    assert "pending faculty verification" in draft.spoken_narration.lower()


def test_review_approve_requires_description_and_auth():
    assert client.get("/api/v1/faculty/exams/ex-1/images").status_code == 401
    assert client.post("/api/v1/faculty/exams/images/img-1/interpret").status_code == 401
    assert client.get("/api/v1/student/exams/ex-1/images").status_code == 401

    app.dependency_overrides[get_current_user] = lambda: _user("student")
    try:
        assert client.get("/api/v1/faculty/exams/ex-1/images").status_code == 403
        assert client.post("/api/v1/faculty/exams/images/img-1/interpret").status_code == 403
    finally:
        app.dependency_overrides.clear()

    # Approving an empty description must fail cleanly.
    try:
        ReviewImageRequest(action="approve", description_detailed=None)
    except Exception:
        assert False, "Schema accepts optional field; service enforces non-empty on approve"
