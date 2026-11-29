"""
Feature Engineering Script (Beginner-Friendly)
E-Commerce Intelligence & Decision Support Platform

What this file does:
1. Splits transactions at June 1, 2011 to avoid data leakage:
   - Historical (Dec 2009 - May 2011): used to build features
   - Evaluation (Jun 2011 - Dec 2011): kept hidden as the future test period
2. Builds 3 feature tables from Historical transactions only:
   - customer_features.csv          (8 metrics per customer)
   - product_features.csv           (6 metrics per product)
   - customer_product_features.csv  (5 metrics per customer-product pair)
"""

import os

import numpy as np
import pandas as pd

SPLIT_DATE = pd.Timestamp("2011-06-01")
PROCESSED_DIR = os.path.join("data", "processed")
INPUT_FILE = os.path.join(PROCESSED_DIR, "cleaned_transactions.csv")


def load_and_split(filepath: str = INPUT_FILE):
    """Step 1: Load cleaned purchases and split into historical vs evaluation."""
    print("[1/5] Loading cleaned transactions and splitting by date...")
    df = pd.read_csv(filepath, dtype={"InvoiceNo": str, "StockCode": str}, parse_dates=["InvoiceDate"], low_memory=False)
    df = df[df["CustomerID"].notnull()].copy()
    df["CustomerID"] = df["CustomerID"].astype(int)

    historical = df[df["InvoiceDate"] < SPLIT_DATE].copy()
    evaluation = df[df["InvoiceDate"] >= SPLIT_DATE].copy()
    print(f"  Historical: {len(historical):,} rows | Evaluation: {len(evaluation):,} rows")
    return historical, evaluation


def build_customer_features(historical: pd.DataFrame) -> pd.DataFrame:
    """Step 2: Compute RFM and spending features for each customer."""
    print("[2/5] Building customer RFM features...")
    cust = historical.groupby("CustomerID").agg(
        total_orders=("InvoiceNo", "nunique"),
        total_spending=("TotalAmount", "sum"),
        total_quantity=("Quantity", "sum"),
        unique_products=("StockCode", "nunique"),
        first_purchase=("InvoiceDate", "min"),
        last_purchase=("InvoiceDate", "max"),
        country=("Country", lambda s: s.mode().iloc[0] if len(s) > 0 else "Unknown"),
    ).reset_index()

    cust["avg_order_value"] = (cust["total_spending"] / cust["total_orders"]).round(2)
    cust["recency_days"] = (SPLIT_DATE - cust["last_purchase"]).dt.days
    cust["tenure_days"] = (SPLIT_DATE - cust["first_purchase"]).dt.days
    cust["total_spending"] = cust["total_spending"].round(2)

    def calc_avg_gap(group: pd.DataFrame):
        dates = group["InvoiceDate"].drop_duplicates().sort_values()
        if len(dates) < 2:
            return np.nan
        return round(float(dates.diff().dropna().dt.days.mean()), 1)

    gaps = historical.groupby("CustomerID").apply(calc_avg_gap, include_groups=False).reset_index(name="avg_days_between_orders")
    cust = cust.merge(gaps, on="CustomerID", how="left")
    print(f"  Created features for {len(cust):,} customers")
    return cust


def build_product_features(historical: pd.DataFrame) -> pd.DataFrame:
    """Step 3: Compute popularity, revenue, and price stats per product."""
    print("[3/5] Building product catalog features...")
    prod = historical.groupby("StockCode").agg(
        description=("Description", lambda s: s.dropna().mode().iloc[0] if not s.dropna().empty else "Unknown Product"),
        total_quantity_sold=("Quantity", "sum"),
        total_revenue=("TotalAmount", "sum"),
        total_orders=("InvoiceNo", "nunique"),
        unique_customers=("CustomerID", "nunique"),
        avg_unit_price=("UnitPrice", "mean"),
    ).reset_index()

    prod["total_revenue"] = prod["total_revenue"].round(2)
    prod["avg_unit_price"] = prod["avg_unit_price"].round(2)
    prod["popularity_score"] = (prod["total_orders"].rank(pct=True) * 100).round(1)
    print(f"  Created features for {len(prod):,} products")
    return prod


def build_customer_product_features(historical: pd.DataFrame) -> pd.DataFrame:
    """Step 4: Measure how often and how recently a customer bought each item."""
    print("[4/5] Building customer-product interaction features...")
    cp = historical.groupby(["CustomerID", "StockCode"]).agg(
        purchase_count=("InvoiceNo", "nunique"),
        total_qty_purchased=("Quantity", "sum"),
        total_spent_on_product=("TotalAmount", "sum"),
        first_purchase_date=("InvoiceDate", "min"),
        last_purchase_date=("InvoiceDate", "max"),
    ).reset_index()

    cp["days_since_last_purchase"] = (SPLIT_DATE - cp["last_purchase_date"]).dt.days
    cp["has_previous_purchase"] = (cp["purchase_count"] > 1).astype(int)
    cp["total_spent_on_product"] = cp["total_spent_on_product"].round(2)
    print(f"  Created {len(cp):,} customer-product rows")
    return cp


def run_feature_pipeline():
    """Run all feature engineering steps and save outputs to data/processed/."""
    historical, evaluation = load_and_split()
    cust_feat = build_customer_features(historical)
    prod_feat = build_product_features(historical)
    cp_feat = build_customer_product_features(historical)

    os.makedirs(PROCESSED_DIR, exist_ok=True)
    print(f"[5/5] Saving CSV tables to {PROCESSED_DIR}...")
    files = {
        "customer_features": cust_feat,
        "product_features": prod_feat,
        "customer_product_features": cp_feat,
        "historical_transactions": historical,
        "evaluation_transactions": evaluation,
    }
    for name, table in files.items():
        table.to_csv(os.path.join(PROCESSED_DIR, f"{name}.csv"), index=False)
        print(f"  [OK] {name}.csv ({len(table):,} rows)")

    return files


if __name__ == "__main__":
    run_feature_pipeline()
