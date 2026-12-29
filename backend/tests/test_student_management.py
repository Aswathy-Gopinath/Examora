from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.auth import ProfileSummary
from app.services import users as users_service

client = TestClient(app)


def _user(role: str, user_id: str = "00000000-0000-0000-0000-000000000020") -> AuthenticatedUser:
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


def test_student_mgmt_endpoints_require_auth():
    for method, path in [
        ("GET", "/api/v1/faculty/courses"),
        ("POST", "/api/v1/faculty/courses"),
        ("GET", "/api/v1/faculty/subjects"),
        ("POST", "/api/v1/faculty/subjects"),
        ("GET", "/api/v1/faculty/students/stu-1"),
        ("PATCH", "/api/v1/faculty/students/stu-1"),
    ]:
        assert client.request(method, path).status_code == 401


def test_student_forbidden_on_student_management_endpoints():
    app.dependency_overrides[get_current_user] = lambda: _user("student")
    try:
        assert client.get("/api/v1/faculty/courses").status_code == 403
        assert (
            client.post("/api/v1/faculty/courses", json={"code": "CS6", "name": "CS Sem 6"}).status_code
            == 403
        )
        assert client.get("/api/v1/faculty/subjects").status_code == 403
        assert client.get("/api/v1/faculty/students/stu-1").status_code == 403
        assert (
            client.patch(
                "/api/v1/faculty/students/stu-1",
                json={"full_name": "Updated", "roll_number": "CS01"},
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()


def test_course_and_subject_validation():
    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        assert (
            client.post("/api/v1/faculty/courses", json={"code": "X", "name": "A"}).status_code
            == 422
        )
        assert (
            client.post("/api/v1/faculty/subjects", json={"code": "X", "name": "A"}).status_code
            == 422
        )
    finally:
        app.dependency_overrides.clear()


def test_update_student_validation():
    app.dependency_overrides[get_current_user] = lambda: _user("faculty")
    try:
        assert (
            client.patch(
                "/api/v1/faculty/students/stu-1",
                json={"full_name": "A", "roll_number": ""},
            ).status_code
            == 422
        )
    finally:
        app.dependency_overrides.clear()


def test_assert_faculty_linked_blocks_unlinked_student(monkeypatch):
    from fastapi import HTTPException

    class _EmptyRes:
        data = None

    class _Query:
        def select(self, *_a, **_kw):
            return self

        def eq(self, *_a, **_kw):
            return self

        def maybe_single(self):
            return self

        def execute(self):
            return _EmptyRes()

    class _FakeClient:
        def table(self, _name):
            return _Query()

    try:
        users_service._assert_faculty_linked(_FakeClient(), _user("faculty"), "other-student")
        assert False, "Expected 403 HTTPException"
    except HTTPException as exc:
        assert exc.status_code == 403


def test_faculty_student_search_and_filters(monkeypatch):
    class _Res:
        def __init__(self, data):
            self.data = data

    tables = {
        "faculty_student_links": [
            {"faculty_id": "00000000-0000-0000-0000-000000000020", "student_id": "s1"},
            {"faculty_id": "00000000-0000-0000-0000-000000000020", "student_id": "s2"},
        ],
        "profiles": [
            {
                "id": "s1",
                "full_name": "Asha Nair",
                "email": "asha@examora.test",
                "phone": None,
                "is_active": True,
                "must_change_password": False,
                "created_at": "2026-12-29T00:00:00Z",
            },
            {
                "id": "s2",
                "full_name": "Ravi Menon",
                "email": "ravi@examora.test",
                "phone": None,
                "is_active": False,
                "must_change_password": True,
                "created_at": "2026-12-29T00:00:00Z",
            },
        ],
        "student_profiles": [
            {"user_id": "s1", "roll_number": "CS101", "course_id": "c1", "semester": "6", "section": "A", "extended_time_multiplier": 1.5},
            {"user_id": "s2", "roll_number": "CS102", "course_id": "c2", "semester": "4", "section": "B", "extended_time_multiplier": 1.0},
        ],
        "courses": [
            {"id": "c1", "name": "B.Tech CS", "code": "BTCS"},
            {"id": "c2", "name": "B.Tech IT", "code": "BTIT"},
        ],
        "subjects": [{"id": "sub1", "faculty_id": "00000000-0000-0000-0000-000000000020", "name": "Operating Systems"}],
        "student_subjects": [{"student_id": "s1", "subject_id": "sub1"}],
        "student_accessibility_profiles": [
            {"student_id": "s1", "blindness_type": "totally_blind", "contrast_theme": "high_contrast_dark", "voice_assistant_enabled": True, "screen_reader_mode": False, "typing_char_echo": True, "font_scale": 1.0, "avoid_color_diagrams": False},
            {"student_id": "s2", "blindness_type": "colorblind_deuteranopia", "contrast_theme": "standard", "voice_assistant_enabled": False, "screen_reader_mode": False, "typing_char_echo": True, "font_scale": 1.0, "avoid_color_diagrams": True},
        ],
    }

    class _FakeQuery:
        def __init__(self, rows):
            self._rows = list(rows)

        def select(self, *_a, **_kw):
            return self

        def eq(self, col, val):
            self._rows = [r for r in self._rows if r.get(col) == val]
            return self

        def in_(self, col, vals):
            self._rows = [r for r in self._rows if r.get(col) in vals]
            return self

        def order(self, *_a, **_kw):
            return self

        def execute(self):
            return _Res(self._rows)

    class _FakeDB:
        def table(self, name):
            return _FakeQuery(tables.get(name, []))

    monkeypatch.setattr(users_service, "get_supabase_admin_client", lambda: _FakeDB())
    monkeypatch.setattr(users_service, "get_supabase_user_client", lambda _t: _FakeDB())

    faculty = _user("faculty")
    res_search = users_service.list_managed_students(faculty, search="cs101")
    assert [s.id for s in res_search] == ["s1"]
    assert res_search[0].course_name == "B.Tech CS"
    assert res_search[0].subject_names == ["Operating Systems"]

    res_course = users_service.list_managed_students(faculty, course_id="c2")
    assert [s.id for s in res_course] == ["s2"]

    res_sem_sec = users_service.list_managed_students(faculty, semester="6", section="a")
    assert [s.id for s in res_sem_sec] == ["s1"]

    res_active = users_service.list_managed_students(faculty, is_active=False)
    assert [s.id for s in res_active] == ["s2"]
