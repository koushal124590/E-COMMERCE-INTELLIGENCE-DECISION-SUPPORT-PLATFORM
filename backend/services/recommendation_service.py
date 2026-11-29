"""
Recommendation Service Module
E-Commerce Intelligence & Decision Support Platform

==============================================================================
STUDENT GUIDE / VIVA CHEAT SHEET:
------------------------------------------------------------------------------
What does this service do?
- Generates Top-5 product recommendations for any customer ID.
- Supports 3 recommendation engines:
    1. Decision Tree (Personalized ML model - Best performer, Hit-Rate: 76.06%)
    2. Logistic Regression (Personalized ML model - Linear baseline, Hit-Rate: 75.03%)
    3. Popularity Baseline (Non-personalized - Top 5 bestselling items)

Live ML Inference (Works on ANY Uploaded Dataset!):
- When a user uploads a brand-new CSV/Excel dataset (or asks about a customer
  not in the precomputed cache), this service builds the 19 exact RFM + Product +
  Interaction features live and scores Top-500 candidate products using the
  trained Scikit-Learn Decision Tree or Logistic Regression model!
- If the customer ID has never purchased anything (Cold-Start), it safely
  recommends the Top 5 most popular bestsellers.
==============================================================================
"""

import os
import sys
from typing import Any

import numpy as np
import pandas as pd

# Ensure project root is in sys.path so direct execution works without ModuleNotFoundError
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.database.config import check_db_connection, get_session_factory
from backend.database.data_loader import db
from backend.database.models import Customer as CustomerModel
from backend.database.models import Product as ProductModel
from backend.database.models import Recommendation as RecommendationModel


