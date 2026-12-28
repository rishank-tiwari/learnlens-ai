"""Comprehensive authentication, session, CSRF, RBAC, and cross-teacher IDOR security tests."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.classroom import Classroom
from app.models.user import User, UserSession
from app.services.auth_service import provision_admin_account


def _make_client(test_settings: Settings, db_session_factory) -> TestClient:
    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def _register_and_attach_csrf(client: TestClient, name: str, email: str, password: str = "Teacher123!"):
    res = client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "email": email, "password": password},
    )
    assert res.status_code == 201, res.text
    csrf = res.json()["csrf_token"]
    client.headers["X-CSRF-Token"] = csrf
    return res.json()


def test_register_hashes_password_with_argon2_and_forces_teacher_role(anon_client, db_session_factory):
    res = anon_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Anita Rao",
            "email": "Anita.Rao@School.EDU",
            "password": "StrongPassword9",
            "role": "ADMIN",  # Must be ignored — public signup can NEVER grant ADMIN
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["user"]["email"] == "anita.rao@school.edu"
    assert data["user"]["role"] == "TEACHER"
    assert "password_hash" not in data["user"]

    with db_session_factory() as db:
        u = db.scalar(select(User).where(User.email == "anita.rao@school.edu"))
        assert u is not None
        assert u.password_hash.startswith("$argon2id$")
        assert "StrongPassword9" not in u.password_hash


def test_successful_and_invalid_login(anon_client):
    _register_and_attach_csrf(anon_client, "Riya Shah", "riya@school.edu", "SecretPass1!")
    anon_client.post("/api/v1/auth/logout")
    anon_client.headers.pop("X-CSRF-Token", None)

    bad_pw = anon_client.post(
        "/api/v1/auth/login", json={"email": "riya@school.edu", "password": "WrongPassword1"}
    )
    assert bad_pw.status_code == 401

    bad_email = anon_client.post(
        "/api/v1/auth/login", json={"email": "nobody@school.edu", "password": "WrongPassword1"}
    )
    assert bad_email.status_code == 401

    ok = anon_client.post(
        "/api/v1/auth/login", json={"email": "RIYA@school.edu", "password": "SecretPass1!"}
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "riya@school.edu"


def test_duplicate_registration_rejected(anon_client):
    _register_and_attach_csrf(anon_client, "First User", "dup@school.edu")
    dup = anon_client.post(
        "/api/v1/auth/register",
        json={"full_name": "Second User", "email": "DUP@school.edu", "password": "Password99"},
    )
    assert dup.status_code == 409


def test_inactive_account_blocked_and_sessions_revoked(test_settings, db_session_factory):
    with db_session_factory() as db:
        provision_admin_account(
            db, full_name="Admin", email="admin@school.edu", password="AdminPassword1!"
        )
    admin_client = _make_client(test_settings, db_session_factory)
    teacher_client = _make_client(test_settings, db_session_factory)

    try:
        login_admin = admin_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@school.edu", "password": "AdminPassword1!"},
        )
        assert login_admin.status_code == 200
        admin_client.headers["X-CSRF-Token"] = login_admin.json()["csrf_token"]

        t_data = _register_and_attach_csrf(teacher_client, "Inactive Me", "inactive@school.edu")
        t_id = t_data["user"]["id"]

        # Teacher can access own /auth/me before deactivation
        assert teacher_client.get("/api/v1/auth/me").status_code == 200

        # Admin deactivates teacher -> immediately revokes sessions
        deact = admin_client.patch(
            f"/api/v1/admin/users/{t_id}/status", json={"is_active": False}
        )
        assert deact.status_code == 200
        assert deact.json()["is_active"] is False

        assert teacher_client.get("/api/v1/auth/me").status_code in (401, 403)
        relogin = teacher_client.post(
            "/api/v1/auth/login",
            json={"email": "inactive@school.edu", "password": "Teacher123!"},
        )
        assert relogin.status_code == 403
    finally:
        admin_client.close()
        teacher_client.close()


def test_logout_invalidates_server_side_session(anon_client, test_settings):
    _register_and_attach_csrf(anon_client, "Logout User", "logout@school.edu")
    old_cookie = anon_client.cookies.get(test_settings.session_cookie_name)
    assert old_cookie

    res = anon_client.post("/api/v1/auth/logout")
    assert res.status_code == 204

    # Attempting to replay the logged-out cookie must fail with 401
    anon_client.cookies.set(test_settings.session_cookie_name, old_cookie)
    assert anon_client.get("/api/v1/auth/me").status_code == 401


def test_expired_session_rejected(anon_client, db_session_factory):
    _register_and_attach_csrf(anon_client, "Expiry User", "expire@school.edu")
    with db_session_factory() as db:
        sess = db.scalar(select(UserSession))
        sess.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    assert anon_client.get("/api/v1/auth/me").status_code == 401
    assert anon_client.get("/api/v1/classes").status_code == 401


def test_unauthenticated_teacher_endpoints_return_401(anon_client):
    assert anon_client.get("/api/v1/classes").status_code == 401
    assert anon_client.post("/api/v1/classes", json={}).status_code == 401
    assert anon_client.get("/api/v1/assessments").status_code == 401
    assert anon_client.get("/api/v1/students/stu-123").status_code == 401
    assert anon_client.get("/api/v1/worksheets/verify-qr/ll_fake").status_code == 401
    assert anon_client.get("/api/v1/admin/users").status_code == 401
    # Health stays public
    assert anon_client.get("/api/v1/health").status_code == 200


def test_cross_teacher_idor_isolation_classes_students_assessments_qr(test_settings, db_session_factory):
    t1 = _make_client(test_settings, db_session_factory)
    t2 = _make_client(test_settings, db_session_factory)
    try:
        _register_and_attach_csrf(t1, "Teacher One", "t1@school.edu")
        _register_and_attach_csrf(t2, "Teacher Two", "t2@school.edu")

        # Teacher 1 creates class, student, assessment, questions, approval, and QR worksheet
        cls = t1.post(
            "/api/v1/classes",
            json={"grade": "Class 5", "subject": "Mathematics", "section": "A", "academic_year": "2026-2027"},
        ).json()
        stu = t1.post(
            f"/api/v1/classes/{cls['id']}/students",
            json={"name": "Private Student", "roll_number": "01"},
        ).json()
        asm = t1.post(
            "/api/v1/assessments",
            json={
                "class_id": cls["id"],
                "title": "Private Check",
                "subject": "Mathematics",
                "selected_skills": ["Fractions"],
                "difficulty": "medium",
                "question_count": 5,
                "skill_allocations": [{"skill": "Fractions", "question_count": 5}],
                "question_types": ["mcq_single"],
            },
        ).json()
        gen = t1.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 7})
        assert gen.status_code == 200
        assert t1.post(f"/api/v1/assessments/{asm['id']}/approve").status_code == 200
        iss = t1.post(f"/api/v1/assessments/{asm['id']}/worksheets/issue").json()
        qr_token = iss["worksheets"][0]["qr_token"]

        # Teacher 2 sees ZERO of Teacher 1's records in listings
        assert t2.get("/api/v1/classes").json()["total"] == 0
        assert t2.get("/api/v1/assessments").json()["total"] == 0

        # Teacher 2 is blocked (403) on every direct resource ID and QR token
        assert t2.get(f"/api/v1/classes/{cls['id']}").status_code == 403
        assert t2.patch(f"/api/v1/classes/{cls['id']}", json={"section": "Hacked"}).status_code == 403
        assert t2.delete(f"/api/v1/classes/{cls['id']}").status_code == 403
        assert t2.get(f"/api/v1/classes/{cls['id']}/students").status_code == 403
        assert t2.get(f"/api/v1/students/{stu['id']}").status_code == 403
        assert t2.get(f"/api/v1/assessments/{asm['id']}").status_code == 403
        assert t2.get(f"/api/v1/assessments/{asm['id']}/questions").status_code == 403
        assert t2.get(f"/api/v1/assessments/{asm['id']}/worksheets/pdf").status_code == 403
        assert t2.get(f"/api/v1/assessments/{asm['id']}/answer-key/pdf").status_code == 403
        assert t2.get(f"/api/v1/worksheets/verify-qr/{qr_token}").status_code == 403

        # Teacher 1 still verifies own QR cleanly
        qr_ok = t1.get(f"/api/v1/worksheets/verify-qr/{qr_token}")
        assert qr_ok.status_code == 200
        assert qr_ok.json()["valid"] is True
    finally:
        t1.close()
        t2.close()


def test_csrf_protection_enforced_on_mutations(anon_client):
    data = _register_and_attach_csrf(anon_client, "CSRF User", "csrf@school.edu")
    # Missing CSRF header on POST must return 403
    anon_client.headers.pop("X-CSRF-Token", None)
    blocked = anon_client.post(
        "/api/v1/classes",
        json={"grade": "Class 5", "subject": "Mathematics", "section": "A", "academic_year": "2026-2027"},
    )
    assert blocked.status_code == 403

    # Wrong CSRF header must return 403
    anon_client.headers["X-CSRF-Token"] = "tampered-token"
    assert anon_client.post(
        "/api/v1/classes",
        json={"grade": "Class 5", "subject": "Mathematics", "section": "A", "academic_year": "2026-2027"},
    ).status_code == 403

    # Matching CSRF header succeeds
    anon_client.headers["X-CSRF-Token"] = data["csrf_token"]
    assert anon_client.post(
        "/api/v1/classes",
        json={"grade": "Class 5", "subject": "Mathematics", "section": "A", "academic_year": "2026-2027"},
    ).status_code == 201


def test_admin_only_routes_and_unowned_record_assignment(test_settings, db_session_factory):
    # Create a legacy unowned class (owner_user_id=None)
    with db_session_factory() as db:
        legacy = Classroom(
            owner_user_id=None,
            grade="Class 5",
            subject="Mathematics",
            section="Legacy",
            academic_year="2026-2027",
        )
        db.add(legacy)
        db.commit()
        legacy_id = legacy.id
        provision_admin_account(
            db, full_name="School Admin", email="boss@school.edu", password="BossPassword1!"
        )

    teacher = _make_client(test_settings, db_session_factory)
    admin = _make_client(test_settings, db_session_factory)
    try:
        t_res = _register_and_attach_csrf(teacher, "Owner Teacher", "owner@school.edu")
        t_id = t_res["user"]["id"]

        # Teacher cannot see unowned class OR hit admin endpoints
        assert teacher.get("/api/v1/classes").json()["total"] == 0
        assert teacher.get(f"/api/v1/classes/{legacy_id}").status_code == 403
        assert teacher.get("/api/v1/admin/users").status_code == 403
        assert teacher.get("/api/v1/admin/ownership/unowned-summary").status_code == 403

        # Admin logs in, sees unowned legacy class, and assigns it deliberately to Teacher
        login_a = admin.post(
            "/api/v1/auth/login",
            json={"email": "boss@school.edu", "password": "BossPassword1!"},
        )
        admin.headers["X-CSRF-Token"] = login_a.json()["csrf_token"]
        assert admin.get("/api/v1/admin/ownership/unowned-summary").json()["unowned_classes"] == 1
        assert admin.get(f"/api/v1/classes/{legacy_id}").status_code == 200

        assign = admin.post(
            "/api/v1/admin/ownership/assign-unowned",
            json={"target_user_id": t_id, "class_ids": [legacy_id]},
        )
        assert assign.status_code == 200
        assert assign.json()["assigned_classes"] == 1

        # Now teacher owns and can access the legacy class
        assert teacher.get(f"/api/v1/classes/{legacy_id}").status_code == 200
        assert admin.get("/api/v1/admin/ownership/unowned-summary").json()["unowned_classes"] == 0
    finally:
        teacher.close()
        admin.close()


def test_brute_force_login_throttling(anon_client, test_settings):
    _register_and_attach_csrf(anon_client, "Rate Limit User", "rl@school.edu", "RightPass1!")
    anon_client.post("/api/v1/auth/logout")
    anon_client.headers.pop("X-CSRF-Token", None)

    for _ in range(test_settings.login_max_attempts_per_email):
        r = anon_client.post(
            "/api/v1/auth/login", json={"email": "rl@school.edu", "password": "wrong"}
        )
        assert r.status_code == 401

    blocked = anon_client.post(
        "/api/v1/auth/login", json={"email": "rl@school.edu", "password": "RightPass1!"}
    )
    assert blocked.status_code == 429


def test_password_change_rotates_and_revokes_other_sessions(test_settings, db_session_factory):
    c1 = _make_client(test_settings, db_session_factory)
    c2 = _make_client(test_settings, db_session_factory)
    try:
        _register_and_attach_csrf(c1, "Rotate User", "rotate@school.edu", "OldPass123!")
        l2 = c2.post("/api/v1/auth/login", json={"email": "rotate@school.edu", "password": "OldPass123!"})
        c2.headers["X-CSRF-Token"] = l2.json()["csrf_token"]

        chg = c1.post(
            "/api/v1/auth/change-password",
            json={"current_password": "OldPass123!", "new_password": "NewPass456!"},
        )
        assert chg.status_code == 200
        c1.headers["X-CSRF-Token"] = chg.json()["csrf_token"]

        # Current rotated session works; other device session is immediately revoked
        assert c1.get("/api/v1/auth/me").status_code == 200
        assert c2.get("/api/v1/auth/me").status_code == 401
    finally:
        c1.close()
        c2.close()
