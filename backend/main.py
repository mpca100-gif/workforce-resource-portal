"""Workforce Portal backend.

A small FastAPI service to manage employees and their shifts.

Main features:
- CRUD for employees.
- Create shifts with conflict detection:
  * an employee cannot have two overlapping shifts on the same date;
  * an employee cannot work more than 40 hours in one ISO week.
- Simple statistics: total counts, hours per employee, coverage by date.

Run it with:  uvicorn main:app --reload --port 8003
Then open:    http://127.0.0.1:8003/docs
"""

from contextlib import asynccontextmanager
from datetime import date as date_type
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import get_connection, init_db


# ---------------------------------------------------------------------------
# Request / response models (Pydantic)
# ---------------------------------------------------------------------------

class EmployeeIn(BaseModel):
    """Data needed to create or update an employee."""

    name: str = Field(..., examples=["Priya Sharma"])
    role: str = Field(..., examples=["Manager"])
    email: str = Field(..., examples=["priya.sharma@example.com"])


class EmployeeOut(EmployeeIn):
    """An employee as returned by the API (includes the id)."""

    id: int


class ShiftIn(BaseModel):
    """Data needed to create a shift.

    date must be YYYY-MM-DD, start_time and end_time must be HH:MM
    (24-hour clock).
    """

    employee_id: int = Field(..., examples=[1])
    date: str = Field(..., examples=["2026-12-28"])
    start_time: str = Field(..., examples=["09:00"])
    end_time: str = Field(..., examples=["17:00"])


class ShiftOut(ShiftIn):
    """A shift as returned by the API (includes id and computed hours)."""

    id: int
    hours: float


# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run once on startup: create tables and seed sample employees."""
    init_db()
    yield


app = FastAPI(title="Workforce Portal", version="1.0.0", lifespan=lifespan)

# Allow any frontend (for example the demo index.html) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def row_to_employee(row) -> dict:
    """Turn a database row into a plain employee dict."""
    return {
        "id": row["id"],
        "name": row["name"],
        "role": row["role"],
        "email": row["email"],
    }


def row_to_shift(row) -> dict:
    """Turn a database row into a plain shift dict."""
    return {
        "id": row["id"],
        "employee_id": row["employee_id"],
        "date": row["date"],
        "start_time": row["start_time"],
        "end_time": row["end_time"],
        "hours": row["hours"],
    }


def parse_time(value: str) -> int:
    """Convert "HH:MM" to minutes since midnight. Raises HTTP 422 if bad."""
    try:
        parsed = datetime.strptime(value, "%H:%M")
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail=f"Time '{value}' must be in HH:MM format (24-hour).",
        )
    return parsed.hour * 60 + parsed.minute


def parse_date(value: str) -> date_type:
    """Convert "YYYY-MM-DD" to a date object. Raises HTTP 422 if bad."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail=f"Date '{value}' must be in YYYY-MM-DD format.",
        )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    """Simple health check so you can see the service is running."""
    return {"status": "ok", "service": "workforce-portal"}


# ---------------------------------------------------------------------------
# Employees
# ---------------------------------------------------------------------------

@app.post("/api/employees", response_model=EmployeeOut, status_code=201)
def create_employee(payload: EmployeeIn):
    """Create a new employee and return it with its new id."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO employees (name, role, email) VALUES (?, ?, ?)",
            (payload.name, payload.role, payload.email),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM employees WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return row_to_employee(row)
    finally:
        conn.close()


