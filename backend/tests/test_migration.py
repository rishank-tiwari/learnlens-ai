"""Tests for idempotent localStorage workspace migration."""

from fastapi.testclient import TestClient


LEGACY_PAYLOAD = {
    "classes": [
        {
            "id": "cls-legacy-math-5a",
            "name": "Grade 5 Mathematics — Section A",
            "grade": "Grade 5",
            "subject": "Mathematics",
            "section": "A",
            "academicYear": "2026-2027",
            "createdAt": "2026-12-27T10:00:00.000Z",
        }
    ],
    "students": [
        {
            "id": "stu-legacy-sample",
            "classId": "cls-legacy-math-5a",
            "rollNumber": "01",
            "fullName": "Sample Student",
            "createdAt": "2026-12-27T10:05:00.000Z",
        }
    ],
    "assessments": [
        {
            "id": "asm-legacy-math-check",
            "title": "Mathematics Skill Check",
            "classId": "cls-legacy-math-5a",
            "className": "Grade 5 Mathematics — Section A",
            "grade": "Grade 5",
            "subject": "Mathematics",
            "skills": ["Fractions & decimals", "Word problems & reasoning"],
            "difficulty": "balanced",
            "questionCount": 10,
            "format": "multiple_choice",
            "instructions": "Shade one circle clearly.",
            "skillAllocations": [
                {"skill": "Fractions & decimals", "questionCount": 5},
                {"skill": "Word problems & reasoning", "questionCount": 5},
            ],
            "status": "draft_blueprint",
            "createdAt": "2026-12-27T10:10:00.000Z",
            "updatedAt": "2026-12-27T10:10:00.000Z",
        }
    ],
}


def test_workspace_migration_preserves_records_and_is_idempotent(client: TestClient) -> None:
    first = client.post("/api/v1/workspace/import", json=LEGACY_PAYLOAD)
    assert first.status_code == 200, first.text
    assert first.json() == {
        "classes_imported": 1,
        "classes_skipped": 0,
        "students_imported": 1,
        "students_skipped": 0,
        "assessments_imported": 1,
        "assessments_skipped": 0,
        "warnings": [],
    }

    # Verify records via GET APIs
    classes = client.get("/api/v1/classes").json()
    assert classes["total"] == 1
    assert classes["items"][0]["id"] == "cls-legacy-math-5a"
    assert classes["items"][0]["name"] == "Grade 5 Mathematics — Section A"
    assert classes["items"][0]["student_count"] == 1

    students = client.get("/api/v1/classes/cls-legacy-math-5a/students").json()
    assert students["total"] == 1
    assert students["items"][0]["name"] == "Sample Student"
    assert students["items"][0]["roll_number"] == "01"

    assessments = client.get("/api/v1/assessments").json()
    assert assessments["total"] == 1
    assert assessments["items"][0]["title"] == "Mathematics Skill Check"
    assert assessments["items"][0]["selected_skills"] == [
        "Fractions & decimals",
        "Word problems & reasoning",
    ]

    # Re-run exact same migration — must skip all without duplicating
    second = client.post("/api/v1/workspace/import", json=LEGACY_PAYLOAD)
    assert second.status_code == 200
    assert second.json() == {
        "classes_imported": 0,
        "classes_skipped": 1,
        "students_imported": 0,
        "students_skipped": 1,
        "assessments_imported": 0,
        "assessments_skipped": 1,
        "warnings": [],
    }

    assert client.get("/api/v1/classes").json()["total"] == 1
    assert client.get("/api/v1/classes/cls-legacy-math-5a/students").json()["total"] == 1
    assert client.get("/api/v1/assessments").json()["total"] == 1