"""Start with python -m uvicorn frontend.app:app --port 8000 from the project root."""
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from backend.main import app

BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR.parent / "powerbi" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/reports", StaticFiles(directory=REPORTS_DIR), name="reports")
app.mount("/dashboard", StaticFiles(directory=BASE_DIR / "static", html=True), name="dashboard")
