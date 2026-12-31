import sqlite3
import uuid
from pathlib import Path

from app.schemas.cv_schema import CVExtraction
from contextlib import contextmanager

DATABASE_PATH = Path("data/cv_app.sqlite")

@contextmanager
def get_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS saved_cvs (
                cv_id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                raw_cv TEXT NOT NULL,
                cv_data TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()

        yield connection

        # Commit INSERT, UPDATE, and DELETE operations.
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

def save_cv(cv_data: CVExtraction, raw_cv: str) -> str:
    """Save a parsed CV and return its unique ID."""
    cv_id = str(uuid.uuid4())

    full_name = cv_data.full_name

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO saved_cvs (cv_id, full_name, raw_cv, cv_data)
            VALUES (?, ?, ?, ?)
            """,
            (
                cv_id,
                full_name or "Unknown",
                raw_cv,
                cv_data.model_dump_json(),
            ),
        )

    return cv_id


def list_saved_cvs() -> list[dict]:
    """Return saved CV summaries, newest first."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT cv_id, full_name, created_at
            FROM saved_cvs
            ORDER BY created_at DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


def load_cv(cv_id: str) -> dict | None:
    """Load one saved CV by its ID."""
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT cv_id, full_name, raw_cv, cv_data, created_at
            FROM saved_cvs
            WHERE cv_id = ?
            """,
            (cv_id,),
        ).fetchone()

    if row is None:
        return None

    return {
        "cv_id": row["cv_id"],
        "full_name": row["full_name"],
        "raw_cv": row["raw_cv"],
        "cv_data": CVExtraction.model_validate_json(row["cv_data"]),
        "created_at": row["created_at"],
    }
