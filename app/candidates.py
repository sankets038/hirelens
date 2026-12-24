import hashlib
import sqlite3
from io import BytesIO
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field
from pypdf import PdfReader

from app.security import current_recruiter
from app.storage import connection, now_iso
from app.services.profile_analyzer import analyze_candidate_resume

router = APIRouter()
MAX_RESUME_BYTES = 10 * 1024 * 1024


class CandidateCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: str | None = Field(default=None, max_length=320)
    experience_years: float | None = Field(default=None, ge=0, le=80)
    experience_summary: str = Field(default="", max_length=2000)


class CandidateUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(default=None, max_length=320)
    experience_years: float | None = Field(default=None, ge=0, le=80)
    experience_summary: str | None = Field(default=None, max_length=2000)


class ApplicationCreate(BaseModel):
    candidate_id: int = Field(gt=0)


class EvidenceReview(BaseModel):
    review_status: Literal["unreviewed", "verified", "needs_followup"]


def candidate_dict(row):
    return {
        "id": row["id"], "full_name": row["full_name"], "email": row["email"],
        "experience_years": row["experience_years"], "experience_summary": row["experience_summary"],
        "resume_filename": row["resume_filename"], "has_resume": bool(row["resume_pdf"] or row["resume_text"]),
        "created_at": row["created_at"], "updated_at": row["updated_at"],
    }


def application_dict(row):
    return {
        "id": row["application_id"], "job_id": row["job_id"], "candidate_id": row["candidate_id"],
        "status": row["status"], "created_at": row["created_at"],
        "candidate": {
            "id": row["candidate_id"], "full_name": row["full_name"], "email": row["email"],
            "experience_years": row["experience_years"], "resume_filename": row["resume_filename"],
            "has_resume": bool(row["resume_pdf"] or row["resume_text"]),
        },
    }


