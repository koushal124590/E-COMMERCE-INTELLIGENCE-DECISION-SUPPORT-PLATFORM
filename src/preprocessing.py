"""
Data Preprocessing & Cleaning Script (Beginner-Friendly)
E-Commerce Intelligence & Decision Support Platform

What this file does:
1. Loads the two Excel sheets from UCI Online Retail II.
2. Removes duplicate rows and separates cancelled orders (Invoice starting with 'C' or Qty <= 0).
3. Calculates TotalAmount = Quantity * UnitPrice.
4. Builds simple customer and product summaries and saves clean files to data/processed/.
"""

import os

import numpy as np
import pandas as pd

COLUMN_MAPPING = {
    "Invoice": "InvoiceNo",
    "Price": "UnitPrice",
    "Customer ID": "CustomerID",
}


def load_raw_data(file_path: str = os.path.join("data", "raw", "online_retail_II.xlsx")) -> pd.DataFrame:
    """Step 1: Load both Excel sheets and combine them into one table."""
    print(f"[1/5] Loading Excel sheets from: {file_path}")
    df_2009 = pd.read_excel(file_path, sheet_name="Year 2009-2010").rename(columns=COLUMN_MAPPING)
    df_2010 = pd.read_excel(file_path, sheet_name="Year 2010-2011").rename(columns=COLUMN_MAPPING)
    df = pd.concat([df_2009, df_2010], ignore_index=True)

    # Convert text columns cleanly so numeric & letter codes don't clash
    for col in ["InvoiceNo", "StockCode", "Description", "Country"]:
        df[col] = df[col].astype(str).str.strip()
    df["Description"] = df["Description"].replace({"nan": np.nan, "None": np.nan, "": np.nan})

    print(f"  Combined dataset: {len(df):,} rows")
    return df


def clean_dataset(df: pd.DataFrame):
    """Step 2: Remove duplicates, separate cancellations, and keep valid purchases."""
    print("[2/5] Cleaning data and separating cancellations...")
    df = df.drop_duplicates().copy()
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])

    is_cancel = df["InvoiceNo"].str.startswith("C") | (df["Quantity"] < 0)
    df_cancellations = df[is_cancel].copy()
    df_cancellations["TotalAmount"] = (df_cancellations["Quantity"].abs() * df_cancellations["UnitPrice"]).round(2)

    valid_mask = (~is_cancel) & (df["Quantity"] > 0) & (df["UnitPrice"] > 0)
    df_cleaned = df[valid_mask].copy()
    df_cleaned["TotalAmount"] = (df_cleaned["Quantity"] * df_cleaned["UnitPrice"]).round(2)

    print(f"  Valid purchases: {len(df_cleaned):,} | Cancellations: {len(df_cancellations):,}")
    return df_cleaned, df_cancellations


def create_customer_dataset(df_cleaned: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 3: Keep rows with a CustomerID and compute basic customer stats."""
    print("[3/5] Building customer transaction & summary tables...")
    df_cust = df_cleaned[df_cleaned["CustomerID"].notnull()].copy()
    df_cust["CustomerID"] = df_cust["CustomerID"].astype(int)

    ref_date = df_cust["InvoiceDate"].max() + pd.Timedelta(days=1)
    summary = df_cust.groupby("CustomerID").agg(
        total_spend=("TotalAmount", "sum"),
        total_quantity=("Quantity", "sum"),
        total_invoices=("InvoiceNo", "nunique"),
        unique_products=("StockCode", "nunique"),
        first_purchase=("InvoiceDate", "min"),
        last_purchase=("InvoiceDate", "max"),
        country=("Country", lambda s: s.mode().iloc[0] if not s.empty else "Unknown"),
    ).reset_index()

    summary["recency_days"] = (ref_date - summary["last_purchase"]).dt.days
    summary["tenure_days"] = (ref_date - summary["first_purchase"]).dt.days
    summary["avg_order_value"] = (summary["total_spend"] / summary["total_invoices"]).round(2)
    summary["total_spend"] = summary["total_spend"].round(2)
    return df_cust, summary


def create_product_dataset(df_cleaned: pd.DataFrame) -> pd.DataFrame:
    """Step 4: Summarize sales & prices for every product StockCode."""
    print("[4/5] Building product summary table...")
    summary = df_cleaned.groupby("StockCode").agg(
        description=("Description", lambda s: s.dropna().mode().iloc[0] if not s.dropna().empty else "Unknown Product"),
        total_quantity=("Quantity", "sum"),
        total_revenue=("TotalAmount", "sum"),
        total_invoices=("InvoiceNo", "nunique"),
        unique_customers=("CustomerID", lambda s: s.dropna().nunique()),
        avg_unit_price=("UnitPrice", "mean"),
    ).reset_index()

    summary["total_revenue"] = summary["total_revenue"].round(2)
    summary["avg_unit_price"] = summary["avg_unit_price"].round(2)
    return summary.sort_values("total_revenue", ascending=False)


def save_processed_files(
    df_cleaned: pd.DataFrame,
    df_cust_trans: pd.DataFrame,
    df_cancellations: pd.DataFrame,
    customer_summary: pd.DataFrame,
    product_summary: pd.DataFrame,
    processed_dir: str = os.path.join("data", "processed"),
):
    """Step 5: Save cleaned CSV and Parquet files to data/processed/."""
    os.makedirs(processed_dir, exist_ok=True)
    print(f"[5/5] Saving clean files to {processed_dir}...")
    outputs = {
        "cleaned_transactions": df_cleaned,
        "customer_transactions": df_cust_trans,
        "cancellations": df_cancellations,
        "customer_data": customer_summary,
        "product_data": product_summary,
    }
    for name, table in outputs.items():
        table.to_csv(os.path.join(processed_dir, f"{name}.csv"), index=False)
        table.to_parquet(os.path.join(processed_dir, f"{name}.parquet"), index=False)
        print(f"  [OK] {name} ({len(table):,} rows)")


if __name__ == "__main__":
    raw = load_raw_data()
    cleaned, cancels = clean_dataset(raw)
    cust_trans, cust_sum = create_customer_dataset(cleaned)
    prod_sum = create_product_dataset(cleaned)
    save_processed_files(cleaned, cust_trans, cancels, cust_sum, prod_sum)
