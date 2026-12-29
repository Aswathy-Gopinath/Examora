from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.auth import ProfileSummary
from app.services.users import generate_temporary_password

client = TestClient(app)


def _make_user(role: str, user_id: str = "00000000-0000-0000-0000-000000000001") -> AuthenticatedUser:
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
        access_token="test-token",
        profile=profile,
    )


def test_health_endpoint_ok():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_protected_endpoints_reject_missing_token():
    for method, path in [
        ("GET", "/api/v1/auth/me"),
        ("POST", "/api/v1/auth/change-password"),
        ("GET", "/api/v1/faculty/students"),
        ("POST", "/api/v1/faculty/students"),
        ("GET", "/api/v1/admin/users"),
    ]:
        response = client.request(method, path)
        assert response.status_code == 401, f"{method} {path} returned {response.status_code}"


def test_protected_endpoints_reject_non_bearer_scheme():
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Basic abc123"},
    )
    assert response.status_code == 401


def test_register_rejects_admin_role():
    response = client.post(
        "/api/v1/auth/register",
        json={
            "role": "admin",
            "full_name": "Unauthorized Admin",
            "email": "admin-try@examora.test",
            "password": "Password1",
        },
    )
    assert response.status_code == 422


def test_register_rejects_weak_password_and_invalid_email():
    bad_email = client.post(
        "/api/v1/auth/register",
        json={
            "role": "faculty",
            "full_name": "Dr. Test",
            "email": "not-an-email",
            "password": "Password1",
        },
    )
    assert bad_email.status_code == 422

    weak_password = client.post(
        "/api/v1/auth/register",
        json={
            "role": "faculty",
            "full_name": "Dr. Test",
            "email": "faculty@examora.test",
            "password": "short",
        },
    )
    assert weak_password.status_code == 422


def test_register_requires_secret_key_when_unconfigured(monkeypatch):
    from fastapi import HTTPException

    import app.services.users as users_service

    def _missing_admin():
        raise HTTPException(status_code=503, detail="SUPABASE_SECRET_KEY required")

    monkeypatch.setattr(users_service, "_require_admin_client", _missing_admin)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "role": "faculty",
            "full_name": "Dr. Test",
            "email": "faculty@examora.test",
            "password": "Password1",
        },
    )
    assert response.status_code == 503


def test_student_forbidden_on_faculty_and_admin_endpoints():
    app.dependency_overrides[get_current_user] = lambda: _make_user("student")
    try:
        assert client.get("/api/v1/faculty/students").status_code == 403
        assert (
            client.post(
                "/api/v1/faculty/students",
                json={
                    "full_name": "New Student",
                    "email": "student2@examora.test",
                    "roll_number": "CS002",
                },
            ).status_code
            == 403
        )
        assert client.get("/api/v1/admin/users").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_faculty_forbidden_on_admin_endpoint():
    app.dependency_overrides[get_current_user] = lambda: _make_user("faculty")
    try:
        assert client.get("/api/v1/admin/users").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_faculty_create_student_validates_payload():
    app.dependency_overrides[get_current_user] = lambda: _make_user("faculty")
    try:
        response = client.post(
            "/api/v1/faculty/students",
            json={
                "full_name": "A",
                "email": "invalid",
                "roll_number": "",
            },
        )
        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_generate_temporary_password_meets_strength_policy():
    pw = generate_temporary_password()
    assert len(pw) >= 12
    assert any(c.isupper() for c in pw)
    assert any(c.islower() for c in pw)
    assert any(c.isdigit() for c in pw)
    assert any(c in "!@#$%" for c in pw)
