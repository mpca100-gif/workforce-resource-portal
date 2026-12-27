"""Workforce Resource Portal (demo backend).

Full stack: React + FastAPI + PostgreSQL + SQLAlchemy.
This runnable version uses in-memory storage; production persists via
SQLAlchemy models to PostgreSQL (DATABASE_URL from environment).
Run: pip install fastapi uvicorn pydantic && uvicorn main:app --reload
"""
from collections import Counter
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Workforce Resource Portal")

employees: List[dict] = []
shifts: List[dict] = []
_next_emp, _next_shift = 1, 1


class EmployeeIn(BaseModel):
    name: str
    role: str
    department: str
    email: Optional[str] = None


class ShiftIn(BaseModel):
    employee_id: int
    start: datetime
    end: datetime
    location: Optional[str] = None


def get_employee(emp_id: int) -> dict:
    emp = next((e for e in employees if e["id"] == emp_id), None)
    if emp is None:
        raise HTTPException(404, "employee not found")
    return emp


@app.post("/api/employees", status_code=201)
def create_employee(emp: EmployeeIn):
    global _next_emp
    record = {"id": _next_emp, **emp.model_dump()}
    _next_emp += 1
    employees.append(record)
    return record


@app.get("/api/employees")
def list_employees(department: Optional[str] = None):
    return [e for e in employees if department is None or e["department"] == department]


@app.get("/api/employees/{emp_id}")
def read_employee(emp_id: int):
    return get_employee(emp_id)


@app.put("/api/employees/{emp_id}")
def update_employee(emp_id: int, emp: EmployeeIn):
    record = get_employee(emp_id)
    record.update(emp.model_dump())
    return record


@app.delete("/api/employees/{emp_id}")
def delete_employee(emp_id: int):
    record = get_employee(emp_id)
    employees.remove(record)
    return {"deleted": emp_id}


@app.post("/api/shifts", status_code=201)
def create_shift(shift: ShiftIn):
    """Create a shift with overlap conflict detection."""
    global _next_shift
    get_employee(shift.employee_id)
    if shift.end <= shift.start:
        raise HTTPException(422, "shift end must be after start")
    for s in shifts:
        if s["employee_id"] == shift.employee_id and shift.start < s["end"] and s["start"] < shift.end:
            raise HTTPException(409, f"shift conflict with existing shift {s['id']}")
    record = {"id": _next_shift, **shift.model_dump()}
    _next_shift += 1
    shifts.append(record)
    return record


@app.get("/api/shifts")
def list_shifts(employee_id: Optional[int] = None):
    return [s for s in shifts if employee_id is None or s["employee_id"] == employee_id]


@app.get("/api/stats")
def stats():
    return {
        "total_employees": len(employees),
        "total_shifts": len(shifts),
        "by_department": dict(Counter(e["department"] for e in employees)),
        "by_role": dict(Counter(e["role"] for e in employees)),
        "scheduled_hours": round(sum((s["end"] - s["start"]).total_seconds() / 3600 for s in shifts), 2),
    }
