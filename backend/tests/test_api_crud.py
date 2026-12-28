"""End-to-end automated tests for Classes, Students, Bulk Import, and Assessments."""

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.db.session import _enable_sqlite_foreign_keys, get_db
from app.main import create_app
from app.models.student import Student


def _make_class(client: TestClient, section: str = "A", subject: str = "Mathematics") -> dict:
    resp = client.post(
        "/api/v1/classes",
        json={
            "grade": "Grade 5",
            "subject": subject,
            "section": section,
            "academic_year": "2026-2027",
            "optional_label": f"Grade 5 {subject} — Section {section}",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_class_crud_lifecycle(client: TestClient) -> None:
    created = _make_class(client)
    class_id = created["id"]
    assert created["student_count"] == 0
    assert created["name"] == "Grade 5 Mathematics — Section A"

    listed = client.get("/api/v1/classes?search=Mathematics")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == class_id

    fetched = client.get(f"/api/v1/classes/{class_id}")
    assert fetched.status_code == 200
    assert fetched.json()["grade"] == "Grade 5"

    updated = client.patch(
        f"/api/v1/classes/{class_id}",
        json={"section": "B", "optional_label": "Grade 5 Math — Room 12"},
    )
    assert updated.status_code == 200
    assert updated.json()["section"] == "B"
    assert updated.json()["name"] == "Grade 5 Math — Room 12"

    deleted = client.delete(f"/api/v1/classes/{class_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/classes/{class_id}").status_code == 404


def test_student_crud_and_duplicate_roll_protection(client: TestClient) -> None:
    cls = _make_class(client)
    class_id = cls["id"]

    s1 = client.post(
        f"/api/v1/classes/{class_id}/students",
        json={"name": "Aarav Sharma", "roll_number": "01", "notes": "Front row"},
    )
    assert s1.status_code == 201, s1.text
    student_id = s1.json()["id"]

    # Duplicate roll number (case-insensitive) rejected with friendly message
    dup = client.post(
        f"/api/v1/classes/{class_id}/students",
        json={"name": "Other Student", "roll_number": "01"},
    )
    assert dup.status_code == 409
    assert "already used in this class" in dup.json()["detail"].lower()

    # Same roll number allowed in a DIFFERENT class
    cls_b = _make_class(client, section="B")
    ok_other_class = client.post(
        f"/api/v1/classes/{cls_b['id']}/students",
        json={"name": "Other Class Student", "roll_number": "01"},
    )
    assert ok_other_class.status_code == 201

    listed = client.get(f"/api/v1/classes/{class_id}/students")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    fetched = client.get(f"/api/v1/students/{student_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Aarav Sharma"

    updated = client.patch(
        f"/api/v1/students/{student_id}",
        json={"name": "Aarav K. Sharma", "roll_number": "02"},
    )
    assert updated.status_code == 200
    assert updated.json()["roll_number"] == "02"

    # Deleting student
    assert client.delete(f"/api/v1/students/{student_id}").status_code == 204
    assert client.get(f"/api/v1/students/{student_id}").status_code == 404


def test_invalid_class_reference_returns_404(client: TestClient) -> None:
    resp_stu = client.post(
        "/api/v1/classes/cls-does-not-exist/students",
        json={"name": "Ghost Student", "roll_number": "01"},
    )
    assert resp_stu.status_code == 404

    resp_asm = client.post(
        "/api/v1/assessments",
        json={
            "class_id": "cls-does-not-exist",
            "title": "Orphan Check",
            "subject": "Mathematics",
            "selected_skills": ["Fractions"],
            "difficulty": "balanced",
            "question_count": 10,
        },
    )
    assert resp_asm.status_code == 404


def test_bulk_student_import_and_transactional_rollback(client: TestClient) -> None:
    cls = _make_class(client)
    class_id = cls["id"]

    ok = client.post(
        f"/api/v1/classes/{class_id}/students/bulk",
        json={
            "students": [
                {"name": "Student One", "roll_number": "01"},
                {"name": "Student Two", "roll_number": "02", "notes": "Visual learner"},
            ]
        },
    )
    assert ok.status_code == 201
    assert ok.json()["imported_count"] == 2

    # Batch containing 1 new valid row + 1 duplicate roll must roll back completely
    bad = client.post(
        f"/api/v1/classes/{class_id}/students/bulk",
        json={
            "students": [
                {"name": "Student Three", "roll_number": "03"},
                {"name": "Duplicate Two", "roll_number": "02"},
            ]
        },
    )
    assert bad.status_code == 422
    assert len(bad.json()["errors"]) == 1

    # Confirm Student Three was NOT partially inserted
    listed = client.get(f"/api/v1/classes/{class_id}/students")
    assert listed.json()["total"] == 2


def test_assessment_crud_and_class_cascade_delete(client: TestClient) -> None:
    cls = _make_class(client)
    class_id = cls["id"]
    client.post(
        f"/api/v1/classes/{class_id}/students",
        json={"name": "Sample Student", "roll_number": "01"},
    )

    created = client.post(
        "/api/v1/assessments",
        json={
            "class_id": class_id,
            "title": "Mathematics Skill Check",
            "subject": "Mathematics",
            "selected_skills": ["Fractions & decimals", "Word problems & reasoning"],
            "difficulty": "balanced",
            "question_count": 10,
            "format": "multiple_choice",
        },
    )
    assert created.status_code == 201, created.text
    asm = created.json()
    asm_id = asm["id"]
    assert asm["class_name"] == cls["name"]
    assert len(asm["skill_allocations"]) == 2
    assert sum(a["question_count"] for a in asm["skill_allocations"]) == 10

    listed = client.get(f"/api/v1/assessments?class_id={class_id}&search=Skill")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    updated = client.patch(
        f"/api/v1/assessments/{asm_id}",
        json={"title": "Updated Math Check", "question_count": 12, "difficulty": "challenging"},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated Math Check"
    assert updated.json()["question_count"] == 12
    assert sum(a["question_count"] for a in updated.json()["skill_allocations"]) == 12

    # Deleting the parent class cascades cleanly to students and assessments
    assert client.delete(f"/api/v1/classes/{class_id}").status_code == 204
    assert client.get(f"/api/v1/assessments/{asm_id}").status_code == 404


def test_sqlite_foreign_key_constraint_and_rollback(test_engine) -> None:
    """Direct DB write with invalid class_id must raise IntegrityError and roll back."""
    SessionMaker = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)
    session: Session = SessionMaker()
    try:
        bad_student = Student(
            class_id="nonexistent-class-id",
            name="Should Fail",
            roll_number="99",
        )
        session.add(bad_student)
        try:
            session.commit()
            assert False, "Expected IntegrityError for invalid foreign key"
        except IntegrityError:
            session.rollback()

        assert session.scalars(select(Student)).all() == []
    finally:
        session.close()


def test_persistence_across_app_restart(temp_db_path: Path, test_engine) -> None:
    """Records persisted via one app instance must remain after disposing and restarting."""
    settings = Settings(
        database_url=f"sqlite:///{temp_db_path.as_posix()}",
        environment="test",
        cookie_secure_override=False,
    )

    def build_client_for_file() -> tuple[TestClient, object]:
        eng = create_engine(settings.database_url, connect_args={"check_same_thread": False})
        event.listen(eng, "connect", _enable_sqlite_foreign_keys)
        Maker = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)

        def override_db():
            db = Maker()
            try:
                yield db
            finally:
                db.close()

        app = create_app(settings=settings)
        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_db] = override_db
        return TestClient(app), eng

    c1, e1 = build_client_for_file()
    with c1:
        reg = c1.post("/api/v1/auth/register", json={"full_name": "Persist Teacher", "email": "persist@school.edu", "password": "Password123!"})
        assert reg.status_code == 201
        c1.headers["X-CSRF-Token"] = reg.json()["csrf_token"]
        cls = _make_class(c1)
        cid = cls["id"]
    e1.dispose()

    # Simulate fresh process start against the exact same SQLite file
    c2, e2 = build_client_for_file()
    with c2:
        login = c2.post("/api/v1/auth/login", json={"email": "persist@school.edu", "password": "Password123!"})
        assert login.status_code == 200
        c2.headers["X-CSRF-Token"] = login.json()["csrf_token"]
        fetched = c2.get(f"/api/v1/classes/{cid}")
        assert fetched.status_code == 200
        assert fetched.json()["name"] == "Grade 5 Mathematics — Section A"
    e2.dispose()