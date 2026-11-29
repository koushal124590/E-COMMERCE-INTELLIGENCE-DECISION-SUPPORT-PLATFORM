"""
Machine Learning Recommendation Pipeline (Beginner-Friendly)
E-Commerce Intelligence & Decision Support Platform

What this file does:
1. Builds labeled (Customer, Product) pairs from historical features & future purchases.
2. Splits customers 70% Train / 30% Test (no data leakage across customers).
3. Trains Logistic Regression and Decision Tree classifiers on 19 features.
4. Ranks Top-5 products per test customer and saves models to models/trained_models/.
"""

import os

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

PROCESSED_DIR = os.path.join("data", "processed")
MODEL_DIR = os.path.join("models", "trained_models")

TOP_K = 5
POOL_SIZE = 500
TEST_SIZE = 0.3
RANDOM_SEED = 42

CUSTOMER_FEATURES = [
    "total_orders", "total_spending", "total_quantity", "unique_products",
    "avg_order_value", "recency_days", "tenure_days", "avg_days_between_orders",
]
PRODUCT_FEATURES = [
    "total_quantity_sold", "total_revenue", "total_orders",
    "unique_customers", "avg_unit_price", "popularity_score",
]
INTERACTION_FEATURES = [
    "purchase_count", "total_qty_purchased", "total_spent_on_product",
    "days_since_last_purchase", "has_previous_purchase",
]


def build_ml_dataset():
    """Step 1: Load feature tables and create labeled (Customer, Product) pairs."""
    print("[1/5] Loading feature tables and building candidate pairs...")
    cust_feat = pd.read_csv(os.path.join(PROCESSED_DIR, "customer_features.csv"))
    prod_feat = pd.read_csv(os.path.join(PROCESSED_DIR, "product_features.csv"))
    cp_feat = pd.read_csv(os.path.join(PROCESSED_DIR, "customer_product_features.csv"))
    historical = pd.read_csv(os.path.join(PROCESSED_DIR, "historical_transactions.csv"), dtype={"InvoiceNo": str, "StockCode": str})
    evaluation = pd.read_csv(os.path.join(PROCESSED_DIR, "evaluation_transactions.csv"), dtype={"InvoiceNo": str, "StockCode": str})

    eligible = sorted(set(historical["CustomerID"].unique()) & set(evaluation["CustomerID"].unique()))
    product_pool = historical.groupby("StockCode")["InvoiceNo"].nunique().sort_values(ascending=False).head(POOL_SIZE).index.tolist()

    # All (eligible customer, top-500 product) pairs
    pairs = pd.DataFrame([(c, p) for c in eligible for p in product_pool], columns=["CustomerID", "StockCode"])

    # Ground truth labels: 1 if bought in evaluation period, else 0
    eval_buys = evaluation[evaluation["CustomerID"].isin(eligible)].drop_duplicates(["CustomerID", "StockCode"])[["CustomerID", "StockCode"]].copy()
    eval_buys["purchased"] = 1
    pairs = pairs.merge(eval_buys, on=["CustomerID", "StockCode"], how="left")
    pairs["purchased"] = pairs["purchased"].fillna(0).astype(int)

    # Merge the 19 features
    pairs = pairs.merge(cust_feat[["CustomerID"] + CUSTOMER_FEATURES], on="CustomerID", how="left")
    prod_renamed = prod_feat.rename(columns={c: f"prod_{c}" for c in PRODUCT_FEATURES})
    pairs = pairs.merge(prod_renamed[["StockCode"] + [f"prod_{c}" for c in PRODUCT_FEATURES]], on="StockCode", how="left")
    pairs = pairs.merge(cp_feat[["CustomerID", "StockCode"] + INTERACTION_FEATURES], on=["CustomerID", "StockCode"], how="left").fillna(0)

    print(f"  Built {len(pairs):,} pairs ({pairs['purchased'].sum():,} positives)")
    return pairs, eligible, evaluation


def train_models(pairs: pd.DataFrame, eligible: list[int]):
    """Step 2: Split by customer (70/30), scale features, and train LR & Decision Tree."""
    print("[2/5] Splitting 70/30 by CustomerID and training ML models...")
    _, test_custs = train_test_split(eligible, test_size=TEST_SIZE, random_state=RANDOM_SEED)
    train_df = pairs[~pairs["CustomerID"].isin(test_custs)]
    test_df = pairs[pairs["CustomerID"].isin(test_custs)].copy()

    feature_cols = [c for c in pairs.columns if c not in ["CustomerID", "StockCode", "purchased"]]
    scaler = StandardScaler()
    X_train = scaler.fit_transform(train_df[feature_cols].values)
    X_test = scaler.transform(test_df[feature_cols].values)
    y_train, y_test = train_df["purchased"].values, test_df["purchased"].values

    # Logistic Regression
    lr_model = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=RANDOM_SEED, n_jobs=-1)
    lr_model.fit(X_train, y_train)
    lr_probs = lr_model.predict_proba(X_test)[:, 1]
    _print_metrics("Logistic Regression", y_test, lr_model.predict(X_test), lr_probs)

    # Decision Tree
    dt_model = DecisionTreeClassifier(max_depth=10, min_samples_leaf=50, class_weight="balanced", random_state=RANDOM_SEED)
    dt_model.fit(X_train, y_train)
    dt_probs = dt_model.predict_proba(X_test)[:, 1]
    _print_metrics("Decision Tree", y_test, dt_model.predict(X_test), dt_probs)

    return lr_model, dt_model, scaler, feature_cols, test_df, test_custs, lr_probs, dt_probs


