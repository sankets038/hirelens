import re
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.storage import connection, has_recruiter, init_db, now_iso, password_hash, token_hash

APP_DIR = Path(__file__).parent
DASHBOARD = APP_DIR / "dashboard"
COOKIE_NAME = "hirelens_session"
SESSION_HOURS = 12
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.@-]{3,80}$")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="HireLens", version="0.2.0", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=DASHBOARD / "assets"), name="assets")


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=12, max_length=200)


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    company: str = Field(default="", max_length=120)
    location: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=8000)
    min_experience_years: float | None = Field(default=None, ge=0, le=80)


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    company: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=8000)
    min_experience_years: float | None = Field(default=None, ge=0, le=80)
    status: Literal["open", "paused", "archived"] | None = None


def current_recruiter(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to continue.")
    now = now_iso()
    with connection() as conn:
        row = conn.execute(
            "SELECT r.id, r.username FROM sessions s JOIN recruiters r ON r.id=s.recruiter_id "
            "WHERE s.token_hash=? AND s.expires_at>?",
            (token_hash(token), now),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Your session expired. Sign in again.")
    return dict(row)


def issue_session(request: Request, response: Response, recruiter_id: int):
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    with connection() as conn:
        conn.execute("INSERT INTO sessions(token_hash, recruiter_id, expires_at) VALUES (?, ?, ?)",
                     (token_hash(token), recruiter_id, expires.isoformat()))
    response.set_cookie(COOKIE_NAME, token, max_age=SESSION_HOURS * 3600, httponly=True,
                        secure=(request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"),
                        samesite="lax", path="/")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(DASHBOARD / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "service": "HireLens"}


@app.get("/api/auth/state")
def auth_state():
    return {"needs_setup": not has_recruiter()}


@app.get("/api/auth/me")
def auth_me(recruiter: dict = Depends(current_recruiter)):
    return {"username": recruiter["username"]}


@app.post("/api/auth/setup")
def setup_account(payload: Credentials, request: Request, response: Response):
    username = payload.username.strip().lower()
    if not USERNAME_PATTERN.fullmatch(username):
        raise HTTPException(422, "Use 3–80 letters, numbers, underscores, dots, @ signs or hyphens for the username.")
    with connection() as conn:
        if conn.execute("SELECT 1 FROM recruiters LIMIT 1").fetchone():
            raise HTTPException(409, "The recruiter account is already set up. Sign in instead.")
        salt = secrets.token_bytes(16)
        cur = conn.execute("INSERT INTO recruiters(username, salt, password_hash, created_at) VALUES (?, ?, ?, ?)",
                           (username, salt, password_hash(payload.password, salt), now_iso()))
        recruiter_id = cur.lastrowid
    issue_session(request, response, recruiter_id)
    return {"username": username}


@app.post("/api/auth/login")
def login(payload: Credentials, request: Request, response: Response):
    username = payload.username.strip().lower()
    with connection() as conn:
        recruiter = conn.execute("SELECT id, username, salt, password_hash FROM recruiters WHERE username=?",
                                 (username,)).fetchone()
    if recruiter is None or not secrets.compare_digest(password_hash(payload.password, recruiter["salt"]),
                                                       recruiter["password_hash"]):
        raise HTTPException(401, "Username or password was not accepted.")
    issue_session(request, response, recruiter["id"])
    return {"username": recruiter["username"]}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE_NAME)
    if token:
        with connection() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(token),))
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax")
    return {"signed_out": True}


def job_dict(row):
    return {"id": row["id"], "title": row["title"], "company": row["company"],
            "location": row["location"], "description": row["description"],
            "min_experience_years": row["min_experience_years"], "status": row["status"],
            "created_at": row["created_at"], "updated_at": row["updated_at"]}


@app.get("/api/jobs")
def list_jobs(recruiter: dict = Depends(current_recruiter)):
    with connection() as conn:
        rows = conn.execute("SELECT * FROM jobs WHERE recruiter_id=? ORDER BY updated_at DESC, id DESC",
                            (recruiter["id"],)).fetchall()
    return [job_dict(row) for row in rows]


@app.post("/api/jobs", status_code=201)
def create_job(payload: JobCreate, recruiter: dict = Depends(current_recruiter)):
    title = payload.title.strip()
    if not title:
        raise HTTPException(422, "Enter a job title.")
    now = now_iso()
    with connection() as conn:
        cur = conn.execute("""INSERT INTO jobs(recruiter_id, title, company, location, description,
                          min_experience_years, status, created_at, updated_at)
                          VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?)""",
                           (recruiter["id"], title, payload.company.strip(), payload.location.strip(),
                            payload.description.strip(), payload.min_experience_years, now, now))
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (cur.lastrowid,)).fetchone()
    return job_dict(row)


@app.patch("/api/jobs/{job_id}")
def update_job(job_id: int, payload: JobUpdate, recruiter: dict = Depends(current_recruiter)):
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(422, "Choose a job field to update.")
    if "title" in values:
        values["title"] = (values["title"] or "").strip()
        if not values["title"]:
            raise HTTPException(422, "Enter a job title.")
    for field in ("company", "location", "description"):
        if field in values:
            values[field] = (values[field] or "").strip()
    if "status" in values and values["status"] is None:
        raise HTTPException(422, "Choose a valid job status.")
    values["updated_at"] = now_iso()
    columns = ", ".join(f"{field}=?" for field in values)
    args = [*values.values(), job_id, recruiter["id"]]
    with connection() as conn:
        result = conn.execute(f"UPDATE jobs SET {columns} WHERE id=? AND recruiter_id=?", args)
        if result.rowcount == 0:
            raise HTTPException(404, "Job not found.")
        row = conn.execute("SELECT * FROM jobs WHERE id=? AND recruiter_id=?", (job_id, recruiter["id"])).fetchone()
    return job_dict(row)