class RecommendationService:
    """
    Handles recommendation generation, database lookups, live ML scoring, and cold-start fallback.
    """

    @staticmethod
    def get_recommendations(customer_id: int, model: str = "decision_tree") -> dict[str, Any]:
        """
        Returns personalized Top-5 product recommendations for a customer.

        Logic Flow:
        1. Normalize requested model name ('decision_tree', 'logistic_regression', 'popularity').
        2. In default UCI mode, try PostgreSQL first if connected.
        3. In custom dataset mode (or if DB is offline / record missing), check memory / live ML scoring.
        4. If customer ID is completely unknown, apply Cold-Start fallback (Top 5 popular).
        """
        if not db.is_loaded:
            db.load_all()

        # Step 1: Normalize requested model name
        model_clean = model.lower().strip()
        if model_clean in ["logistic_regression", "lr", "linear"]:
            db_model_key = "logistic_regression"
            model_display = "Logistic Regression (Personalized ML)"
        elif model_clean in ["popularity", "popular", "baseline"]:
            db_model_key = "popularity"
            model_display = "Popularity Baseline (Top 5 Bestsellers)"
        else:
            db_model_key = "decision_tree"
            model_display = "Decision Tree (Personalized ML)"

        # Step 2: Only query UCI PostgreSQL tables when using the default UCI dataset
        if db.dataset_mode == "default" and check_db_connection() and db_model_key != "popularity":
            db_result = RecommendationService._get_from_postgres(customer_id, db_model_key, model, model_display)
            if db_result is not None:
                return db_result

        # Step 3: Memory lookup + Live ML scoring
        return RecommendationService._get_from_memory(customer_id, db_model_key, model, model_display)

    @staticmethod
    def _get_from_postgres(customer_id: int, db_model_key: str, raw_model_name: str, model_display: str) -> Any:
        """
        Helper: Fetches precomputed UCI recommendations from PostgreSQL via SQLAlchemy.
        Returns None if no matching records or on any database exception.
        """
        session_factory = get_session_factory()
        if not session_factory:
            return None

        session = session_factory()
        try:
            records = (
                session.query(RecommendationModel)
                .filter_by(customer_id=customer_id, model_name=db_model_key)
                .order_by(RecommendationModel.rank.asc())
                .limit(5)
                .all()
            )

            if not records:
                return None

            products_list = []
            for item in records:
                prod = session.query(ProductModel).filter_by(stock_code=item.stock_code).first()
                desc = prod.description if prod else "Unknown Product"
                price = prod.avg_unit_price if prod else 0.0
                popularity = prod.popularity_score if prod else 0.0

                products_list.append({
                    "rank": item.rank,
                    "stock_code": item.stock_code,
                    "description": desc,
                    "avg_unit_price": round(price, 2),
                    "popularity_score": round(popularity, 1),
                    "purchase_probability": round(item.probability, 4),
                    "bought_in_evaluation": item.was_hit
                })

            cust = session.query(CustomerModel).filter_by(customer_id=customer_id).first()
            return {
                "customer_id": customer_id,
                "customer_registered": cust is not None,
                "country": cust.country if cust else "Unknown",
                "model_requested": raw_model_name,
                "model_used": model_display,
                "data_source": "PostgreSQL",
                "is_cold_start_fallback": False,
                "total_recommendations": len(products_list),
                "recommendations": products_list
            }
        except Exception:  # noqa: BLE001
            return None
        finally:
            session.close()

    @staticmethod
    def _predict_live_ml(customer_row: pd.Series, db_model_key: str) -> pd.DataFrame | None:
        """
        Builds the 19-feature matrix live for ANY customer and scores up to Top 500
        catalog products using the trained Decision Tree or Logistic Regression model.
        """
        if db.products_df is None or len(db.products_df) == 0:
            return None

        if db.dataset_mode == "custom":
            if not db.ml_activated:
                return None
            dt_mod, lr_mod, sc = db.custom_dt_model, db.custom_lr_model, db.custom_scaler
        else:
            dt_mod, lr_mod, sc = db.dt_model, db.lr_model, db.scaler

        if db_model_key == "logistic_regression" and (lr_mod is None or sc is None):
            return None
        if db_model_key == "decision_tree" and dt_mod is None:
            return None

        # Candidate pool: Top 500 products by historical order volume (matches training setup)
        candidates = db.products_df.sort_values("total_orders", ascending=False).head(500).copy()
        n = len(candidates)

        # Look up this customer's prior product interactions if available
        cust_id = int(customer_row["CustomerID"])
        cp_map: dict[str, pd.Series] = {}
        if db.cp_features_df is not None and len(db.cp_features_df) > 0:
            cust_cp = db.cp_features_df[db.cp_features_df["CustomerID"] == cust_id]
            for _, r in cust_cp.iterrows():
                cp_map[str(r["StockCode"])] = r

        # Build exact 19 feature columns matching models/trained_models/feature_columns.txt
        avg_gap = customer_row.get("avg_days_between_orders", 0.0)
        avg_gap = 0.0 if pd.isna(avg_gap) else float(avg_gap)

        stock_codes = candidates["StockCode"].astype(str).tolist()
        p_count = [int(cp_map[s]["purchase_count"]) if s in cp_map else 0 for s in stock_codes]
        p_qty = [float(cp_map[s]["total_qty_purchased"]) if s in cp_map else 0.0 for s in stock_codes]
        p_spent = [float(cp_map[s]["total_spent_on_product"]) if s in cp_map else 0.0 for s in stock_codes]
        p_days = [float(cp_map[s]["days_since_last_purchase"]) if s in cp_map else 0.0 for s in stock_codes]
        p_prev = [int(cp_map[s]["has_previous_purchase"]) if s in cp_map else 0 for s in stock_codes]

        feature_matrix = np.column_stack([
            np.full(n, float(customer_row["total_orders"])),
            np.full(n, float(customer_row["total_spending"])),
            np.full(n, float(customer_row["total_quantity"])),
            np.full(n, float(customer_row["unique_products"])),
            np.full(n, float(customer_row["avg_order_value"])),
            np.full(n, float(customer_row["recency_days"])),
            np.full(n, float(customer_row["tenure_days"])),
            np.full(n, avg_gap),
            candidates["total_quantity_sold"].to_numpy(dtype=float),
            candidates["total_revenue"].to_numpy(dtype=float),
            candidates["total_orders"].to_numpy(dtype=float),
            candidates["unique_customers"].to_numpy(dtype=float),
            candidates["avg_unit_price"].to_numpy(dtype=float),
            candidates["popularity_score"].to_numpy(dtype=float),
            np.array(p_count, dtype=float),
            np.array(p_qty, dtype=float),
            np.array(p_spent, dtype=float),
            np.array(p_days, dtype=float),
            np.array(p_prev, dtype=float),
        ])

        if db_model_key == "logistic_regression":
            probs = lr_mod.predict_proba(sc.transform(feature_matrix))[:, 1]
        else:
            probs = dt_mod.predict_proba(feature_matrix)[:, 1]

        candidates["recommended_product"] = candidates["StockCode"]
        candidates["probability"] = probs
        candidates["was_hit"] = 0
        candidates["previous_orders"] = p_count
        candidates["days_since"] = [d if c > 0 else None for d, c in zip(p_days, p_count, strict=False)]

        top5 = candidates.sort_values(by=["probability", "total_orders"], ascending=[False, False]).head(5).copy()
        top5["rank"] = np.arange(1, len(top5) + 1)
        return top5

    @staticmethod
    def _get_from_memory(customer_id: int, db_model_key: str, raw_model_name: str, model_display: str) -> dict[str, Any]:
        """
        Helper: Fetches precomputed recommendations or runs live ML scoring on in-memory DataFrames.
        If customer is not found, applies Cold-Start fallback.
        """
        if not db.is_loaded:
            db.load_all()

        # Check customer registration info first
        customer_exists = False
        customer_country = "Unknown"
        customer_row = None
        if db.customers_df is not None:
            c_match = db.customers_df[db.customers_df["CustomerID"] == customer_id]
            if len(c_match) > 0:
                customer_exists = True
                customer_row = c_match.iloc[0]
                customer_country = str(customer_row["country"])

        # Select precomputed DataFrame if available in default mode
        df_recs = None
        if db_model_key == "logistic_regression":
            df_recs = db.lr_recommendations_df
        elif db_model_key == "popularity":
            df_recs = db.popularity_recommendations_df
        else:
            df_recs = db.dt_recommendations_df

        cust_recs = None
        if df_recs is not None and "CustomerID" in df_recs.columns:
            matches = df_recs[df_recs["CustomerID"] == customer_id]
            if len(matches) > 0:
                cust_recs = matches

        # Live ML Scoring: If customer exists in active dataset and lacks precomputed rows
        is_fallback = False
        source_label = f"Business ML ({db.dataset_name})" if db.dataset_mode == "custom" else "In-Memory / CSV"

        if (cust_recs is None or len(cust_recs) == 0) and customer_exists and db_model_key != "popularity":
            cust_recs = RecommendationService._predict_live_ml(customer_row, db_model_key)
            if cust_recs is not None:
                source_label = "Custom Retrained ML" if db.dataset_mode == "custom" else "Live ML Inference"
                model_display = f"{model_display} · {db.dataset_name}" if db.dataset_mode == "custom" else model_display

        # Popularity explicit request, small-dataset fallback, OR unseen Cold-Start Fallback
        if cust_recs is None or len(cust_recs) == 0:
            if db_model_key != "popularity":
                is_fallback = True
                if db.dataset_mode == "custom" and customer_exists and not db.ml_activated:
                    model_display = "Popularity Baseline (Small/Unactivated Dataset Fallback)"
                else:
                    model_display = "Popularity Baseline (Cold-start Fallback)"
            if db.top5_popular_df is not None:
                cust_recs = db.top5_popular_df.copy()
                cust_recs["recommended_product"] = cust_recs["StockCode"]
                cust_recs["probability"] = 1.0
                cust_recs["was_hit"] = 0

        # Build list of 5 recommended products with catalog descriptions
        recommended_items: list[dict[str, Any]] = []
        if cust_recs is not None:
            for _, row in cust_recs.head(5).iterrows():
                stock_code = str(row.get("recommended_product", row.get("StockCode", "")))
                prob = float(row.get("probability", 1.0))
                rank = int(row.get("rank", len(recommended_items) + 1))
                was_hit = bool(row.get("was_hit", 0) == 1)

                desc = "Unknown Product"
                price = 0.0
                popularity = 0.0

                if db.products_df is not None:
                    p_match = db.products_df[db.products_df["StockCode"] == stock_code]
                    if len(p_match) > 0:
                        desc = str(p_match["description"].values[0])
                        price = float(p_match["avg_unit_price"].values[0])
                        popularity = float(p_match["popularity_score"].values[0])

                item_payload: dict[str, Any] = {
                    "rank": rank,
                    "stock_code": stock_code,
                    "description": desc,
                    "avg_unit_price": round(price, 2),
                    "popularity_score": round(popularity, 1),
                    "purchase_probability": round(prob, 4),
                    "bought_in_evaluation": was_hit,
                }
                if "previous_orders" in row:
                    item_payload["previous_orders"] = int(row["previous_orders"])
                    item_payload["days_since"] = None if pd.isna(row["days_since"]) else int(row["days_since"])

                recommended_items.append(item_payload)

        return {
            "customer_id": customer_id,
            "customer_registered": customer_exists,
            "country": customer_country,
            "model_requested": raw_model_name,
            "model_used": model_display,
            "data_source": source_label,
            "is_cold_start_fallback": is_fallback,
            "total_recommendations": len(recommended_items),
            "recommendations": recommended_items,
        }

    @staticmethod
    def get_top_popular_products() -> list[dict[str, Any]]:
        """
        Returns the Top 5 Bestselling products from the active dataset.
        """
        if not db.is_loaded:
            db.load_all()

        results = []
        if db.top5_popular_df is not None:
            for _, row in db.top5_popular_df.iterrows():
                results.append({
                    "rank": int(row["rank"]),
                    "stock_code": str(row["StockCode"]),
                    "description": str(row["description"]),
                    "historical_orders": int(row["historical_orders"])
                })
        return results


if __name__ == "__main__":
    print("=" * 60)
    print("  Recommendation Service - Self Test")
    print("=" * 60)
    res = RecommendationService.get_recommendations(16128)
    print(f"Customer 16128 Model: {res['model_used']}")
    print(f"Total Recommendations: {res['total_recommendations']}")
    for p in res["recommendations"]:
        print(f"  Rank {p['rank']}: {p['stock_code']} - {p['description']}")
    print("=" * 60)