def owned_job(conn, job_id: int, recruiter_id: int):
    row = conn.execute("SELECT id, status FROM jobs WHERE id=? AND recruiter_id=?", (job_id, recruiter_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Job not found.")
    return row


def store_resume_evidence(conn, recruiter_id: int, candidate_id: int, page_texts: list[str]):
    if conn.execute("SELECT 1 FROM resume_evidence WHERE recruiter_id=? AND candidate_id=? LIMIT 1",
                    (recruiter_id, candidate_id)).fetchone():
        return
    text = "\n".join(page_texts)
    analysis = analyze_candidate_resume(text)
    records = []
    project_names = {item["skill"] for item in analysis["projects"]}
    for finding in analysis["skill_evidence"]:
        category = "Projects" if finding["skill"] in project_names else "Skills"
        for quote in finding["evidence"]:
            records.append((category, finding["skill"], quote))
    for item in analysis["education"]:
        for quote in item["evidence"]:
            records.append(("Education", item["degree"], quote))
    for quote in analysis["experience_evidence"]:
        records.append(("Work history", "Experience stated in resume", quote))
    for internship in analysis["internships"]:
        for quote in internship["evidence"]:
            records.append(("Work history", f"Internship duration: {internship['months']} months", quote))
    now = now_iso()
    for category, claim, excerpt in records:
        excerpt = " ".join(excerpt.split())[:500]
        if not excerpt:
            continue
        source_page = next((index for index, page_text in enumerate(page_texts, start=1)
                            if excerpt.casefold()[:80] in " ".join(page_text.split()).casefold()), 1)
        conn.execute("""INSERT INTO resume_evidence(recruiter_id, candidate_id, category, claim,
                      excerpt, source_page, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                     (recruiter_id, candidate_id, category, claim[:180], excerpt, source_page, now))


@router.get("/candidates")
def list_candidates(recruiter: dict = Depends(current_recruiter)):
    with connection() as conn:
        rows = conn.execute("SELECT * FROM candidates WHERE recruiter_id=? ORDER BY updated_at DESC, id DESC",
                            (recruiter["id"],)).fetchall()
    return [candidate_dict(row) for row in rows]


@router.post("/candidates", status_code=status.HTTP_201_CREATED)
def create_candidate(payload: CandidateCreate, recruiter: dict = Depends(current_recruiter)):
    name = payload.full_name.strip()
    if not name:
        raise HTTPException(422, "Enter the candidate's name.")
    now = now_iso()
    try:
        with connection() as conn:
            cur = conn.execute("""INSERT INTO candidates(recruiter_id, full_name, email, experience_years,
                              experience_summary, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                               (recruiter["id"], name, payload.email.strip().lower() if payload.email and payload.email.strip() else None,
                                payload.experience_years, payload.experience_summary.strip(), now, now))
            row = conn.execute("SELECT * FROM candidates WHERE id=?", (cur.lastrowid,)).fetchone()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "A candidate with those details could not be saved.") from exc
    return candidate_dict(row)


@router.get("/candidates/{candidate_id}")
def get_candidate(candidate_id: int, recruiter: dict = Depends(current_recruiter)):
    with connection() as conn:
        row = conn.execute("SELECT * FROM candidates WHERE id=? AND recruiter_id=?",
                           (candidate_id, recruiter["id"])).fetchone()
    if row is None:
        raise HTTPException(404, "Candidate not found.")
    return candidate_dict(row)


@router.patch("/candidates/{candidate_id}")
def update_candidate(candidate_id: int, payload: CandidateUpdate, recruiter: dict = Depends(current_recruiter)):
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(422, "Choose a candidate field to update.")
    if "full_name" in values:
        values["full_name"] = (values["full_name"] or "").strip()
        if not values["full_name"]:
            raise HTTPException(422, "Enter the candidate's name.")
    if "email" in values:
        values["email"] = normalize_email(values["email"])
    if "experience_summary" in values:
        values["experience_summary"] = (values["experience_summary"] or "").strip()
    values["updated_at"] = now_iso()
    columns = ", ".join(f"{name}=?" for name in values)
    with connection() as conn:
        result = conn.execute(f"UPDATE candidates SET {columns} WHERE id=? AND recruiter_id=?",
                              [*values.values(), candidate_id, recruiter["id"]])
        if result.rowcount == 0:
            raise HTTPException(404, "Candidate not found.")
        row = conn.execute("SELECT * FROM candidates WHERE id=?", (candidate_id,)).fetchone()
    return candidate_dict(row)


@router.get("/jobs/{job_id}/applications")
def list_job_applications(job_id: int, recruiter: dict = Depends(current_recruiter)):
    with connection() as conn:
        owned_job(conn, job_id, recruiter["id"])
        rows = conn.execute("""SELECT a.id AS application_id, a.job_id, a.candidate_id, a.status,
                          a.created_at, c.full_name, c.email, c.experience_years, c.resume_filename,
                          c.resume_pdf, c.resume_text FROM applications a JOIN candidates c ON c.id=a.candidate_id
                          WHERE a.job_id=? AND a.recruiter_id=? ORDER BY a.created_at DESC, a.id DESC""",
                            (job_id, recruiter["id"])).fetchall()
    return [application_dict(row) for row in rows]


@router.post("/jobs/{job_id}/applications", status_code=status.HTTP_201_CREATED)
def attach_candidate(job_id: int, payload: ApplicationCreate, recruiter: dict = Depends(current_recruiter)):
    try:
        with connection() as conn:
            job = owned_job(conn, job_id, recruiter["id"])
            if job["status"] != "open":
                raise HTTPException(409, "Reopen this job before adding candidates.")
            candidate = conn.execute("SELECT id FROM candidates WHERE id=? AND recruiter_id=?",
                                     (payload.candidate_id, recruiter["id"])).fetchone()
            if candidate is None:
                raise HTTPException(404, "Candidate not found.")
            now = now_iso()
            cur = conn.execute("INSERT INTO applications(recruiter_id, job_id, candidate_id, created_at) VALUES (?, ?, ?, ?)",
                               (recruiter["id"], job_id, payload.candidate_id, now))
            row = conn.execute("""SELECT a.id AS application_id, a.job_id, a.candidate_id, a.status,
                              a.created_at, c.full_name, c.email, c.experience_years, c.resume_filename,
                              c.resume_pdf, c.resume_text FROM applications a JOIN candidates c ON c.id=a.candidate_id
                              WHERE a.id=?""", (cur.lastrowid,)).fetchone()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "This candidate is already attached to the job.") from exc
    return application_dict(row)


@router.get("/applications/{application_id}/resume")
def read_resume(application_id: int, response: Response, recruiter: dict = Depends(current_recruiter)):
    with connection() as conn:
        row = conn.execute("""SELECT c.resume_filename, c.resume_text, c.resume_pdf FROM applications a
                          JOIN candidates c ON c.id=a.candidate_id WHERE a.id=? AND a.recruiter_id=?
                          AND a.status='active'""", (application_id, recruiter["id"])).fetchone()
    if row is None:
        raise HTTPException(404, "Application not found.")
    with connection() as conn:
        evidence = conn.execute("""SELECT e.id, e.category, e.claim, e.excerpt, e.source_page,
                                  e.review_status, e.reviewed_at FROM resume_evidence e
                                  JOIN applications a ON a.candidate_id=e.candidate_id
                                  WHERE a.id=? AND a.recruiter_id=? ORDER BY e.id""",
                                (application_id, recruiter["id"])).fetchall()
        if not evidence and row["resume_pdf"]:
            try:
                reader = PdfReader(BytesIO(row["resume_pdf"]), strict=False)
                store_resume_evidence(conn, recruiter["id"],
                                      conn.execute("SELECT candidate_id FROM applications WHERE id=?",
                                                   (application_id,)).fetchone()["candidate_id"],
                                      [page.extract_text() or "" for page in reader.pages])
                evidence = conn.execute("""SELECT e.id, e.category, e.claim, e.excerpt, e.source_page,
                                          e.review_status, e.reviewed_at FROM resume_evidence e
                                          JOIN applications a ON a.candidate_id=e.candidate_id
                                          WHERE a.id=? AND a.recruiter_id=? ORDER BY e.id""",
                                        (application_id, recruiter["id"])).fetchall()
            except Exception:
                evidence = []
    response.headers["Cache-Control"] = "private, no-store"
    return {"filename": row["resume_filename"], "text": row["resume_text"],
            "has_pdf": row["resume_pdf"] is not None,
            "evidence": [dict(item) for item in evidence]}


@router.patch("/applications/{application_id}/evidence/{evidence_id}")
def review_resume_evidence(application_id: int, evidence_id: int, payload: EvidenceReview,
                           recruiter: dict = Depends(current_recruiter)):
    now = now_iso() if payload.review_status != "unreviewed" else None
    with connection() as conn:
        result = conn.execute("""UPDATE resume_evidence SET review_status=?, reviewed_at=?
                              WHERE id=? AND recruiter_id=? AND candidate_id=(
                                  SELECT candidate_id FROM applications WHERE id=? AND recruiter_id=? AND status='active'
                              )""", (payload.review_status, now, evidence_id, recruiter["id"],
                                    application_id, recruiter["id"]))
        if result.rowcount == 0:
            raise HTTPException(404, "Resume evidence not found.")
        row = conn.execute("SELECT id, review_status, reviewed_at FROM resume_evidence WHERE id=?",
                           (evidence_id,)).fetchone()
    return dict(row)


@router.get("/applications/{application_id}/resume/pdf")
def open_resume_pdf(application_id: int, recruiter: dict = Depends(current_recruiter)):
    with connection() as conn:
        row = conn.execute("""SELECT c.resume_pdf, c.resume_filename FROM applications a
                          JOIN candidates c ON c.id=a.candidate_id WHERE a.id=? AND a.recruiter_id=?
                          AND a.status='active'""", (application_id, recruiter["id"])).fetchone()
    if row is None or row["resume_pdf"] is None:
        raise HTTPException(404, "Original PDF is unavailable.")
    filename = (row["resume_filename"] or "resume.pdf").replace('"', "")
    return Response(row["resume_pdf"], media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="{filename}"',
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })

