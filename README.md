# workforce-resource-portal

**Python Full-Stack Workforce Resource Portal** — manage employees, departments and shift scheduling with automatic conflict detection.

## Features
- Full employee CRUD (create, read, update, delete)
- Shift scheduling with **conflict detection** (overlapping shifts for the same employee are rejected)
- Workforce statistics dashboard data (headcount, department breakdown, shift totals)
- Relational data modelling with ORM migrations-ready structure
- React frontend consuming a typed REST API

## Tech Stack
- **React** — frontend portal UI
- **FastAPI (Python)** — REST API backend
- **PostgreSQL** — relational database
- **SQLAlchemy** — ORM / data layer

## API Endpoints
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/employees` | Create employee |
| GET | `/api/employees` | List employees |
| GET | `/api/employees/{id}` | Get employee |
| PUT | `/api/employees/{id}` | Update employee |
| DELETE | `/api/employees/{id}` | Delete employee |
| POST | `/api/shifts` | Create shift (conflict-checked) |
| GET | `/api/shifts` | List shifts |
| GET | `/api/stats` | Workforce statistics |

## Run Instructions
```bash
pip install fastapi uvicorn pydantic sqlalchemy psycopg2-binary
uvicorn main:app --reload --port 8000
# Open http://localhost:8000/docs
```
Set `DATABASE_URL` via environment variable for PostgreSQL in production (never commit credentials).

## Notes
`main.py` is a small runnable FastAPI version with in-memory storage implementing CRUD, shift conflict detection and stats. No passwords or personal data are included.
