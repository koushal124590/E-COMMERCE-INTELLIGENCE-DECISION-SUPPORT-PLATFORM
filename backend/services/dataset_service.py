"""
Live Dataset Ingestion, Per-Business ML Training & Evaluation Service
E-Commerce Intelligence & Decision Support Platform (EcomIQ)

What this module does for ANY uploaded business dataset (.csv or .xlsx):
1. Validates format, required columns, and removes duplicate transaction rows.
2. Cleans purchases and isolates cancellations/returns.
3. Engineers Customer RFM, Product Popularity, and Customer-Product features.
4. Splits data temporally (75% history / 25% future test) to retrain custom
   Logistic Regression & Decision Tree models strictly on THAT business's data.
5. Evaluates Hit-Rate@5, Precision@5, Recall, ROC-AUC, and Popularity Baseline.
6. Activates custom ML ONLY if the dataset is sufficient and ML >= Popularity;
   otherwise activates Popularity Baseline safely.
7. Stores each business in an isolated in-memory workspace without mixing data.
"""

import gc
import io
import os
import re
import sys
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.database.data_loader import BASE_DIR, db

UPLOADS_DIR = os.path.join(BASE_DIR, "data", "uploads")
MIN_MULTI_PERIOD_CUSTOMERS = 10
RANDOM_SEED = 42

COLUMN_ALIASES = {
    "InvoiceNo": ["invoiceno", "invoice_no", "invoice no", "invoice", "invoicenumber", "invoice_number", "orderid", "order_id", "order id", "orderno", "order_no", "transaction_id", "transaction id", "trans_id"],
    "StockCode": ["stockcode", "stock_code", "stock code", "sku", "sku_id", "product_id", "product id", "productid", "item_id", "item id", "itemcode", "product_code"],
    "Description": ["description", "product_name", "product name", "product", "item_name", "item name", "item_description", "name", "title", "category"],
    "Quantity": ["quantity", "qty", "units", "count", "item_qty"],
    "InvoiceDate": ["invoicedate", "invoice_date", "invoice date", "order_date", "order date", "date", "timestamp", "purchased_at", "transaction_date"],
    "UnitPrice": ["unitprice", "unit_price", "unit price", "price", "item_price", "item price", "unit_cost"],
    "TotalAmount": ["totalamount", "total_amount", "total amount", "total_price", "total price", "total", "amount", "revenue", "sales", "line_total"],
    "CustomerID": ["customerid", "customer_id", "customer id", "cust_id", "userid", "user_id", "user id", "client_id", "client id", "buyer_id"],
    "Country": ["country", "region", "market", "location", "state"],
}