@router.post("/jobs/{job_id}/applications/upload", status_code=status.HTTP_201_CREATED)
async def upload_resume_for_job(
    job_id: int,
    full_name: str = Form(min_length=1, max_length=200),
    resume: UploadFile = File(),
    email: str | None = Form(default=None, max_length=320),
    recruiter: dict = Depends(current_recruiter),
):
    filename = Path(resume.filename or "").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(415, "Upload a PDF resume.")
    contents = await resume.read(MAX_RESUME_BYTES + 1)
    if len(contents) > MAX_RESUME_BYTES:
        raise HTTPException(413, "Resume must be 10 MB or smaller.")
    try:
        reader = PdfReader(BytesIO(contents), strict=False)
        if reader.is_encrypted:
            if not reader.decrypt(""):
                raise HTTPException(422, "This PDF is password protected. Upload an unlocked copy.")
        page_texts = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(page_texts).strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "HireLens could not read this PDF. Try exporting it again as a PDF.") from exc
    if not text:
        raise HTTPException(422, "This PDF has no selectable text. Upload a text-based PDF resume.")

    name = full_name.strip()
    if not name:
        raise HTTPException(422, "Enter the candidate's name.")
    normalized_email = email.strip().lower() if email and email.strip() else None
    digest = hashlib.sha256(contents).hexdigest()
    now = now_iso()
    try:
        with connection() as conn:
            job = owned_job(conn, job_id, recruiter["id"])
            if job["status"] != "open":
                raise HTTPException(409, "Reopen this job before adding candidates.")
            candidate = conn.execute("SELECT * FROM candidates WHERE recruiter_id=? AND resume_sha256=?",
                                     (recruiter["id"], digest)).fetchone()
            if candidate is None:
                cur = conn.execute("""INSERT INTO candidates(recruiter_id, full_name, email, resume_filename,
                                  resume_text, resume_pdf, resume_sha256, created_at, updated_at)
                                  VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                   (recruiter["id"], name, normalized_email, filename, text, contents,
                                    digest, now, now))
                candidate_id = cur.lastrowid
            else:
                candidate_id = candidate["id"]
                name = candidate["full_name"]
            store_resume_evidence(conn, recruiter["id"], candidate_id, page_texts)
            cur = conn.execute("INSERT INTO applications(recruiter_id, job_id, candidate_id, created_at) VALUES (?, ?, ?, ?)",
                               (recruiter["id"], job_id, candidate_id, now))
            application_id = cur.lastrowid
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "This candidate or resume is already attached to the job.") from exc
    return {"application_id": application_id, "job_id": job_id, "candidate_id": candidate_id,
            "candidate_name": name, "resume_filename": filename, "extracted_characters": len(text)}
