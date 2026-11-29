"""
Baseline Recommendation Script (Beginner-Friendly)
E-Commerce Intelligence & Decision Support Platform

What this file does:
Establishes two simple non-ML benchmarks before training Machine Learning models:
  - Level 0 (Random Baseline):     Picks 5 random items from Top 500 products.
  - Level 1 (Popularity Baseline): Picks the Top 5 most-ordered products for everyone.

Metric: Hit-Rate@5 = % of customers who bought at least 1 of the 5 recommended items.
"""

import os

import numpy as np
import pandas as pd

PROCESSED_DIR = os.path.join("data", "processed")
HISTORICAL_FILE = os.path.join(PROCESSED_DIR, "historical_transactions.csv")
EVALUATION_FILE = os.path.join(PROCESSED_DIR, "evaluation_transactions.csv")

TOP_K = 5
POOL_SIZE = 500
RANDOM_SEED = 42


def calculate_hit_rate(recommendations: dict, ground_truth: dict, k: int = TOP_K):
    """Calculate fraction of customers who got at least 1 correct hit in Top-K."""
    hits = 0
    total = 0
    for cust_id, rec_products in recommendations.items():
        actual = ground_truth.get(cust_id, set())
        if not actual:
            continue
        total += 1
        if set(rec_products[:k]) & actual:
            hits += 1
    hit_rate = hits / total if total > 0 else 0.0
    return hit_rate, hits, total


def _save_recommendation_rows(recs: dict, ground_truth: dict, filename: str):
    """Helper to save ranked Top-5 recommendations to CSV."""
    rows = []
    for cust_id, products in recs.items():
        actual = ground_truth.get(cust_id, set())
        for rank, sku in enumerate(products, 1):
            rows.append({
                "CustomerID": int(cust_id),
                "rank": rank,
                "recommended_product": sku,
                "was_hit": 1 if sku in actual else 0,
            })
    pd.DataFrame(rows).to_csv(os.path.join(PROCESSED_DIR, filename), index=False)


def run_baseline_pipeline():
    """Run Random and Popularity baselines end-to-end and save metrics."""
    print("[1/4] Loading historical & evaluation transactions...")
    historical = pd.read_csv(HISTORICAL_FILE, dtype={"InvoiceNo": str, "StockCode": str}, parse_dates=["InvoiceDate"])
    evaluation = pd.read_csv(EVALUATION_FILE, dtype={"InvoiceNo": str, "StockCode": str}, parse_dates=["InvoiceDate"])

    eligible = sorted(set(historical["CustomerID"].unique()) & set(evaluation["CustomerID"].unique()))
    ground_truth = evaluation[evaluation["CustomerID"].isin(eligible)].groupby("CustomerID")["StockCode"].apply(set).to_dict()
    print(f"  Eligible customers in both periods: {len(eligible):,}")

    # Product popularity counts from historical period only
    pop_counts = (
        historical.groupby("StockCode")
        .agg(order_count=("InvoiceNo", "nunique"), description=("Description", lambda s: s.mode().iloc[0] if len(s) else "Unknown"))
        .sort_values("order_count", ascending=False)
    )
    product_pool = pop_counts.head(POOL_SIZE).index.tolist()
    top5_products = pop_counts.head(TOP_K).index.tolist()

    # Step 2: Level 0 - Random Top-5
    print("[2/4] Running Level 0 (Random Baseline)...")
    rng = np.random.RandomState(RANDOM_SEED)
    random_recs = {cid: list(rng.choice(product_pool, size=TOP_K, replace=False)) for cid in eligible}
    rand_hr, rand_hits, rand_total = calculate_hit_rate(random_recs, ground_truth)
    print(f"  Random Hit-Rate@5: {rand_hr*100:.2f}% ({rand_hits:,}/{rand_total:,})")

    # Step 3: Level 1 - Popularity Top-5
    print("[3/4] Running Level 1 (Popularity Baseline)...")
    pop_recs = {cid: top5_products.copy() for cid in eligible}
    pop_hr, pop_hits, pop_total = calculate_hit_rate(pop_recs, ground_truth)
    print(f"  Popularity Hit-Rate@5: {pop_hr*100:.2f}% ({pop_hits:,}/{pop_total:,})")

    # Step 4: Save outputs
    print("[4/4] Saving baseline outputs to data/processed/...")
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    metrics_df = pd.DataFrame([
        {"baseline": "Level 0 - Random", "hit_rate_at_5": round(rand_hr, 4), "hits": rand_hits, "total_customers": rand_total, "hit_rate_pct": round(rand_hr * 100, 2)},
        {"baseline": "Level 1 - Popularity", "hit_rate_at_5": round(pop_hr, 4), "hits": pop_hits, "total_customers": pop_total, "hit_rate_pct": round(pop_hr * 100, 2)},
    ])
    metrics_df.to_csv(os.path.join(PROCESSED_DIR, "baseline_metrics.csv"), index=False)
    _save_recommendation_rows(random_recs, ground_truth, "random_recommendations.csv")
    _save_recommendation_rows(pop_recs, ground_truth, "popularity_recommendations.csv")

    top5_rows = [
        {"rank": rank, "StockCode": sku, "description": pop_counts.loc[sku, "description"], "historical_orders": int(pop_counts.loc[sku, "order_count"])}
        for rank, sku in enumerate(top5_products, 1)
    ]
    pd.DataFrame(top5_rows).to_csv(os.path.join(PROCESSED_DIR, "top5_popular_products.csv"), index=False)
    print("  [OK] Saved baseline metrics & recommendation files.")

    return {"metrics": metrics_df, "random_hit_rate": rand_hr, "popularity_hit_rate": pop_hr}


if __name__ == "__main__":
    run_baseline_pipeline()