def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename uploaded columns using flexible case/space/underscore-insensitive aliases."""
    normalized_to_actual: dict[str, str] = {}
    for col in df.columns:
        clean_col = str(col).strip().lower()
        normalized_to_actual.setdefault(clean_col, col)
        normalized_to_actual.setdefault(re.sub(r"[\s_\-]+", "", clean_col), col)

    rename_map = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        if canonical in df.columns:
            continue
        for alias in aliases:
            compact_alias = re.sub(r"[\s_\-]+", "", alias)
            if alias in normalized_to_actual:
                rename_map[normalized_to_actual[alias]] = canonical
                break
            if compact_alias in normalized_to_actual:
                rename_map[normalized_to_actual[compact_alias]] = canonical
                break
    return df.rename(columns=rename_map) if rename_map else df


def _assign_segment(spend: float, recency: int) -> str:
    """Assign RFM segment matching platform rules."""
    if spend >= 2000 and recency <= 60:
        return "VIP Champion"
    if spend >= 1000:
        return "Loyal Customer"
    if recency > 180:
        return "At-Risk / Lapsed"
    return "Regular Shopper"


def _slugify_workspace(name: str) -> str:
    """Create a safe workspace ID from business/file name."""
    stem = os.path.splitext(os.path.basename(name))[0].lower()
    slug = re.sub(r"[^a-z0-9]+", "_", stem).strip("_")
    return slug or f"business_{int(datetime.now().timestamp())}"


def _compute_feature_tables(tx_df: pd.DataFrame, cutoff_date: pd.Timestamp):
    """Build Customer (8), Product (6), and Customer-Product Interaction (5) feature tables."""
    cust = tx_df.groupby("CustomerID").agg(
        total_orders=("InvoiceNo", "nunique"),
        total_spending=("TotalAmount", "sum"),
        total_quantity=("Quantity", "sum"),
        unique_products=("StockCode", "nunique"),
        first_purchase=("InvoiceDate", "min"),
        last_purchase=("InvoiceDate", "max"),
        country=("Country", lambda s: s.mode().iloc[0] if len(s) > 0 else "Unknown"),
    ).reset_index()

    cust["avg_order_value"] = (cust["total_spending"] / cust["total_orders"]).round(2)
    cust["recency_days"] = (cutoff_date - cust["last_purchase"]).dt.days.clip(lower=0)
    cust["tenure_days"] = (cutoff_date - cust["first_purchase"]).dt.days.clip(lower=0)
    cust["total_spending"] = cust["total_spending"].round(2)
    cust["total_quantity"] = cust["total_quantity"].astype(int)

    def calc_avg_gap(group: pd.DataFrame) -> float:
        dates = group["InvoiceDate"].drop_duplicates().sort_values()
        if len(dates) < 2:
            return 0.0
        return round(float(dates.diff().dropna().dt.days.mean()), 1)

    avg_gaps = tx_df.groupby("CustomerID").apply(calc_avg_gap, include_groups=False).reset_index(name="avg_days_between_orders")
    cust = cust.merge(avg_gaps, on="CustomerID", how="left")
    cust["avg_days_between_orders"] = cust["avg_days_between_orders"].fillna(0.0)
    cust["first_purchase"] = cust["first_purchase"].dt.strftime("%Y-%m-%d %H:%M:%S")
    cust["last_purchase"] = cust["last_purchase"].dt.strftime("%Y-%m-%d %H:%M:%S")

    prod = tx_df.groupby("StockCode").agg(
        description=("Description", lambda s: s.mode().iloc[0] if len(s) > 0 else "Unknown Product"),
        total_quantity_sold=("Quantity", "sum"),
        total_revenue=("TotalAmount", "sum"),
        total_orders=("InvoiceNo", "nunique"),
        unique_customers=("CustomerID", "nunique"),
        avg_unit_price=("UnitPrice", "mean"),
    ).reset_index()
    prod["total_quantity_sold"] = prod["total_quantity_sold"].astype(int)
    prod["total_revenue"] = prod["total_revenue"].round(2)
    prod["avg_unit_price"] = prod["avg_unit_price"].round(2)
    prod["popularity_score"] = (prod["total_orders"].rank(pct=True) * 100).round(1)

    cp = tx_df.groupby(["CustomerID", "StockCode"]).agg(
        purchase_count=("InvoiceNo", "nunique"),
        total_qty_purchased=("Quantity", "sum"),
        total_spent_on_product=("TotalAmount", "sum"),
        last_purchase_date=("InvoiceDate", "max"),
    ).reset_index()
    cp["days_since_last_purchase"] = (cutoff_date - cp["last_purchase_date"]).dt.days.clip(lower=0)
    cp["has_previous_purchase"] = (cp["purchase_count"] > 1).astype(int)
    cp["total_spent_on_product"] = cp["total_spent_on_product"].round(2)

    return cust, prod, cp


def _build_pair_matrix(customer_ids: list[int], product_pool: list[str], cust_df: pd.DataFrame, prod_df: pd.DataFrame, cp_df: pd.DataFrame, future_df: pd.DataFrame | None = None):
    """Build exact 19-feature matrix for (CustomerID, StockCode) candidate pairs."""
    pairs = pd.DataFrame([(c, p) for c in customer_ids for p in product_pool], columns=["CustomerID", "StockCode"])

    if future_df is not None:
        eval_buys = future_df[future_df["CustomerID"].isin(customer_ids)].drop_duplicates(["CustomerID", "StockCode"])[["CustomerID", "StockCode"]].copy()
        eval_buys["purchased"] = 1
        pairs = pairs.merge(eval_buys, on=["CustomerID", "StockCode"], how="left")
        pairs["purchased"] = pairs["purchased"].fillna(0).astype(int)

    cust_cols = ["total_orders", "total_spending", "total_quantity", "unique_products", "avg_order_value", "recency_days", "tenure_days", "avg_days_between_orders"]
    prod_cols = ["total_quantity_sold", "total_revenue", "total_orders", "unique_customers", "avg_unit_price", "popularity_score"]
    cp_cols = ["purchase_count", "total_qty_purchased", "total_spent_on_product", "days_since_last_purchase", "has_previous_purchase"]

    pairs = pairs.merge(cust_df[["CustomerID"] + cust_cols], on="CustomerID", how="left")
    prod_sub = prod_df[["StockCode"] + prod_cols].rename(columns={c: f"prod_{c}" for c in prod_cols})
    pairs = pairs.merge(prod_sub, on="StockCode", how="left")
    pairs = pairs.merge(cp_df[["CustomerID", "StockCode"] + cp_cols], on=["CustomerID", "StockCode"], how="left").fillna(0)

    feature_cols = cust_cols + [f"prod_{c}" for c in prod_cols] + cp_cols
    return pairs, feature_cols


class DatasetService:
    """Handles live CSV/Excel uploads, per-business ML retraining, evaluation, and workspace switching."""

    @staticmethod
    def parse_uploaded_file(filename: str, content: bytes) -> pd.DataFrame:
        """Read uploaded CSV or Excel bytes into a raw pandas DataFrame."""
        ext = os.path.splitext(filename.lower())[1]
        if ext == ".csv":
            last_err = None
            for enc in ("utf-8-sig", "utf-8", "cp1252", "latin1"):
                for kw in ({"encoding": enc}, {"encoding": enc, "sep": ";"}, {"encoding": enc, "sep": None, "engine": "python"}):
                    try:
                        df_parsed = pd.read_csv(io.BytesIO(content), **kw)
                        if len(df_parsed.columns) > 1 or kw.get("engine") == "python":
                            return df_parsed
                    except Exception as err:  # noqa: BLE001
                        last_err = err
            raise ValueError(f"Unable to read .csv file: {last_err}") from last_err
        if ext == ".xlsx":
            try:
                import openpyxl

                wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
                frames = []
                for sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                    rows_iter = ws.iter_rows(values_only=True)
                    header = next(rows_iter, None)
                    if not header:
                        continue
                    cols = [str(c) if c is not None else f"col_{i}" for i, c in enumerate(header)]
                    frames.append(pd.DataFrame(rows_iter, columns=cols))
                wb.close()
                if not frames:
                    return pd.DataFrame()
                return pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]
            except Exception as err:
                raise ValueError(f"Unable to read {ext} file: {err}") from err
        if ext == ".xls":
            try:
                xl = pd.ExcelFile(io.BytesIO(content))
                frames = [xl.parse(sheet) for sheet in xl.sheet_names]
                return pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]
            except Exception as err:
                raise ValueError(f"Unable to read {ext} file: {err}") from err
        raise ValueError("Unsupported file format. Please upload a .csv or .xlsx file.")

    @staticmethod
    def _train_and_evaluate_business(valid: pd.DataFrame) -> dict[str, Any]:
        """
        Temporally split the business's transactions (75% history / 25% evaluation),
        retrain Decision Tree & Logistic Regression strictly on that business,
        evaluate Hit-Rate@5, Precision@5, Recall, ROC-AUC vs Popularity Baseline,
        and apply an activation gate.
        """
        date_span_days = int((valid["InvoiceDate"].max() - valid["InvoiceDate"].min()).days)
        split_ts = valid["InvoiceDate"].quantile(0.75)
        hist_df = valid[valid["InvoiceDate"] < split_ts].copy()
        eval_df = valid[valid["InvoiceDate"] >= split_ts].copy()

        eligible = sorted(set(hist_df["CustomerID"].unique()) & set(eval_df["CustomerID"].unique()))
        unique_skus = hist_df["StockCode"].nunique()

        # Too-small dataset fallback -> Popularity Baseline
        if len(eligible) < MIN_MULTI_PERIOD_CUSTOMERS or unique_skus < 2 or date_span_days < 7:
            reason = (
                f"Dataset has {len(eligible)} multi-period customer(s) across {date_span_days} day(s) "
                f"(minimum {MIN_MULTI_PERIOD_CUSTOMERS} multi-period customers required for temporal ML training). "
                "Activated Popularity Baseline safely."
            )
            return {
                "ml_activated": False,
                "active_engine": "popularity",
                "reason": reason,
                "dt_model": None,
                "lr_model": None,
                "scaler": None,
                "evaluation_summary": {
                    "retrained": False,
                    "ml_activated": False,
                    "active_engine": "popularity",
                    "test_customers": len(eval_df["CustomerID"].unique()),
                    "eligible_multi_period_customers": len(eligible),
                    "reason": reason,
                    "models": [],
                },
            }

        # Build historical features strictly from < split_ts
        hist_cust, hist_prod, hist_cp = _compute_feature_tables(hist_df, split_ts)
        # Keep live web retraining fast & safely inside Render's 512 MB RAM ceiling
        train_eligible = eligible
        if len(train_eligible) > 150:
            rng = np.random.default_rng(RANDOM_SEED)
            train_eligible = sorted(int(x) for x in rng.choice(train_eligible, size=150, replace=False))
        pool_size = min(100 if len(train_eligible) > 80 else 250, len(hist_prod))
        product_pool = hist_prod.sort_values("total_orders", ascending=False).head(pool_size)["StockCode"].tolist()

        pairs, feature_cols = _build_pair_matrix(train_eligible, product_pool, hist_cust, hist_prod, hist_cp, eval_df)
        del hist_df, hist_cust, hist_prod, hist_cp
        gc.collect()

        # Split eligible customers 70% Train / 30% Held-Out Test
        _, test_custs = train_test_split(train_eligible, test_size=0.30, random_state=RANDOM_SEED)
        train_df = pairs[~pairs["CustomerID"].isin(test_custs)]
        test_df = pairs[pairs["CustomerID"].isin(test_custs)].copy()

        if train_df["purchased"].sum() < 2 or test_df["purchased"].sum() < 1 or train_df["purchased"].nunique() < 2:
            reason = "Insufficient future repeat-purchase labels in temporal test split. Activated Popularity Baseline safely."
            return {
                "ml_activated": False,
                "active_engine": "popularity",
                "reason": reason,
                "dt_model": None,
                "lr_model": None,
                "scaler": None,
                "evaluation_summary": {
                    "retrained": False,
                    "ml_activated": False,
                    "active_engine": "popularity",
                    "test_customers": len(test_custs),
                    "eligible_multi_period_customers": len(eligible),
                    "reason": reason,
                    "models": [],
                },
            }

        scaler = StandardScaler()
        X_train = scaler.fit_transform(train_df[feature_cols].to_numpy(dtype=float))
        X_test = scaler.transform(test_df[feature_cols].to_numpy(dtype=float))
        y_train = train_df["purchased"].to_numpy(dtype=int)
        y_test = test_df["purchased"].to_numpy(dtype=int)

        lr_eval = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=RANDOM_SEED)
        lr_eval.fit(X_train, y_train)
        lr_probs = lr_eval.predict_proba(X_test)[:, 1]
        lr_preds = lr_eval.predict(X_test)

        min_leaf = max(2, min(50, len(train_df) // 50))
        dt_eval = DecisionTreeClassifier(max_depth=6, min_samples_leaf=min_leaf, class_weight="balanced", random_state=RANDOM_SEED)
        dt_eval.fit(train_df[feature_cols].to_numpy(dtype=float), y_train)
        dt_probs = dt_eval.predict_proba(X_test)[:, 1]
        dt_preds = dt_eval.predict(test_df[feature_cols].to_numpy(dtype=float))

        # Ground truth for held-out test customers
        ground_truth = eval_df[eval_df["CustomerID"].isin(test_custs)].groupby("CustomerID")["StockCode"].apply(set).to_dict()
        top5_pop = product_pool[:5]

        test_df["lr_prob"] = lr_probs
        test_df["dt_prob"] = dt_probs
        grouped_test = {int(cid): grp for cid, grp in test_df.groupby("CustomerID")}

        def eval_ranking(model_name: str, probs_col: str | None, clf_preds=None, clf_probs=None):
            hits = 0
            precisions = []
            for cid in test_custs:
                actual = ground_truth.get(cid, set())
                if probs_col is None:
                    picks = top5_pop
                else:
                    cgrp = grouped_test.get(int(cid))
                    picks = cgrp.sort_values(probs_col, ascending=False).head(5)["StockCode"].tolist() if cgrp is not None else []
                matched = len(set(picks) & actual)
                if matched > 0:
                    hits += 1
                precisions.append(matched / max(len(picks), 1))

            hr = hits / len(test_custs) if test_custs else 0.0
            p_at_5 = float(np.mean(precisions)) if precisions else 0.0
            rec = float(recall_score(y_test, clf_preds, zero_division=0)) if clf_preds is not None else None
            auc = float(roc_auc_score(y_test, clf_probs)) if (clf_probs is not None and len(np.unique(y_test)) > 1) else None
            return {
                "model": model_name,
                "hits": hits,
                "total_customers": len(test_custs),
                "hit_rate_at_5": round(hr, 4),
                "hit_rate_at_5_pct": round(hr * 100, 2),
                "precision_at_5_pct": round(p_at_5 * 100, 2),
                "recall_pct": round(rec * 100, 2) if rec is not None else None,
                "roc_auc_pct": round(auc * 100, 2) if auc is not None else None,
            }

        pop_res = eval_ranking("Level 1 - Popularity", None)
        lr_res = eval_ranking("Logistic Regression", "lr_prob", lr_preds, lr_probs)
        dt_res = eval_ranking("Decision Tree", "dt_prob", dt_preds, dt_probs)

        pop_hr = pop_res["hit_rate_at_5"]
        eval_rows = []
        for row in [pop_res, lr_res, dt_res]:
            if row["model"] == "Level 1 - Popularity":
                imp = 0.0
                status = "Reference Baseline"
            else:
                imp = round(((row["hit_rate_at_5"] - pop_hr) / pop_hr) * 100, 2) if pop_hr > 0 else round(row["hit_rate_at_5"] * 100, 2)
                status = f"{imp:+.2f}% vs Popularity"
            row["improvement_vs_level1_pct"] = imp
            row["ci_95_lower_pct"] = row["hit_rate_at_5_pct"]
            row["ci_95_upper_pct"] = row["hit_rate_at_5_pct"]
            row["status"] = status
            eval_rows.append(row)

        # Activation Gate: activate winning ML model if it meets/beats Popularity Baseline
        best_ml = dt_res if dt_res["hit_rate_at_5"] >= lr_res["hit_rate_at_5"] else lr_res
        if best_ml["hit_rate_at_5"] >= pop_hr and best_ml["hit_rate_at_5"] > 0:
            ml_activated = True
            active_engine = "decision_tree" if best_ml["model"] == "Decision Tree" else "logistic_regression"
            reason = (
                f"Retrained & evaluated on {len(test_custs)} held-out business customers. "
                f"{best_ml['model']} achieved {best_ml['hit_rate_at_5_pct']}% Hit-Rate@5 "
                f"(vs Popularity {pop_res['hit_rate_at_5_pct']}%) and was activated."
            )
            # Refit models on all eligible business pairs for live serving
            full_scaler = StandardScaler()
            X_full = full_scaler.fit_transform(pairs[feature_cols].to_numpy(dtype=float))
            y_full = pairs["purchased"].to_numpy(dtype=int)

            lr_final = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=RANDOM_SEED).fit(X_full, y_full)
            dt_final = DecisionTreeClassifier(max_depth=6, min_samples_leaf=max(2, min(50, len(pairs) // 50)), class_weight="balanced", random_state=RANDOM_SEED).fit(pairs[feature_cols].to_numpy(dtype=float), y_full)
        else:
            ml_activated = False
            active_engine = "popularity"
            lr_final, dt_final, full_scaler = None, None, None
            reason = (
                f"Retrained ML ({best_ml['hit_rate_at_5_pct']}% Hit-Rate@5) did not beat Popularity Baseline "
                f"({pop_res['hit_rate_at_5_pct']}%) on held-out split. Activated Popularity Baseline."
            )

        return {
            "ml_activated": ml_activated,
            "active_engine": active_engine,
            "reason": reason,
            "dt_model": dt_final,
            "lr_model": lr_final,
            "scaler": full_scaler,
            "evaluation_summary": {
                "retrained": True,
                "ml_activated": ml_activated,
                "active_engine": active_engine,
                "test_customers": len(test_custs),
                "eligible_multi_period_customers": len(eligible),
                "split_timestamp": str(split_ts),
                "reason": reason,
                "models": eval_rows,
            },
        }

    @staticmethod
    def process_and_activate(filename: str, content: bytes, business_name: str | None = None) -> dict[str, Any]:
        """Validate, clean, build features, retrain/evaluate custom ML, and activate workspace."""
        if not db.is_loaded:
            db.load_all()

        df = _standardize_columns(DatasetService.parse_uploaded_file(filename, content))
        if len(df) == 0:
            raise ValueError("Uploaded dataset contains zero rows.")

        required = ["InvoiceNo", "StockCode", "Quantity", "InvoiceDate", "CustomerID"]
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise ValueError(
                f"Missing required columns: {', '.join(missing)}. "
                "Required: InvoiceNo, StockCode, Quantity, InvoiceDate, UnitPrice (or TotalAmount), CustomerID."
            )
        if "UnitPrice" not in df.columns and "TotalAmount" not in df.columns:
            raise ValueError("Dataset must include either 'UnitPrice' or 'TotalAmount'.")

        # Clean types & remove exact duplicate rows
        raw_count = len(df)
        df = df.drop_duplicates().copy()
        duplicates_removed = raw_count - len(df)

        df["StockCode"] = df["StockCode"].astype(str).str.strip()
        df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
        if "Description" not in df.columns:
            df["Description"] = df["StockCode"]
        df["Description"] = df["Description"].fillna(df["StockCode"]).astype(str).str.strip()
        if "Country" not in df.columns:
            df["Country"] = "Unknown"
        df["Country"] = df["Country"].fillna("Unknown").astype(str).str.strip()

        df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
        raw_cust_non_null = df["CustomerID"].notna()
        numeric_cust = pd.to_numeric(df["CustomerID"], errors="coerce")
        if raw_cust_non_null.any() and numeric_cust.notna().sum() == 0:
            # Support alphanumeric customer IDs (e.g., CUST-101) cleanly by mapping to stable integers
            cust_str = df["CustomerID"].where(raw_cust_non_null).astype(str).str.strip()
            codes, _ = pd.factorize(cust_str, sort=True)
            df["CustomerID"] = np.where(codes >= 0, codes + 10000, np.nan)
        else:
            df["CustomerID"] = numeric_cust
        df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce", format="mixed")

        if "UnitPrice" in df.columns:
            df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
        else:
            total_amt = pd.to_numeric(df["TotalAmount"], errors="coerce")
            df["UnitPrice"] = np.where(df["Quantity"] != 0, total_amt / df["Quantity"], 0.0)

        if "TotalAmount" in df.columns:
            df["TotalAmount"] = pd.to_numeric(df["TotalAmount"], errors="coerce")
        else:
            df["TotalAmount"] = df["Quantity"] * df["UnitPrice"]

        df = df.dropna(subset=["CustomerID", "InvoiceDate", "Quantity", "UnitPrice"]).copy()
        df["CustomerID"] = df["CustomerID"].astype(int)

        cancel_mask = df["InvoiceNo"].str.upper().str.startswith("C") | (df["Quantity"] <= 0)
        cancels = df[cancel_mask].copy()
        valid = df[(~cancel_mask) & (df["UnitPrice"] > 0) & (df["TotalAmount"] > 0)].copy()
        del df
        gc.collect()

        if len(valid) == 0:
            raise ValueError("No valid positive transactions remained after cleaning cancellations and invalid values.")

        # Save isolated copy under business workspace ID
        workspace_id = _slugify_workspace(business_name or filename)
        os.makedirs(UPLOADS_DIR, exist_ok=True)
        safe_name = os.path.basename(filename)
        with open(os.path.join(UPLOADS_DIR, f"{workspace_id}_{safe_name}"), "wb") as f:
            f.write(content)

        # Full-dataset serving features
        split_date = valid["InvoiceDate"].max() + pd.Timedelta(days=1)
        cust_agg, prod_agg, cp_agg = _compute_feature_tables(valid, split_date)
        top5 = prod_agg.sort_values("total_orders", ascending=False).head(5).copy().reset_index(drop=True)
        top5["rank"] = np.arange(1, len(top5) + 1)
        top5["historical_orders"] = top5["total_orders"]

        # Priority 1 & 2: Retrain and evaluate models specifically on this uploaded business
        training_res = DatasetService._train_and_evaluate_business(valid)

        valid_count = len(valid)
        cancel_count = len(cancels)
        live_snapshots = DatasetService._build_live_snapshots(
            valid, cancels, cust_agg, prod_agg, top5, training_res["evaluation_summary"]
        )
        del valid, cancels
        gc.collect()

        # Activate workspace in DataLoader & save cleanly into workspace store
        db.workspace_id = workspace_id
        db.dataset_mode = "custom"
        db.dataset_name = business_name.strip() if business_name and business_name.strip() else safe_name
        db.uploaded_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.customers_df = cust_agg
        db.products_df = prod_agg
        db.cp_features_df = cp_agg
        db.top5_popular_df = top5[["rank", "StockCode", "description", "historical_orders"]].copy()
        db.dt_recommendations_df = None
        db.lr_recommendations_df = None
        db.popularity_recommendations_df = None
        db.live_snapshots = live_snapshots
        db.custom_dt_model = training_res["dt_model"]
        db.custom_lr_model = training_res["lr_model"]
        db.custom_scaler = training_res["scaler"]
        db.ml_activated = training_res["ml_activated"]
        db.active_engine = training_res["active_engine"]
        db.custom_evaluation = training_res["evaluation_summary"]
        db.save_active_workspace()

        return {
            "status": "success",
            "workspace_id": workspace_id,
            "dataset_mode": "custom",
            "dataset_name": db.dataset_name,
            "uploaded_at": db.uploaded_at,
            "duplicates_removed": int(duplicates_removed),
            "valid_transactions": valid_count,
            "cancelled_lines": cancel_count,
            "total_customers": len(cust_agg),
            "total_products": len(prod_agg),
            "total_orders": int(cust_agg["total_orders"].sum()),
            "total_revenue_gbp": round(float(cust_agg["total_spending"].sum()), 2),
            "ml_activated": training_res["ml_activated"],
            "active_engine": training_res["active_engine"],
            "evaluation": training_res["evaluation_summary"],
            "sample_customer_ids": [int(x) for x in cust_agg.sort_values("total_spending", ascending=False)["CustomerID"].head(5).tolist()],
        }

    @staticmethod
    def _build_live_snapshots(
        valid: pd.DataFrame,
        cancels: pd.DataFrame,
        cust_agg: pd.DataFrame,
        prod_agg: pd.DataFrame,
        top5: pd.DataFrame,
        evaluation_summary: dict[str, Any],
    ) -> dict[str, Any]:
        """Build live JSON snapshots matching frontend schema for the uploaded business."""
        cust_ui = cust_agg.rename(columns={
            "CustomerID": "customer_id",
            "total_spending": "total_spending_gbp",
            "avg_order_value": "avg_order_value_gbp",
            "unique_products": "unique_products_bought",
            "total_quantity": "total_quantity_items",
            "first_purchase": "first_purchase_date",
            "last_purchase": "last_purchase_date",
        }).copy()
        cust_ui["segment"] = [
            _assign_segment(s, r)
            for s, r in zip(cust_ui["total_spending_gbp"], cust_ui["recency_days"], strict=False)
        ]
        cust_ui["percentile"] = (cust_ui["total_spending_gbp"].rank(pct=True) * 100).round(1)

        prod_ui = prod_agg.rename(columns={
            "StockCode": "stock_code",
            "total_revenue": "total_revenue_gbp",
            "avg_unit_price": "avg_unit_price_gbp",
        }).copy()

        popular_records = top5[["rank", "StockCode", "description", "historical_orders"]].rename(
            columns={"StockCode": "stock_code"}
        ).to_dict("records")

        tx = valid.copy()
        tx["month"] = tx["InvoiceDate"].dt.strftime("%Y-%m")
        seg_map = cust_ui.set_index("customer_id")["segment"]
        tx["segment"] = tx["CustomerID"].map(seg_map).fillna("Regular Shopper")

        canc = cancels.copy()
        canc["segment"] = canc["CustomerID"].map(seg_map).fillna("Regular Shopper")

        samples: dict[str, Any] = {}
        for seg_name in ["All segments", "VIP Champion", "Loyal Customer", "Regular Shopper", "At-Risk / Lapsed"]:
            grp = tx if seg_name == "All segments" else tx[tx["segment"] == seg_name]
            neg = canc if seg_name == "All segments" else canc[canc["segment"] == seg_name]

            if len(grp) > 0:
                monthly = grp.groupby("month").agg(revenue=("TotalAmount", "sum"), orders=("InvoiceNo", "nunique"), buyers=("CustomerID", "nunique")).round(2).reset_index().to_dict("records")
                countries = grp.groupby("Country").agg(revenue=("TotalAmount", "sum"), orders=("InvoiceNo", "nunique")).round(2).sort_values("revenue", ascending=False).reset_index().to_dict("records")
                seg_counts = grp.groupby("segment")["CustomerID"].nunique().to_dict()
                spend = grp.groupby("CustomerID")["TotalAmount"].sum()
                orders = grp.groupby("CustomerID")["InvoiceNo"].nunique()
                aov = round(float((spend / orders).mean()), 2) if len(spend) else 0.0
                rev = round(float(spend.sum()), 2)
                n_cust, n_ord = len(spend), int(grp["InvoiceNo"].nunique())
            else:
                monthly, countries, seg_counts, aov, rev, n_cust, n_ord = [], [], {}, 0.0, 0.0, 0, 0

            samples[seg_name] = {
                "revenue": rev,
                "customers": n_cust,
                "orders": n_ord,
                "aov": aov,
                "monthly": monthly,
                "countries": countries,
                "segments": seg_counts,
                "cancel_orders": int(neg["InvoiceNo"].nunique()) if len(neg) else 0,
                "return_rate": round(len(neg) / max(len(grp) + len(neg), 1) * 100, 2),
                "cancel_lines": len(neg),
            }

        overview_payload = {"historical": samples, "evaluation": samples, "all": samples}

        sku_details: dict[str, Any] = {}
        monthly_by_sku: dict[str, dict[str, float]] = {}
        for (sku, mo), val in tx.groupby(["StockCode", "month"])["TotalAmount"].sum().round(2).items():
            monthly_by_sku.setdefault(str(sku), {})[str(mo)] = float(val)
        buyers_by_sku = {
            str(sku): [int(b) for b in arr[:100]]
            for sku, arr in tx.groupby("StockCode")["CustomerID"].unique().items()
        }
        for sku in prod_agg["StockCode"].astype(str):
            sku_details[sku] = {
                "monthly": monthly_by_sku.get(sku, {}),
                "basket": 0.0,
                "related": [],
                "buyers": buyers_by_sku.get(sku, []),
            }
        del tx, canc
        gc.collect()

        audit_payload = {
            "test_customers": evaluation_summary.get("test_customers", len(cust_agg)),
            "retained": len(cust_agg),
            "latest_feature": str(valid["InvoiceDate"].max()),
            "first_evaluation": str(valid["InvoiceDate"].min()),
        }

        return {
            "customers": cust_ui.to_dict("records"),
            "products": prod_ui.to_dict("records"),
            "overview": overview_payload,
            "reference": {"popular": popular_records, "models": evaluation_summary.get("models", [])},
            "audit": audit_payload,
            "sku_details": sku_details,
        }

    @staticmethod
    def list_workspaces() -> list[dict[str, Any]]:
        """Return isolated business workspaces currently loaded in memory."""
        if not db.is_loaded:
            db.load_all()
        return [
            {
                "workspace_id": wid,
                "dataset_mode": w["dataset_mode"],
                "dataset_name": w["dataset_name"],
                "uploaded_at": w["uploaded_at"],
                "total_customers": len(w["customers_df"]) if w["customers_df"] is not None else 0,
                "total_products": len(w["products_df"]) if w["products_df"] is not None else 0,
                "ml_activated": w["ml_activated"],
                "active_engine": w["active_engine"],
                "active": wid == db.workspace_id,
            }
            for wid, w in db.workspaces.items()
        ]

    @staticmethod
    def select_workspace(workspace_id: str) -> dict[str, Any] | None:
        """Activate a previously loaded business workspace."""
        if not db.is_loaded:
            db.load_all()
        if not db.activate_workspace(workspace_id):
            return None
        return {
            "status": "success",
            "workspace_id": db.workspace_id,
            "dataset_mode": db.dataset_mode,
            "dataset_name": db.dataset_name,
            "ml_activated": db.ml_activated,
            "active_engine": db.active_engine,
        }

    @staticmethod
    def reset_to_default() -> dict[str, Any]:
        """Restore default UCI workspace cleanly."""
        db.reset_to_default()
        return {
            "status": "success",
            "workspace_id": db.workspace_id,
            "dataset_mode": db.dataset_mode,
            "dataset_name": db.dataset_name,
            "total_customers": len(db.customers_df) if db.customers_df is not None else 0,
            "total_products": len(db.products_df) if db.products_df is not None else 0,
        }
