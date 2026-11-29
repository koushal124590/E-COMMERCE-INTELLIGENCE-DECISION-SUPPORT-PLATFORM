# Power BI / Tableau Management Report Guide

Power BI Desktop (`.pbix`) and Tableau (`.twbx`) report files are created using their desktop GUI tools rather than Python scripts. All clean datasets required to build your management-facing report are already generated in `data/processed/` and `outputs/`.

---

## 1. Datasets to Import into Power BI Desktop

Open **Power BI Desktop** -> **Get Data** -> **Text/CSV** and import these 4 files:

1. `data/processed/customer_features.csv` — 4,933 customer profiles (RFM metrics, spending, orders, country)
2. `data/processed/product_features.csv` — 4,235 catalog SKUs (revenue, orders, popularity score)
3. `data/processed/decision_tree_recommendations.csv` — Top-5 personalized recommendations & evaluation hits
4. `outputs/model_evaluation_metrics.csv` — Official Hit-Rate@5 & 95% confidence interval table

*(Optional)* For monthly trend visuals, also import `data/processed/cleaned_transactions.csv` or connect directly to PostgreSQL if you have migrated the database using `backend/database/migrate_to_postgres.py`.

---

## 2. Recommended Data Model Relationships

In Power BI **Model View**, verify/create these relationships:
- `customer_features[CustomerID]` (1) ➔ (*) `decision_tree_recommendations[CustomerID]`
- `product_features[StockCode]` (1) ➔ (*) `decision_tree_recommendations[recommended_product]`

---

## 3. Useful DAX Measures

Create a Measures table or add these measures to `customer_features`:

```dax
Total Revenue (GBP) = SUM(customer_features[total_spending])
Total Orders = SUM(customer_features[total_orders])
Average Order Value = AVERAGE(customer_features[avg_order_value])
Total Customers = COUNTROWS(customer_features)
Recommendation Hit Rate % = DIVIDE(SUM(decision_tree_recommendations[was_hit]), COUNTROWS(decision_tree_recommendations), 0)
```

---

## 4. Suggested 4-Page Report Layout

1. **Page 1 — Executive Overview:** KPI cards (`Total Revenue`, `Total Customers`, `Total Orders`, `Average Order Value`) + Revenue by Country map/bar chart.
2. **Page 2 — Customer RFM Intelligence:** Scatter plot (`recency_days` vs `total_spending`), customer country slicer, and Top-10 VIP Customers table.
3. **Page 3 — Product Catalog Performance:** Top-10 products by `total_revenue` and `popularity_score`, plus SKU search slicer.
4. **Page 4 — ML Model Comparison:** Clustered bar chart from `model_evaluation_metrics.csv` comparing `hit_rate_pct` across Decision Tree (76.06%), Logistic Regression (75.03%), Popularity (49.92%), and Random (18.05%).

Save your finished file inside this folder as:
`powerbi/reports/EcomIQ_Management_Report.pbix`
