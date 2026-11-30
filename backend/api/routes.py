"""
FastAPI Routes Definition
E-Commerce Intelligence & Decision Support Platform
"""

import os
import sys
from typing import Annotated

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile

from backend.database.data_loader import db
from backend.services.analytics_service import AnalyticsService
from backend.services.dataset_service import DatasetService
from backend.services.recommendation_service import RecommendationService

router = APIRouter()


@router.get("/health", tags=["System"])
def health_check():
    """Check API health and active business workspace state."""
    if not db.is_loaded:
        db.load_all()
    return {
        "status": "healthy",
        "service": "E-Commerce Intelligence & Decision Support API",
        "version": "1.0.0",
        "workspace_id": db.workspace_id,
        "dataset_mode": db.dataset_mode,
        "dataset_name": db.dataset_name,
        "ml_activated": db.ml_activated,
        "active_engine": db.active_engine,
        "uploaded_at": db.uploaded_at,
    }


@router.get("/kpis", tags=["Analytics"])
def get_platform_kpis():
    """Get business intelligence KPIs for the active workspace."""
    return AnalyticsService.get_platform_kpis()


@router.get("/recommendations/{customer_id}", tags=["Recommendations"])
def get_customer_recommendations(
    customer_id: int,
    model: str = Query(
        default="decision_tree",
        description="Model: 'decision_tree', 'logistic_regression', or 'popularity'",
    ),
):
    """Get Top-5 product recommendations using active business models or fallback."""
    return RecommendationService.get_recommendations(customer_id=customer_id, model=model)


@router.get("/customers/{customer_id}", tags=["Customer Intelligence"])
def get_customer_profile(customer_id: int):
    """Get detailed RFM metrics and segment for a customer ID."""
    profile = AnalyticsService.get_customer_profile(customer_id=customer_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Customer ID {customer_id} was not found in active dataset records.")
    return profile


@router.get("/products/popular", tags=["Catalog"])
def get_popular_products():
    """Get Top 5 Bestselling products from the active workspace."""
    return {"title": "Top 5 Popular Products", "products": RecommendationService.get_top_popular_products()}


@router.get("/products/search", tags=["Catalog"])
def search_products(
    query: str = Query(default="", description="Keyword in product description or StockCode"),
    limit: int = Query(default=10, ge=1, le=50, description="Max products to return (1-50)"),
):
    """Search product catalog by name or StockCode."""
    return {"query": query, "results": AnalyticsService.search_products(query=query, limit=limit)}


@router.get("/models/benchmarks", tags=["ML Evaluation"])
def get_model_benchmarks():
    """Return model evaluation metrics for the active workspace (UCI or custom business)."""
    if not db.is_loaded:
        db.load_all()
    if db.dataset_mode == "custom" and db.custom_evaluation is not None:
        return {
            "metric": "Hit-Rate@5",
            "workspace_id": db.workspace_id,
            "dataset_name": db.dataset_name,
            "evaluation_cohort": f"{db.custom_evaluation.get('test_customers', 0)} Held-Out Business Customers",
            "retrained": db.custom_evaluation.get("retrained", False),
            "ml_activated": db.ml_activated,
            "active_engine": db.active_engine,
            "activation_reason": db.custom_evaluation.get("reason", ""),
            "models": AnalyticsService.get_model_benchmarks(),
            "statistical_tests": [],
        }

    return {
        "metric": "Hit-Rate@5",
        "workspace_id": "default",
        "dataset_name": db.dataset_name,
        "evaluation_cohort": "781 Test Customers (Jun-Dec 2011)",
        "retrained": True,
        "ml_activated": True,
        "active_engine": "decision_tree",
        "activation_reason": "Decision Tree achieved highest Hit-Rate@5 (76.06%) with statistically significant lift over Popularity (McNemar p < 0.001).",
        "models": AnalyticsService.get_model_benchmarks(),
        "statistical_tests": AnalyticsService.get_statistical_tests(),
    }


@router.post("/dataset/upload", tags=["Live Dataset"])
async def upload_dataset(
    file: Annotated[UploadFile, File()],
    business_name: Annotated[str | None, Form()] = None,
):
    """Upload a business retail file (.csv or .xlsx), retrain & evaluate models, and isolate workspace."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        summary = DatasetService.process_and_activate(file.filename, content, business_name=business_name)
        del content
        if db.customers_df is not None and db.products_df is not None:
            try:
                from src.generate_reports import generate_from_dataframes

                generate_from_dataframes(
                    db.customers_df,
                    db.products_df,
                    db.live_snapshots.get("overview", {}),
                    custom_models=summary["evaluation"].get("models", []),
                )
            except Exception as report_err:  # noqa: BLE001
                print(f"[Reports] Notice: skipped live report regeneration ({report_err})")
        return summary
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Failed to process dataset: {err}") from err


@router.post("/dataset/reset", tags=["Live Dataset"])
def reset_dataset():
    """Switch back to default UCI Online Retail II workspace and regenerate default reports."""
    from src.generate_reports import generate_all

    res = DatasetService.reset_to_default()
    generate_all()
    return res


@router.get("/workspaces", tags=["Workspaces"])
def list_workspaces():
    """List all isolated business workspaces loaded in memory."""
    return {"active_workspace": db.workspace_id, "workspaces": DatasetService.list_workspaces()}


@router.post("/workspaces/select/{workspace_id}", tags=["Workspaces"])
def select_workspace(workspace_id: str):
    """Switch between previously uploaded business workspaces without mixing data."""
    res = DatasetService.select_workspace(workspace_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Workspace '{workspace_id}' not found.")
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
    except Exception as report_err:  # noqa: BLE001
        print(f"[Reports] Notice: skipped report regeneration on switch ({report_err})")
    return res


@router.get("/live/snapshot/{name}", tags=["Live Dataset"])
def get_live_snapshot(name: str):
    """Serve live computed JSON snapshots for the active custom workspace."""
    if db.dataset_mode != "custom":
        raise HTTPException(status_code=404, detail="No custom dataset currently active.")
    if name in db.live_snapshots:
        return db.live_snapshots[name]
    raise HTTPException(status_code=404, detail=f"Snapshot '{name}' not found.")


@router.get("/live/sku/{stock_code}", tags=["Live Dataset"])
def get_live_sku_detail(stock_code: str):
    """Serve monthly trend & buyer IDs for a SKU in the active custom workspace."""
    if db.dataset_mode != "custom":
        raise HTTPException(status_code=404, detail="No custom dataset currently active.")
    return db.live_snapshots.get("sku_details", {}).get(stock_code, {"monthly": {}, "basket": 0.0, "related": [], "buyers": []})
