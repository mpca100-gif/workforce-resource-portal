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

## Wired Frontend + Real Backend

The `index.html` frontend (vanilla JS) is wired to the real FastAPI backend in `backend/` (SQLite storage). When the backend is reachable the UI shows a **LIVE BACKEND** badge; otherwise it falls back to simulated/demo data.

### Tech Stack (wired version)
- FastAPI + Uvicorn (Python) backend in `backend/`
- SQLite database (`backend/database.py`)
- Vanilla JS frontend (`index.html`)
- Tests: `backend/test_api.py`

### Run Instructions
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --port 8003
```
Then open `index.html` in your browser. The **LIVE BACKEND** badge confirms the frontend is talking to the backend on port 8003.

### Main Endpoints
- `GET /api/employees` / `POST /api/employees` — list / add employees
- `GET /api/shifts` / `POST /api/shifts` — list / assign shifts (overlapping shift returns `409 Conflict`)
- `GET /api/stats` — workforce statistics
