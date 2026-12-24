# HireLens

HireLens is a recruiter workspace for managing roles and candidate applications. It is being built in a separate repository with its own source and commit history.

## Current features

- Recruiter account setup, sign-in, and protected sessions
- Create, edit, pause, archive, and restore jobs
- Add candidate profiles and attach them to open jobs
- Upload text-based PDF resumes, extract selectable text, and review the text or original PDF
- Duplicate resume detection and private, authenticated resume access
- Resume evidence extraction for skills, work history, education, and projects, with page citations and recruiter review states

## Run locally

Use Python 3.11 or newer:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/` for the dashboard and `http://127.0.0.1:8000/health` for the service check.

## Planned features

AI-assisted screening with keyword fallback, explainable scores and ranks, experience verification, candidate comparison, interview question drafts, recruiter decisions and history, CSV and print-friendly reports, optional Redis caching, PostgreSQL persistence, deployment configuration, and evaluator documentation are still to be built.
