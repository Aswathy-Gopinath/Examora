import io

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.auth import ProfileSummary
from app.services.accessibility.analyzer import evaluate_exam_accessibility
from app.services.accessibility.color_check import (
    analyze_image_color_safety,
    wcag_contrast_ratio,
)
from app.services.accessibility import service as acc_service

client = TestClient(app)


def _user(role: str) -> AuthenticatedUser:
    profile = ProfileSummary(
        id="00000000-0000-0000-0000-000000000060",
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


def _make_colored_diagram() -> bytes:
    img = Image.new("RGB", (120, 120), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 20, 55, 100], fill=(220, 20, 20))
    draw.rectangle([65, 20, 110, 100], fill=(20, 180, 40))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_mono_diagram() -> bytes:
    img = Image.new("RGB", (120, 120), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 100, 100], outline=(0, 0, 0), width=4)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_clean_exam_scores_100_and_is_publish_eligible():
    out = evaluate_exam_accessibility(
        exam={
            "id": "ex-1",
            "title": "Clean Exam",
            "instructions": "Answer all questions within 60 minutes.",
            "publish_threshold": 98.0,
        },
        questions=[
            {"id": "q1", "order_index": 0, "question_type": "mcq", "stem_text": "Solve [[EQ_1]] for x.", "stem_source": "manual"},
        ],
        options_by_q={
            "q1": [
                {"id": "o1", "label": "A", "option_text": "x = 2"},
                {"id": "o2", "label": "B", "option_text": "x = 3"},
            ]
        },
        keys_by_q={"q1": {"correct_option_id": "o1"}},
        images_by_q={
            "q1": [
                {
                    "id": "img1",
                    "alt_text_short": "Simple balance scale",
                    "description_detailed": "A monochrome balance scale showing equal weights on both sides labeled A and B.",
                    "verification_status": "verified",
                    "color_safety_status": "safe",
                }
            ]
        },
        equations_by_q={
            "q1": [
                {
                    "id": "eq1",
                    "position_token": "[[EQ_1]]",
                    "latex_source": "2x = 4",
                    "speech_text": "two x equals four",
                    "verification_status": "verified",
                    "compile_error": None,
                }
            ]
        },
        files=[],
        assigned_students=[
            {"student_id": "s1", "full_name": "Asha", "roll_number": "CS1", "blindness_type": "totally_blind"}
        ],
    )
    assert out.overall_score == 100.0
    assert out.critical_issue_count == 0
    assert out.publish_eligible is True
    assert out.student_readiness[0].readiness_score == 100.0


def test_unverified_ai_image_missing_key_and_color_wording_block_publish():
    out = evaluate_exam_accessibility(
        exam={"id": "ex-2", "title": "Draft", "instructions": "Read carefully.", "publish_threshold": 97.0},
        questions=[
            {
                "id": "q1",
                "order_index": 0,
                "question_type": "mcq",
                "stem_text": "Look at the red curve and evaluate \\frac{1}{2}.",
                "stem_source": "manual",
            }
        ],
        options_by_q={"q1": [{"id": "o1", "label": "A", "option_text": "0.5"}, {"id": "o2", "label": "B", "option_text": "1"}]},
        keys_by_q={},
        images_by_q={
            "q1": [
                {
                    "id": "img1",
                    "alt_text_short": "Graph",
                    "description_detailed": "AI draft description of a red and green graph comparing two functions.",
                    "verification_status": "ai_draft",
                    "color_safety_status": "confirmed_issue",
                }
            ]
        },
        equations_by_q={},
        files=[],
        assigned_students=[
            {"student_id": "s1", "full_name": "Ravi", "roll_number": "CS2", "blindness_type": "colorblind_deuteranopia"},
            {"student_id": "s2", "full_name": "Meera", "roll_number": "CS3", "blindness_type": "totally_blind"},
        ],
    )
    assert out.publish_eligible is False
    assert out.critical_issue_count >= 2
    assert any("not faculty-verified" in i.title for i in out.issues)
    assert any("missing correct answer key" in i.title for i in out.issues)
    assert any("Raw LaTeX" in i.title for i in out.issues)
    assert any("colour-only" in i.title for i in out.issues)
    assert all(s.blocking_issues_count >= 1 for s in out.student_readiness)


def test_color_safety_simulation_and_wcag_contrast():
    colored = analyze_image_color_safety(_make_colored_diagram())
    assert colored.possible_color_reliance is True
    assert len(colored.affected_subtypes) >= 1

    mono = analyze_image_color_safety(_make_mono_diagram())
    assert mono.possible_color_reliance is False

    assert wcag_contrast_ratio((0, 0, 0), (255, 255, 255)) == 21.0
    assert wcag_contrast_ratio((200, 200, 200), (255, 255, 255)) < 4.5


def test_accessibility_endpoints_enforce_auth_and_roles():
    for method, path in [
        ("POST", "/api/v1/faculty/exams/ex-1/accessibility/analyze"),
        ("GET", "/api/v1/faculty/exams/ex-1/accessibility/latest"),
        ("GET", "/api/v1/faculty/exams/ex-1/accessibility/history"),
        ("POST", "/api/v1/faculty/exams/ex-1/publish"),
    ]:
        assert client.request(method, path).status_code == 401

    app.dependency_overrides[get_current_user] = lambda: _user("student")
    try:
        assert client.post("/api/v1/faculty/exams/ex-1/accessibility/analyze").status_code == 403
        assert client.post("/api/v1/faculty/exams/ex-1/publish").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_publish_rejects_when_report_ineligible(monkeypatch):
    from app.schemas.accessibility import AccessibilityReportResponse

    fake_report = AccessibilityReportResponse(
        report_id="rep-1",
        exam_id="ex-1",
        exam_title="Demo",
        overall_score=85.0,
        publish_threshold=97.0,
        critical_issue_count=1,
        publish_eligible=False,
        validation_status="blocked_critical",
    )
    monkeypatch.setattr(acc_service, "run_exam_accessibility_analysis", lambda *_a: fake_report)

    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        resp = client.post("/api/v1/faculty/exams/ex-1/publish")
        assert resp.status_code == 422
        assert "cannot be published" in resp.json()["detail"]["message"]
    finally:
        app.dependency_overrides.clear()
