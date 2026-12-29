import io

from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.auth import ProfileSummary
from app.services import exams as exams_service

client = TestClient(app)


def _user(role: str, user_id: str = "00000000-0000-0000-0000-000000000030") -> AuthenticatedUser:
    profile = ProfileSummary(
        id=user_id,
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


def test_exam_endpoints_require_auth():
    for method, path in [
        ("GET", "/api/v1/faculty/exams"),
        ("POST", "/api/v1/faculty/exams"),
        ("GET", "/api/v1/faculty/exams/ex-1"),
        ("PATCH", "/api/v1/faculty/exams/ex-1"),
        ("POST", "/api/v1/faculty/exams/ex-1/archive"),
        ("POST", "/api/v1/faculty/exams/ex-1/questions"),
        ("POST", "/api/v1/faculty/exams/ex-1/questions/reorder"),
    ]:
        assert client.request(method, path).status_code == 401


def test_student_forbidden_on_faculty_exam_endpoints():
    app.dependency_overrides[get_current_user] = lambda: _user("student")
    try:
        assert client.get("/api/v1/faculty/exams").status_code == 403
        assert (
            client.post(
                "/api/v1/faculty/exams",
                json={"title": "Midterm", "subject_id": "sub-1"},
            ).status_code
            == 403
        )
        assert client.get("/api/v1/faculty/exams/ex-1").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_create_exam_validates_schedule_and_threshold():
    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        bad_schedule = client.post(
            "/api/v1/faculty/exams",
            json={
                "title": "Bad Schedule",
                "subject_id": "sub-1",
                "scheduled_start": "2026-12-30T10:00:00Z",
                "scheduled_end": "2026-12-30T09:00:00Z",
            },
        )
        assert bad_schedule.status_code == 422

        bad_threshold = client.post(
            "/api/v1/faculty/exams",
            json={
                "title": "Low Threshold",
                "subject_id": "sub-1",
                "publish_threshold": 80.0,
            },
        )
        assert bad_threshold.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_mcq_question_validation_rejects_duplicates_and_multiple_correct():
    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        dup_labels = client.post(
            "/api/v1/faculty/exams/ex-1/questions",
            json={
                "question_type": "mcq",
                "stem_text": "2+2=?",
                "marks": 1,
                "options": [
                    {"label": "A", "option_text": "3", "is_correct": True},
                    {"label": "A", "option_text": "4", "is_correct": False},
                ],
            },
        )
        assert dup_labels.status_code == 422

        multi_correct = client.post(
            "/api/v1/faculty/exams/ex-1/questions",
            json={
                "question_type": "mcq",
                "stem_text": "2+2=?",
                "marks": 1,
                "options": [
                    {"label": "A", "option_text": "4", "is_correct": True},
                    {"label": "B", "option_text": "four", "is_correct": True},
                ],
            },
        )
        assert multi_correct.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_assert_exam_owner_blocks_other_faculty():
    from fastapi import HTTPException

    class _Res:
        data = {"id": "ex-1", "faculty_id": "other-faculty"}

    class _Query:
        def select(self, *_a):
            return self

        def eq(self, *_a):
            return self

        def maybe_single(self):
            return self

        def execute(self):
            return _Res()

    class _FakeDB:
        def table(self, _name):
            return _Query()

    try:
        exams_service._assert_exam_owner(_FakeDB(), _user("faculty"), "ex-1")
        assert False, "Expected 403 HTTPException"
    except HTTPException as exc:
        assert exc.status_code == 403


def test_upload_source_paper_rejects_disallowed_extension(monkeypatch):
    monkeypatch.setattr(exams_service, "_get_db_client", lambda _u: object())
    monkeypatch.setattr(
        exams_service,
        "_assert_exam_owner",
        lambda *_a: {"id": "ex-1", "faculty_id": "00000000-0000-0000-0000-000000000030"},
    )
    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        resp = client.post(
            "/api/v1/faculty/exams/ex-1/files",
            files={"file": ("malware.exe", io.BytesIO(b"MZ"), "application/octet-stream")},
        )
        assert resp.status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_upload_question_image_rejects_svg(monkeypatch):
    monkeypatch.setattr(exams_service, "_get_db_client", lambda _u: object())
    monkeypatch.setattr(
        exams_service,
        "_assert_question_owner",
        lambda *_a: {"id": "q-1", "exam_id": "ex-1"},
    )
    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        resp = client.post(
            "/api/v1/faculty/exams/questions/q-1/images",
            files={"file": ("xss.svg", io.BytesIO(b"<svg></svg>"), "image/svg+xml")},
        )
        assert resp.status_code == 400
    finally:
        app.dependency_overrides.clear()