def _print_metrics(name: str, y_true, y_pred, y_prob):
    print(
        f"  {name}: Acc={accuracy_score(y_true, y_pred):.4f} | "
        f"Prec={precision_score(y_true, y_pred, zero_division=0):.4f} | "
        f"Rec={recall_score(y_true, y_pred, zero_division=0):.4f} | "
        f"F1={f1_score(y_true, y_pred, zero_division=0):.4f} | "
        f"AUC={roc_auc_score(y_true, y_prob):.4f}"
    )


def generate_top5_recommendations(test_df, lr_probs, dt_probs, test_custs, evaluation):
    """Step 3: Rank Top-5 products per test customer and compute Hit-Rate@5."""
    print("[3/5] Ranking Top-5 recommendations & calculating Hit-Rate@5...")
    preds = test_df[["CustomerID", "StockCode", "purchased"]].copy()
    preds["lr_probability"] = lr_probs
    preds["dt_probability"] = dt_probs

    ground_truth = evaluation[evaluation["CustomerID"].isin(test_custs)].groupby("CustomerID")["StockCode"].apply(set).to_dict()
    results = {}

    for model_name, prob_col in [("Logistic Regression", "lr_probability"), ("Decision Tree", "dt_probability")]:
        rec_rows = []
        hits = 0
        for cid in test_custs:
            top5 = preds[preds["CustomerID"] == cid].sort_values(prob_col, ascending=False).head(TOP_K)
            actual = ground_truth.get(cid, set())
            if set(top5["StockCode"]) & actual:
                hits += 1
            for rank, (_, row) in enumerate(top5.iterrows(), 1):
                rec_rows.append({
                    "CustomerID": int(cid),
                    "rank": rank,
                    "recommended_product": row["StockCode"],
                    "probability": round(float(row[prob_col]), 6),
                    "was_hit": 1 if row["StockCode"] in actual else 0,
                })
        hr = hits / len(test_custs)
        print(f"  {model_name} Hit-Rate@{TOP_K}: {hr*100:.2f}% ({hits}/{len(test_custs)})")
        results[model_name] = {"hit_rate": hr, "hits": hits, "total": len(test_custs), "rec_df": pd.DataFrame(rec_rows)}

    return results, preds


def save_outputs(lr_model, dt_model, scaler, feature_cols, results, preds):
    """Step 4: Save trained .joblib models and prediction CSVs."""
    print("[4/5] Saving models and recommendation CSVs...")
    os.makedirs(MODEL_DIR, exist_ok=True)
    os.makedirs(PROCESSED_DIR, exist_ok=True)

    joblib.dump(lr_model, os.path.join(MODEL_DIR, "logistic_regression.joblib"))
    joblib.dump(dt_model, os.path.join(MODEL_DIR, "decision_tree.joblib"))
    joblib.dump(scaler, os.path.join(MODEL_DIR, "feature_scaler.joblib"))
    with open(os.path.join(MODEL_DIR, "feature_columns.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(feature_cols))

    preds.to_csv(os.path.join(PROCESSED_DIR, "ml_predictions.csv"), index=False)
    metrics_rows = []
    for name, data in results.items():
        safe = name.lower().replace(" ", "_")
        data["rec_df"].to_csv(os.path.join(PROCESSED_DIR, f"{safe}_recommendations.csv"), index=False)
        metrics_rows.append({
            "model": name,
            "hit_rate_at_5": round(data["hit_rate"], 4),
            "hits": data["hits"],
            "total_customers": data["total"],
            "hit_rate_pct": round(data["hit_rate"] * 100, 2),
        })
    pd.DataFrame(metrics_rows).to_csv(os.path.join(PROCESSED_DIR, "ml_model_metrics.csv"), index=False)
    print("  [OK] Models and outputs saved cleanly.")


def run_ml_pipeline():
    """Run complete ML model training and recommendation generation."""
    pairs, eligible, evaluation = build_ml_dataset()
    lr, dt, scaler, feat_cols, test_df, test_custs, lr_p, dt_p = train_models(pairs, eligible)
    results, preds = generate_top5_recommendations(test_df, lr_p, dt_p, test_custs, evaluation)
    save_outputs(lr, dt, scaler, feat_cols, results, preds)
    print("[5/5] ML pipeline complete!")
    return results


if __name__ == "__main__":
    run_ml_pipeline()