@app.get("/api/employees", response_model=list[EmployeeOut])
def list_employees():
    """Return all employees, ordered by id."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM employees ORDER BY id").fetchall()
        return [row_to_employee(row) for row in rows]
    finally:
        conn.close()


@app.get("/api/employees/{employee_id}", response_model=EmployeeOut)
def get_employee(employee_id: int):
    """Return one employee by id, or 404 if it does not exist."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM employees WHERE id = ?", (employee_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Employee not found")
        return row_to_employee(row)
    finally:
        conn.close()


@app.put("/api/employees/{employee_id}", response_model=EmployeeOut)
def update_employee(employee_id: int, payload: EmployeeIn):
    """Update name, role and email of an employee, or 404 if missing."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM employees WHERE id = ?", (employee_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Employee not found")
        conn.execute(
            "UPDATE employees SET name = ?, role = ?, email = ? WHERE id = ?",
            (payload.name, payload.role, payload.email, employee_id),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM employees WHERE id = ?", (employee_id,)
        ).fetchone()
        return row_to_employee(row)
    finally:
        conn.close()


@app.delete("/api/employees/{employee_id}")
def delete_employee(employee_id: int):
    """Delete an employee (and their shifts), or 404 if missing."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM employees WHERE id = ?", (employee_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Employee not found")
        # Remove the employee's shifts first so no orphan rows remain.
        conn.execute("DELETE FROM shifts WHERE employee_id = ?", (employee_id,))
        conn.execute("DELETE FROM employees WHERE id = ?", (employee_id,))
        conn.commit()
        return {"message": "Employee deleted", "id": employee_id}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Shifts
# ---------------------------------------------------------------------------

# Maximum hours one employee may work in a single ISO week.
MAX_WEEKLY_HOURS = 40


@app.post("/api/shifts", response_model=ShiftOut, status_code=201)
def create_shift(payload: ShiftIn):
    """Create a shift for an employee.

    Rules:
    - The employee must exist (otherwise 404).
    - end_time must be after start_time (otherwise 422).
    - The new shift must not overlap another shift of the same
      employee on the same date (otherwise 409).
    - The employee's total hours in the ISO week of that date must
      not go over 40 hours (otherwise 409).
    """
    shift_date = parse_date(payload.date)
    start_minutes = parse_time(payload.start_time)
    end_minutes = parse_time(payload.end_time)

    if end_minutes <= start_minutes:
        raise HTTPException(
            status_code=422, detail="end_time must be after start_time"
        )

    # Length of the new shift in hours, e.g. 09:00-17:30 -> 8.5.
    new_hours = (end_minutes - start_minutes) / 60

    conn = get_connection()
    try:
        employee = conn.execute(
            "SELECT * FROM employees WHERE id = ?", (payload.employee_id,)
        ).fetchone()
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found")

        # All existing shifts of this employee (we check rules in Python).
        existing = conn.execute(
            "SELECT * FROM shifts WHERE employee_id = ?",
            (payload.employee_id,),
        ).fetchall()

        # Rule 1: no overlapping shift on the same date.
        # Two shifts overlap when: new_start < old_end AND old_start < new_end.
        for shift in existing:
            if shift["date"] != payload.date:
                continue
            old_start = parse_time(shift["start_time"])
            old_end = parse_time(shift["end_time"])
            if start_minutes < old_end and old_start < end_minutes:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Shift conflicts with an existing shift "
                        f"({shift['start_time']}-{shift['end_time']}) "
                        f"on {payload.date}"
                    ),
                )

        # Rule 2: weekly total must not exceed 40 hours.
        # ISO week = (iso_year, iso_week_number) of the shift date.
        new_iso_year, new_iso_week, _ = shift_date.isocalendar()
        weekly_hours = 0.0
        for shift in existing:
            other_date = parse_date(shift["date"])
            other_year, other_week, _ = other_date.isocalendar()
            if (other_year, other_week) == (new_iso_year, new_iso_week):
                weekly_hours += shift["hours"]

        if weekly_hours + new_hours > MAX_WEEKLY_HOURS:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Weekly hour limit exceeded: employee already has "
                    f"{weekly_hours:g} hours this week, adding "
                    f"{new_hours:g} would go over {MAX_WEEKLY_HOURS} hours"
                ),
            )

        cursor = conn.execute(
            """
            INSERT INTO shifts (employee_id, date, start_time, end_time, hours)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.employee_id,
                payload.date,
                payload.start_time,
                payload.end_time,
                new_hours,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM shifts WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return row_to_shift(row)
    finally:
        conn.close()


@app.get("/api/shifts", response_model=list[ShiftOut])
def list_shifts(employee_id: int | None = Query(default=None)):
    """Return all shifts, optionally filtered by ?employee_id=."""
    conn = get_connection()
    try:
        if employee_id is not None:
            rows = conn.execute(
                "SELECT * FROM shifts WHERE employee_id = ? ORDER BY date, start_time",
                (employee_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM shifts ORDER BY date, start_time"
            ).fetchall()
        return [row_to_shift(row) for row in rows]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

@app.get("/api/stats")
def get_stats():
    """Return totals, hours per employee and shift coverage by date."""
    conn = get_connection()
    try:
        total_employees = conn.execute(
            "SELECT COUNT(*) FROM employees"
        ).fetchone()[0]
        total_shifts = conn.execute("SELECT COUNT(*) FROM shifts").fetchone()[0]

        # Total hours for every employee (0 if they have no shifts yet).
        hours_rows = conn.execute(
            """
            SELECT e.id AS employee_id, e.name AS name,
                   COALESCE(SUM(s.hours), 0) AS total_hours
            FROM employees e
            LEFT JOIN shifts s ON s.employee_id = e.id
            GROUP BY e.id, e.name
            ORDER BY e.id
            """
        ).fetchall()
        hours_per_employee = [
            {
                "employee_id": row["employee_id"],
                "name": row["name"],
                "total_hours": float(row["total_hours"]),
            }
            for row in hours_rows
        ]

        # How many shifts are scheduled on each date.
        coverage_rows = conn.execute(
            """
            SELECT date, COUNT(*) AS shift_count
            FROM shifts
            GROUP BY date
            ORDER BY date
            """
        ).fetchall()
        coverage_by_date = [
            {"date": row["date"], "shift_count": row["shift_count"]}
            for row in coverage_rows
        ]

        return {
            "total_employees": total_employees,
            "total_shifts": total_shifts,
            "hours_per_employee": hours_per_employee,
            "coverage_by_date": coverage_by_date,
        }
    finally:
        conn.close()
