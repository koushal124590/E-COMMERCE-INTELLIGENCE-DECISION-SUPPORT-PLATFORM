"""Build the browser's historical analytics from the project's processed CSV files."""
import argparse
import json
from pathlib import Path

import duckdb
import pandas as pd


def main(root, destination):
    source = root / "data" / "processed"
    destination.mkdir(parents=True, exist_ok=True)

    def read(name):
        return pd.read_csv(source / (name + ".csv"), dtype={"StockCode": str, "recommended_product": str})

    def save(name, value):
        (destination / (name + ".json")).write_text(
            json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8"
        )

    customers = read("customer_features").rename(columns={
        "CustomerID": "customer_id", "total_spending": "total_spending_gbp", "avg_order_value": "avg_order_value_gbp",
        "unique_products": "unique_products_bought", "total_quantity": "total_quantity_items",
        "first_purchase": "first_purchase_date", "last_purchase": "last_purchase_date"
    }).drop(columns="avg_days_between_orders")
    customers["segment"] = "Regular Shopper"
    customers.loc[customers.recency_days > 180, "segment"] = "At-Risk / Lapsed"
    customers.loc[customers.total_spending_gbp >= 1000, "segment"] = "Loyal Customer"
    customers.loc[(customers.total_spending_gbp >= 2000) & (customers.recency_days <= 60), "segment"] = "VIP Champion"
    customers["percentile"] = (customers.total_spending_gbp.rank(pct=True) * 100).round(1)
    save("customers", customers.to_dict("records"))
    products = read("product_features").rename(columns={
        "StockCode": "stock_code", "total_revenue": "total_revenue_gbp", "avg_unit_price": "avg_unit_price_gbp"
    }).fillna({"description": "Unnamed product"})
    save("products", products.to_dict("records"))
    popular = read("top5_popular_products").rename(columns={"StockCode": "stock_code"}).to_dict("records")
    metrics = pd.read_csv(root / "outputs" / "model_evaluation_metrics.csv").rename(columns={
        "hit_rate_pct": "hit_rate_at_5_pct", "improvement_over_level1_pct": "improvement_vs_level1_pct"
    })
    save("reference", {"popular": popular, "models": metrics.to_dict("records")})

    tx = pd.concat([read("historical_transactions"), read("evaluation_transactions")], ignore_index=True)
    tx["month"] = tx.InvoiceDate.str[:7]
    tx["segment"] = tx.CustomerID.map(customers.set_index("customer_id").segment).fillna("New in evaluation")
    cancels = read("cancellations")
    cancels["segment"] = cancels.CustomerID.map(customers.set_index("customer_id").segment).fillna("New in evaluation")
    cancels = cancels[cancels.CustomerID.notna()]
    overview = {}
    for period in ["historical", "evaluation", "all"]:
        rows = tx
        returns = cancels
        if period != "all":
            historical = period == "historical"
            rows = rows[(rows.month < "2011-06") == historical]
            returns = returns[(returns.InvoiceDate.str[:7] < "2011-06") == historical]
        samples = {}
        for segment in ["All segments", *customers.segment.unique(), "New in evaluation"]:
            group = rows if segment == "All segments" else rows[rows.segment == segment]
            negatives = returns if segment == "All segments" else returns[returns.segment == segment]
            monthly = group.groupby("month").agg(revenue=("TotalAmount", "sum"), orders=("InvoiceNo", "nunique"), buyers=("CustomerID", "nunique")).round(2)
            countries = group.groupby("Country").agg(revenue=("TotalAmount", "sum"), orders=("InvoiceNo", "nunique")).round(2).sort_values("revenue", ascending=False)
            segments = group.groupby("segment").CustomerID.nunique()
            spend = group.groupby("CustomerID").TotalAmount.sum()
            orders = group.groupby("CustomerID").InvoiceNo.nunique()
            samples[segment] = {
                "revenue": round(float(spend.sum()), 2), "customers": len(spend), "orders": int(group.InvoiceNo.nunique()),
                "aov": round(float((spend / orders).mean()), 2) if len(spend) else 0,
                "monthly": monthly.reset_index().to_dict("records"), "countries": countries.reset_index().to_dict("records"),
                "segments": segments.to_dict(), "cancel_orders": int(negatives.InvoiceNo.nunique()),
                "return_rate": round(len(negatives) / max(len(group) + len(negatives), 1) * 100, 2),
                "cancel_lines": len(negatives)
            }
        overview[period] = samples
    save("overview", overview)

    history = tx[tx.month < "2011-06"]
    pairs = read("customer_product_features").set_index(["CustomerID", "StockCode"])
    for model in ["decision_tree", "logistic_regression", "popularity"]:
        recommendations = {}
        for row in read(model + "_recommendations").itertuples():
            pair = (row.CustomerID, row.recommended_product)
            frequency, recency = 0, None
            if pair in pairs.index:
                feature = pairs.loc[pair]
                frequency, recency = int(feature.purchase_count), int(feature.days_since_last_purchase)
            recommendations.setdefault(row.CustomerID, []).append({
                "rank": row.rank, "stock_code": row.recommended_product, "purchase_probability": getattr(row, "probability", None),
                "bought_in_evaluation": bool(row.was_hit), "previous_orders": frequency, "days_since": recency
            })
        save(model, recommendations)
    save("audit", {"latest_feature": str(history.InvoiceDate.max()), "first_evaluation": str(tx[tx.month >= "2011-06"].InvoiceDate.min()),
        "test_customers": int(read("decision_tree_recommendations").CustomerID.nunique()),
        "retained": len(set(history.CustomerID) & set(tx[tx.month >= "2011-06"].CustomerID))})

    # Collapse duplicate invoice lines before counting baskets shared by two SKUs.
    connection = duckdb.connect()
    connection.register("history", history)
    connection.execute("create table items as select distinct InvoiceNo, StockCode from history")
    companions = connection.sql("""
        select sku, other, n from (
          select a.StockCode sku, b.StockCode other, count(*) n,
                 row_number() over(partition by a.StockCode order by count(*) desc, b.StockCode) ranking
          from items a join items b using(InvoiceNo) where a.StockCode <> b.StockCode group by 1,2
        ) where ranking <= 3 order by sku, ranking
    """).fetchall()
    related = {}
    for sku, other, count in companions:
        related.setdefault(sku, []).append([other, count])
    baskets = history.groupby("InvoiceNo").TotalAmount.sum()
    mean_basket = history.drop_duplicates(["StockCode", "InvoiceNo"]).assign(
        basket=lambda f: f.InvoiceNo.map(baskets)).groupby("StockCode").basket.mean()
    shards = {}
    for sku, group in history.groupby("StockCode"):
        key = str(sum(sku.encode("utf-8")) % 32)
        shards.setdefault(key, {})[sku] = {
            "buyers": sorted(int(i) for i in group.CustomerID.unique()),
            "basket": round(float(mean_basket[sku]), 2), "related": related.get(sku, []),
            "monthly": group.groupby("month").TotalAmount.sum().round(2).to_dict()
        }
    for key, shard in shards.items():
        save("sku-" + key, shard)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    main(args.project, Path(__file__).parent / "static" / "data")
