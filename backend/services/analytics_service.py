"""
Analytics Service Module
E-Commerce Intelligence & Decision Support Platform

==============================================================================
STUDENT GUIDE / VIVA CHEAT SHEET:
------------------------------------------------------------------------------
What does this service do?
- Powers Business Intelligence (BI) and Customer Intelligence features:
  1. Platform KPIs (Total Customers, Total Revenue, Total Orders, AOV).
  2. Customer RFM Profiles (Recency, Frequency, Monetary metrics & segments).
  3. Product Catalog Search (Search by description or SKU stock code).
  4. Model Benchmarks (Hit-Rate@5, 95% Confidence Intervals from evaluation).

What is RFM Segmentation?
- R (Recency): Days since the customer's last order (lower = more active).
- F (Frequency): Total number of distinct orders placed.
- M (Monetary): Total amount spent in GBP.

Business Segmentation Rules:
- VIP Champion: Spent >= £2,000 AND purchased in last 60 days.
- Loyal Customer: Spent >= £1,000.
- At-Risk: Has not made an order in over 180 days.
- Regular Shopper: All other active customers.
==============================================================================
"""

import os
import sys
from typing import Any

# Ensure project root is in sys.path so direct execution works without ModuleNotFoundError
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from sqlalchemy import func

from backend.database.config import check_db_connection, get_session_factory
from backend.database.data_loader import db
from backend.database.models import Customer as CustomerModel
from backend.database.models import Product as ProductModel


