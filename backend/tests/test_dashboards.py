from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.auth import ProfileSummary

client = TestClient(app)


def _user(role: str) -> AuthenticatedUser:
    profile = ProfileSummary(
        id="00000000-0000-0000-0000-000000000010",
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


def test_dashboard_and_profile_endpoints_require_auth():
    for method, path in [
        ("GET", "/api/v1/student/dashboard"),
        ("PATCH", "/api/v1/student/profile"),
        ("PUT", "/api/v1/student/accessibility"),
        ("GET", "/api/v1/faculty/dashboard"),
        ("PATCH", "/api/v1/faculty/profile"),
    ]:
        assert client.request(method, path).status_code == 401


def test_student_forbidden_on_faculty_dashboard_and_profile():
    app.dependency_overrides[get_current_user] = lambda: _user("student")
    try:
        assert client.get("/api/v1/faculty/dashboard").status_code == 403
        assert (
            client.patch("/api/v1/faculty/profile", json={"full_name": "Try Hack"}).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()


def test_faculty_forbidden_on_student_dashboard_and_accessibility():
    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        assert client.get("/api/v1/student/dashboard").status_code == 403
        assert (
            client.patch("/api/v1/student/profile", json={"full_name": "Try Hack"}).status_code
            == 403
        )
        assert (
            client.put("/api/v1/student/accessibility", json={"font_scale": 1.5}).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()


def test_accessibility_validation_rejects_out_of_range_values():
    app.dependency_overrides[get_current_user] = lambda: _user("student")
    try:
        assert (
            client.put("/api/v1/student/accessibility", json={"font_scale": 5.0}).status_code
            == 422
        )
        assert (
            client.put("/api/v1/student/accessibility", json={"speech_rate": 0.1}).status_code
            == 422
        )
        assert (
            client.put("/api/v1/student/accessibility", json={"line_height": 4.0}).status_code
            == 422
        )
        assert (
            client.put("/api/v1/student/accessibility", json={"letter_spacing": 1.0}).status_code
            == 422
        )
    finally:
        app.dependency_overrides.clear()


def test_profile_validation_rejects_short_name():
    app.dependency_overrides[get_current_user] = lambda: _user("student")
    try:
        assert (
            client.patch("/api/v1/student/profile", json={"full_name": "A"}).status_code
            == 422
        )
    finally:
        app.dependency_overrides.clear()

    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        assert (
            client.patch("/api/v1/faculty/profile", json={"full_name": " "}).status_code
            == 422
        )
    finally:
        app.dependency_overrides.clear()
