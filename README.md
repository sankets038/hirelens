# HireLens

A fresh recruiter workspace project. Day 1 delivers the dashboard shell and local health route; the checklist and eight-day plan are in `PROJECT_PLAN.md`.

## Run locally

Use Python 3.11 or newer:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/` for the dashboard and `http://127.0.0.1:8000/health` for the service check.

The dashboard currently uses sample display data. Candidate management, screening, and other workflow features are scheduled in the project plan.
