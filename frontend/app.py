"""Unified ASGI entrypoint (`uvicorn frontend.app:app --port 8000` or `python frontend/app.py`)."""
import os
import sys
from pathlib import Path

for _env_key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_env_key, "1")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.database.data_loader import db
from backend.main import app

BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR.parent / "powerbi" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


@app.get("/reports/{report_name}", tags=["Reports"])
def serve_report(report_name: str) -> FileResponse:
    """Serve PDF/HTML management reports, regenerating lazily on demand if workspace changed."""
    if db.reports_dirty:
        try:
            from src.generate_reports import generate_all, generate_from_dataframes

            if db.dataset_mode == "custom" and db.customers_df is not None and db.products_df is not None:
                generate_from_dataframes(
                    db.customers_df,
                    db.products_df,
                    db.live_snapshots.get("overview", {}),
                    custom_models=(db.custom_evaluation or {}).get("models", []),
                )
            else:
                generate_all()
        except Exception as err:  # noqa: BLE001
            print(f"[Reports] Notice: on-demand report generation skipped ({err})")
        db.reports_dirty = False

    target = (REPORTS_DIR / report_name).resolve()
    if target.parent != REPORTS_DIR.resolve() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"Report '{report_name}' not found.")
    return FileResponse(target)


app.mount("/dashboard", StaticFiles(directory=BASE_DIR / "static", html=True), name="dashboard")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("frontend.app:app", host="127.0.0.1", port=8000, reload=True)
