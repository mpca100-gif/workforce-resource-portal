"""Tests for the Workforce Portal backend.

Run with:  python -m pytest test_api.py -q

A temporary database file is used, so the real app.db is never touched.
"""

import os
import tempfile

# IMPORTANT: set the database path BEFORE importing main,
# so the app uses this temp file instead of app.db.
_tmp_dir = tempfile.mkdtemp()
os.environ["APP_DB_PATH"] = os.path.join(_tmp_dir, "test_app.db")

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402


def make_employee(client, name="Test User"):
    """Helper: create one employee and return the response JSON."""
    response = client.post(
        "/api/employees",
        json={"name": name, "role": "Developer", "email": "test@example.com"},
    )
    assert response.status_code == 201
    return response.json()


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": "workforce-portal"}


def test_seeded_employees_exist():
    with TestClient(app) as client:
        response = client.get("/api/employees")
        assert response.status_code == 200
        employees = response.json()
        # 4 sample employees are seeded on startup (plus any created later).
        assert len(employees) >= 4
        names = [e["name"] for e in employees]
        assert "Priya Sharma" in names


def test_employee_crud():
    with TestClient(app) as client:
        # Create
        employee = make_employee(client, name="Kavita Rao")
        employee_id = employee["id"]
        assert employee["name"] == "Kavita Rao"
        assert employee["role"] == "Developer"

        # Read one
        response = client.get(f"/api/employees/{employee_id}")
        assert response.status_code == 200
        assert response.json()["email"] == "test@example.com"

        # Update
        response = client.put(
            f"/api/employees/{employee_id}",
            json={
                "name": "Kavita Rao",
                "role": "Senior Developer",
                "email": "kavita@example.com",
            },
        )
        assert response.status_code == 200
        assert response.json()["role"] == "Senior Developer"
        assert response.json()["email"] == "kavita@example.com"

        # Delete, then reading it should give 404
        response = client.delete(f"/api/employees/{employee_id}")
        assert response.status_code == 200
        response = client.get(f"/api/employees/{employee_id}")
        assert response.status_code == 404


def test_get_missing_employee_returns_404():
    with TestClient(app) as client:
        response = client.get("/api/employees/999999")
        assert response.status_code == 404


def test_create_shift_returns_computed_hours():
    with TestClient(app) as client:
        employee = make_employee(client)
        response = client.post(
            "/api/shifts",
            json={
                "employee_id": employee["id"],
                "date": "2026-12-28",
                "start_time": "09:00",
                "end_time": "17:30",
            },
        )
        assert response.status_code == 201
        shift = response.json()
        assert shift["employee_id"] == employee["id"]
        assert shift["hours"] == 8.5


def test_overlapping_shift_returns_409():
    with TestClient(app) as client:
        employee = make_employee(client)
        first = client.post(
            "/api/shifts",
            json={
                "employee_id": employee["id"],
                "date": "2026-12-28",
                "start_time": "09:00",
                "end_time": "17:00",
            },
        )
        assert first.status_code == 201

        # 12:00-20:00 overlaps the existing 09:00-17:00 shift.
        conflict = client.post(
            "/api/shifts",
            json={
                "employee_id": employee["id"],
                "date": "2026-12-28",
                "start_time": "12:00",
                "end_time": "20:00",
            },
        )
        assert conflict.status_code == 409

        # A shift that starts exactly when the first ends is fine.
        ok = client.post(
            "/api/shifts",
            json={
                "employee_id": employee["id"],
                "date": "2026-12-28",
                "start_time": "17:00",
                "end_time": "19:00",
            },
        )
        assert ok.status_code == 201


def test_shift_for_missing_employee_returns_404():
    with TestClient(app) as client:
        response = client.post(
            "/api/shifts",
            json={
                "employee_id": 999999,
                "date": "2026-12-28",
                "start_time": "09:00",
                "end_time": "17:00",
            },
        )
        assert response.status_code == 404


def test_weekly_hours_over_40_returns_409():
    with TestClient(app) as client:
        employee = make_employee(client)
        # Monday 2026-12-28 to Friday 2027-01-01 are in the same ISO week.
        # Five 8-hour shifts = exactly 40 hours, all should succeed.
        for day in ["2026-12-28", "2026-12-29", "2026-12-30",
                    "2026-12-31", "2027-01-01"]:
            response = client.post(
                "/api/shifts",
                json={
                    "employee_id": employee["id"],
                    "date": day,
                    "start_time": "09:00",
                    "end_time": "17:00",
                },
            )
            assert response.status_code == 201, response.text

        # One more hour on Saturday of the same week would make 41 > 40.
        response = client.post(
            "/api/shifts",
            json={
                "employee_id": employee["id"],
                "date": "2027-01-02",
                "start_time": "09:00",
                "end_time": "10:00",
            },
        )
        assert response.status_code == 409


def test_list_shifts_with_employee_filter():
    with TestClient(app) as client:
        employee = make_employee(client)
        client.post(
            "/api/shifts",
            json={
                "employee_id": employee["id"],
                "date": "2026-12-28",
                "start_time": "09:00",
                "end_time": "13:00",
            },
        )
        response = client.get(f"/api/shifts?employee_id={employee['id']}")
        assert response.status_code == 200
        shifts = response.json()
        assert len(shifts) == 1
        assert shifts[0]["hours"] == 4.0

        # Unfiltered list contains at least that shift.
        response = client.get("/api/shifts")
        assert response.status_code == 200
        assert len(response.json()) >= 1


def test_stats():
    with TestClient(app) as client:
        employee = make_employee(client, name="Stats User")
        client.post(
            "/api/shifts",
            json={
                "employee_id": employee["id"],
                "date": "2026-12-28",
                "start_time": "09:00",
                "end_time": "17:00",
            },
        )
        response = client.get("/api/stats")
        assert response.status_code == 200
        stats = response.json()
        assert stats["total_employees"] >= 5
        assert stats["total_shifts"] >= 1

        mine = [
            row for row in stats["hours_per_employee"]
            if row["employee_id"] == employee["id"]
        ]
        assert len(mine) == 1
        assert mine[0]["name"] == "Stats User"
        assert mine[0]["total_hours"] == 8.0

        coverage = {row["date"]: row["shift_count"]
                    for row in stats["coverage_by_date"]}
        assert coverage["2026-12-28"] >= 1
