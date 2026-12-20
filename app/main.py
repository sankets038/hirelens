from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

APP_DIR = Path(__file__).parent
DASHBOARD = APP_DIR / "dashboard"

app = FastAPI(title="HireLens", version="0.1.0")
app.mount("/assets", StaticFiles(directory=DASHBOARD / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(DASHBOARD / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "service": "HireLens"}
