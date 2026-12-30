"""SQLite database layer for the Workforce Portal backend.

Only the Python standard library (sqlite3) is used here.
The database file path can be changed with the APP_DB_PATH
environment variable. By default it is app.db in this folder.
"""

import os
import sqlite3

# Folder where this file lives.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Database file path. Tests set APP_DB_PATH to a temp file.
DB_PATH = os.environ.get("APP_DB_PATH", os.path.join(BASE_DIR, "app.db"))


def get_connection():
    """Open a new SQLite connection and return rows as dict-like objects."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Sample employees added on first startup so the demo has data.
SAMPLE_EMPLOYEES = [
    ("Priya Sharma", "Manager", "priya.sharma@example.com"),
    ("Rahul Verma", "Developer", "rahul.verma@example.com"),
    ("Ananya Iyer", "Designer", "ananya.iyer@example.com"),
    ("Arjun Singh", "Support Engineer", "arjun.singh@example.com"),
]


def init_db():
    """Create the tables if they do not exist and seed sample employees."""
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                email TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL REFERENCES employees(id),
                date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                hours REAL NOT NULL
            )
            """
        )
        # Seed sample employees only when the table is empty.
        count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO employees (name, role, email) VALUES (?, ?, ?)",
                SAMPLE_EMPLOYEES,
            )
        conn.commit()
    finally:
        conn.close()
