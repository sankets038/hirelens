import hashlib
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = Path(os.getenv("HIRELENS_DB_PATH", ROOT / "data" / "hirelens.sqlite3"))


@contextmanager
def connection():
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATA_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS recruiters (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            salt BLOB NOT NULL,
            password_hash BLOB NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            recruiter_id INTEGER NOT NULL REFERENCES recruiters(id) ON DELETE CASCADE,
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY,
            recruiter_id INTEGER NOT NULL REFERENCES recruiters(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            company TEXT NOT NULL DEFAULT '',
            location TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            min_experience_years REAL,
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY,
            recruiter_id INTEGER NOT NULL REFERENCES recruiters(id) ON DELETE CASCADE,
            full_name TEXT NOT NULL,
            email TEXT,
            experience_years REAL,
            experience_summary TEXT NOT NULL DEFAULT '',
            resume_filename TEXT,
            resume_text TEXT,
            resume_pdf BLOB,
            resume_sha256 TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(recruiter_id, resume_sha256)
        );
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY,
            recruiter_id INTEGER NOT NULL REFERENCES recruiters(id) ON DELETE CASCADE,
            job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            UNIQUE(job_id, candidate_id)
        );
        CREATE TABLE IF NOT EXISTS resume_evidence (
            id INTEGER PRIMARY KEY,
            recruiter_id INTEGER NOT NULL REFERENCES recruiters(id) ON DELETE CASCADE,
            candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
            category TEXT NOT NULL,
            claim TEXT NOT NULL,
            excerpt TEXT NOT NULL,
            source_page INTEGER NOT NULL,
            review_status TEXT NOT NULL DEFAULT 'unreviewed',
            reviewed_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_evidence_candidate ON resume_evidence(recruiter_id, candidate_id, id);
        CREATE INDEX IF NOT EXISTS idx_jobs_recruiter ON jobs(recruiter_id, status, created_at);
        CREATE INDEX IF NOT EXISTS idx_candidates_recruiter ON candidates(recruiter_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_applications_job ON applications(recruiter_id, job_id, status, created_at);
        CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON sessions(expires_at);
        """)


def password_hash(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def has_recruiter() -> bool:
    with connection() as conn:
        return conn.execute("SELECT 1 FROM recruiters LIMIT 1").fetchone() is not None