class AnalyticsService:
    """
    Handles business KPIs, customer RFM profiling, and product catalog search.
    """

    @staticmethod
    def get_platform_kpis() -> dict[str, Any]:
        """
        Calculates platform-wide Key Performance Indicators (KPIs).
        Tries PostgreSQL first; falls back to in-memory CSV data.
        """
        if not db.is_loaded:
            db.load_all()

        # Step 1: Try PostgreSQL only when using default UCI dataset
        if db.dataset_mode == "default" and check_db_connection():
            session_factory = get_session_factory()
            if session_factory:
                session = session_factory()
                try:
                    c_count = session.query(CustomerModel).count()
                    p_count = session.query(ProductModel).count()
                    total_rev = session.query(func.sum(CustomerModel.total_spending)).scalar() or 0.0
                    total_orders = session.query(func.sum(CustomerModel.total_orders)).scalar() or 0
                    avg_order_val = session.query(func.avg(CustomerModel.avg_order_value)).scalar() or 0.0

                    return {
                        "platform_name": "E-Commerce Intelligence & Decision Support Platform",
                        "data_source": "PostgreSQL",
                        "dataset_mode": db.dataset_mode,
                        "dataset_name": db.dataset_name,
                        "total_customers": c_count,
                        "total_products": p_count,
                        "total_orders": int(total_orders),
                        "total_revenue_gbp": round(float(total_rev), 2),
                        "average_order_value_gbp": round(float(avg_order_val), 2),
                        "status": "Online (PostgreSQL)",
                        "ml_models_active": ["Decision Tree", "Logistic Regression", "Popularity Baseline"]
                    }
                except Exception:  # noqa: BLE001, S110
                    pass  # Fall back to in-memory CSV
                finally:
                    session.close()

        # Step 2: In-Memory CSV calculation
        if not db.is_loaded:
            db.load_all()

        total_customers = len(db.customers_df) if db.customers_df is not None else 0
        total_products = len(db.products_df) if db.products_df is not None else 0
        total_revenue = float(db.customers_df["total_spending"].sum()) if db.customers_df is not None else 0.0
        avg_order_val = float(db.customers_df["avg_order_value"].mean()) if db.customers_df is not None else 0.0
        total_orders = int(db.customers_df["total_orders"].sum()) if db.customers_df is not None else 0

        source_label = "Live Upload / ML" if db.dataset_mode == "custom" else "In-Memory / CSV"
        return {
            "platform_name": "E-Commerce Intelligence & Decision Support Platform",
            "data_source": source_label,
            "dataset_mode": db.dataset_mode,
            "dataset_name": db.dataset_name,
            "total_customers": total_customers,
            "total_products": total_products,
            "total_orders": total_orders,
            "total_revenue_gbp": round(total_revenue, 2),
            "average_order_value_gbp": round(avg_order_val, 2),
            "status": f"Online ({source_label})",
            "ml_models_active": ["Decision Tree", "Logistic Regression", "Popularity Baseline"]
        }

    @staticmethod
    def get_customer_profile(customer_id: int) -> dict[str, Any] | None:
        """
        Retrieves the RFM profile and behavioral metrics for a specific customer.
        Returns None if the customer ID does not exist.
        """
        if not db.is_loaded:
            db.load_all()

        # Step 1: Try PostgreSQL only when using default UCI dataset
        if db.dataset_mode == "default" and check_db_connection():
            session_factory = get_session_factory()
            if session_factory:
                session = session_factory()
                try:
                    cust = session.query(CustomerModel).filter_by(customer_id=customer_id).first()
                    if cust:
                        return {
                            "customer_id": cust.customer_id,
                            "data_source": "PostgreSQL",
                            "segment": cust.segment,
                            "country": cust.country,
                            "total_spending_gbp": round(cust.total_spending, 2),
                            "total_orders": cust.total_orders,
                            "avg_order_value_gbp": round(cust.avg_order_value, 2),
                            "total_quantity_items": cust.total_quantity,
                            "unique_products_bought": cust.unique_products,
                            "recency_days": cust.recency_days,
                            "tenure_days": cust.tenure_days,
                            "first_purchase_date": cust.first_purchase or "",
                            "last_purchase_date": cust.last_purchase or "",
                        }
                except Exception:  # noqa: BLE001, S110
                    pass
                finally:
                    session.close()

        # Step 2: In-Memory CSV lookup
        if not db.is_loaded:
            db.load_all()

        if db.customers_df is None:
            return None

        matches = db.customers_df[db.customers_df["CustomerID"] == customer_id]
        if len(matches) == 0:
            return None  # Customer not found -> triggers 404

        row = matches.iloc[0]
        spend = float(row["total_spending"])
        orders = int(row["total_orders"])
        recency = int(row["recency_days"])
        tenure = int(row["tenure_days"])

        # Determine Customer Segment based on RFM rules
        if spend >= 2000 and recency <= 60:
            segment = "VIP Champion (High Spend, High Activity)"
        elif spend >= 1000:
            segment = "Loyal Customer (Steady Spender)"
        elif recency > 180:
            segment = "At-Risk / Lapsed Customer"
        else:
            segment = "Regular Shopper"

        source_label = "Live Upload / ML" if db.dataset_mode == "custom" else "In-Memory / CSV"
        return {
            "customer_id": int(row["CustomerID"]),
            "data_source": source_label,
            "segment": segment,
            "country": str(row["country"]),
            "total_spending_gbp": round(spend, 2),
            "total_orders": orders,
            "avg_order_value_gbp": round(float(row["avg_order_value"]), 2),
            "total_quantity_items": int(row["total_quantity"]),
            "unique_products_bought": int(row["unique_products"]),
            "recency_days": recency,
            "tenure_days": tenure,
            "first_purchase_date": str(row["first_purchase"]),
            "last_purchase_date": str(row["last_purchase"]),
        }

    @staticmethod
    def get_model_benchmarks() -> list[dict[str, Any]]:
        """
        Returns performance comparison metrics for the active dataset/workspace.
        In custom business mode, returns that business's temporal split evaluation.
        """
        if not db.is_loaded:
            db.load_all()

        if db.dataset_mode == "custom" and db.custom_evaluation is not None:
            return db.custom_evaluation.get("models", [])

        if db.evaluation_metrics_df is None:
            return []

        results = []
        for _, row in db.evaluation_metrics_df.iterrows():
            results.append({
                "model": str(row["model"]),
                "hits": int(row["hits"]),
                "total_customers": int(row["total_customers"]),
                "hit_rate_at_5_pct": float(row["hit_rate_pct"]),
                "ci_95_lower_pct": float(row["ci_95_lower_pct"]),
                "ci_95_upper_pct": float(row["ci_95_upper_pct"]),
                "improvement_vs_level1_pct": float(row["improvement_over_level1_pct"]),
                "status": str(row["status"])
            })
        return results

    @staticmethod
    def get_statistical_tests() -> list[dict[str, Any]]:
        """Return paired McNemar & bootstrap results for default UCI evaluation."""
        if not db.is_loaded:
            db.load_all()
        if db.dataset_mode == "custom" or db.statistical_tests_df is None:
            return []
        return db.statistical_tests_df.to_dict("records")

    @staticmethod
    def search_products(query: str = "", limit: int = 10) -> list[dict[str, Any]]:
        """
        Searches catalog products by description keyword or StockCode.
        Returns top matching products up to the specified limit.
        """
        if not db.is_loaded:
            db.load_all()

        if db.products_df is None:
            return []

        df = db.products_df
        if query:
            q = query.lower().strip()
            # Case-insensitive substring match on Description or StockCode
            matches_mask = (
                df["description"].str.lower().str.contains(q, na=False) |
                df["StockCode"].str.lower().str.contains(q, na=False)
            )
            filtered = df[matches_mask]
        else:
            # If no search query, return highest selling products first
            filtered = df.sort_values(by="total_orders", ascending=False)

        results = []
        for _, row in filtered.head(limit).iterrows():
            results.append({
                "stock_code": str(row["StockCode"]),
                "description": str(row["description"]),
                "total_orders": int(row["total_orders"]),
                "total_revenue_gbp": round(float(row["total_revenue"]), 2),
                "avg_unit_price_gbp": round(float(row["avg_unit_price"]), 2),
                "popularity_score": round(float(row["popularity_score"]), 1)
            })
        return results


if __name__ == "__main__":
    print("=" * 60)
    print("  Analytics Service - Self Test")
    print("=" * 60)
    kpis = AnalyticsService.get_platform_kpis()
    print(f"Total Customers: {kpis['total_customers']:,}")
    print(f"Total Products:  {kpis['total_products']:,}")
    print(f"Total Revenue:   GBP {kpis['total_revenue_gbp']:,.2f}")
    print("=" * 60)
