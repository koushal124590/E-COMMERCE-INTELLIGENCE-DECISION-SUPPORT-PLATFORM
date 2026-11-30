"""
Automated Management Reports Generator (Power BI Alternative)
E-Commerce Intelligence & Decision Support Platform (EcomIQ)

Purpose:
--------
Replaces manual Power BI Desktop report authoring with automated, reproducible
management-facing outputs:
  1. powerbi/reports/EcomIQ_Management_Report.html -> Interactive Plotly dashboard
  2. powerbi/reports/EcomIQ_Executive_Report.pdf   -> Printable PDF report for submission

Usage:
------
  python src/generate_reports.py
"""

import json
import os
import sys

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

DATA_DIR = os.path.join(BASE_DIR, "data", "processed")
OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")
FIGURES_DIR = os.path.join(OUTPUTS_DIR, "figures")
SNAPSHOT_DIR = os.path.join(BASE_DIR, "frontend", "static", "data")
REPORTS_DIR = os.path.join(BASE_DIR, "powerbi", "reports")

os.makedirs(REPORTS_DIR, exist_ok=True)


def assign_segment(row: pd.Series) -> str:
    """Assign consistent RFM segment label matching backend rules."""
    spend = float(row.get("total_spending", 0.0))
    recency = int(row.get("recency_days", 999))
    if spend >= 2000 and recency <= 60:
        return "VIP Champion"
    if spend >= 1000:
        return "Loyal Customer"
    if recency > 180:
        return "At-Risk / Lapsed"
    return "Regular Shopper"


def load_report_data():
    """Load processed datasets and evaluation metrics."""
    customers_df = pd.read_csv(os.path.join(DATA_DIR, "customer_features.csv"))
    customers_df["segment"] = customers_df.apply(assign_segment, axis=1)

    products_df = pd.read_csv(os.path.join(DATA_DIR, "product_features.csv"))
    metrics_df = pd.read_csv(os.path.join(OUTPUTS_DIR, "model_evaluation_metrics.csv"))

    overview_path = os.path.join(SNAPSHOT_DIR, "overview.json")
    overview_data = {}
    if os.path.exists(overview_path):
        with open(overview_path, encoding="utf-8") as f:
            overview_data = json.load(f)

    return customers_df, products_df, metrics_df, overview_data


def build_plotly_report(customers_df, products_df, metrics_df, overview_data) -> str:
    """Build a 4-panel interactive Plotly HTML report styled for dark dashboards."""
    fig = make_subplots(
        rows=3,
        cols=2,
        subplot_titles=(
            "1. Monthly Revenue Trend (Dec 2009 - Dec 2011)",
            "2. Customer RFM Segments (Count & Revenue)",
            "3. Top 10 International Markets (Excl. UK)",
            "4. Top 10 Products by Revenue (GBP)",
            "5. Customer Spend vs Recency Sample (RFM Map)",
            "6. ML Model Hit-Rate@5 vs Baselines (95% CI)",
        ),
        specs=[
            [{"type": "xy"}, {"type": "domain"}],
            [{"type": "xy"}, {"type": "xy"}],
            [{"type": "xy"}, {"type": "xy"}],
        ],
        vertical_spacing=0.11,
        horizontal_spacing=0.10,
    )

    # 1. Monthly Revenue Trend
    all_summary = overview_data.get("all", {}).get("All segments", {})
    monthly = all_summary.get("monthly", [])
    if monthly:
        months = [m["month"] for m in monthly]
        revs = [m["revenue"] for m in monthly]
        orders = [m["orders"] for m in monthly]
        fig.add_trace(
            go.Scatter(
                x=months,
                y=revs,
                mode="lines+markers",
                name="Monthly Revenue (GBP)",
                line={"color": "#60a5fa", "width": 3},
                marker={"size": 6},
                customdata=orders,
                hovertemplate="<b>%{x}</b><br>Revenue: £%{y:,.2f}<br>Orders: %{customdata:,}<extra></extra>",
            ),
            row=1,
            col=1,
        )

    # 2. Customer RFM Segments Pie
    seg_counts = customers_df["segment"].value_counts()
    fig.add_trace(
        go.Pie(
            labels=seg_counts.index.tolist(),
            values=seg_counts.values.tolist(),
            hole=0.45,
            marker={"colors": ["#f5f5f5", "#a3a3a3", "#60a5fa", "#525252"]},
            hovertemplate="<b>%{label}</b><br>Customers: %{value:,}<br>Share: %{percent}<extra></extra>",
            showlegend=False,
        ),
        row=1,
        col=2,
    )

    # 3. Top 10 Non-UK Markets
    countries = [c for c in all_summary.get("countries", []) if c["Country"] != "United Kingdom"][:10]
    if countries:
        c_names = [c["Country"] for c in reversed(countries)]
        c_revs = [c["revenue"] for c in reversed(countries)]
        fig.add_trace(
            go.Bar(
                x=c_revs,
                y=c_names,
                orientation="h",
                name="Market Revenue",
                marker={"color": "#34d399"},
                hovertemplate="<b>%{y}</b><br>Revenue: £%{x:,.2f}<extra></extra>",
            ),
            row=2,
            col=1,
        )

    # 4. Top 10 Products by Revenue
    top_prods = products_df.sort_values("total_revenue", ascending=False).head(10).iloc[::-1]
    short_desc = [f"{r['StockCode']} - {str(r['description'])[:24]}" for _, r in top_prods.iterrows()]
    fig.add_trace(
        go.Bar(
            x=top_prods["total_revenue"],
            y=short_desc,
            orientation="h",
            name="Product Revenue",
            marker={"color": "#c084fc"},
            hovertemplate="<b>%{y}</b><br>Revenue: £%{x:,.2f}<extra></extra>",
        ),
        row=2,
        col=2,
    )

    # 5. Customer Spend vs Recency Scatter (sampled up to 1,200 points for crisp responsiveness)
    sample_cust = customers_df.sample(min(1200, len(customers_df)), random_state=42)
    seg_color_map = {
        "VIP Champion": "#facc15",
        "Loyal Customer": "#34d399",
        "Regular Shopper": "#60a5fa",
        "At-Risk / Lapsed": "#f87171",
    }
    for seg_name, seg_color in seg_color_map.items():
        sub = sample_cust[sample_cust["segment"] == seg_name]
        fig.add_trace(
            go.Scatter(
                x=sub["recency_days"],
                y=sub["total_spending"],
                mode="markers",
                name=seg_name,
                marker={"size": 6, "opacity": 0.75, "color": seg_color},
                customdata=sub["CustomerID"],
                hovertemplate=f"<b>{seg_name}</b><br>Customer #%{{customdata}}<br>Recency: %{{x}} days<br>Spend: £%{{y:,.2f}}<extra></extra>",
            ),
            row=3,
            col=1,
        )

    # 6. ML Model Comparison (Hit-Rate@5 with 95% CIs)
    if metrics_df is not None and len(metrics_df) > 0:
        err_plus = (metrics_df["ci_95_upper_pct"] - metrics_df["hit_rate_pct"]).tolist()
        err_minus = (metrics_df["hit_rate_pct"] - metrics_df["ci_95_lower_pct"]).tolist()
        fig.add_trace(
            go.Bar(
                x=metrics_df["model"].tolist(),
                y=metrics_df["hit_rate_pct"].tolist(),
                error_y={"type": "data", "symmetric": False, "array": err_plus, "arrayminus": err_minus, "color": "#e5e5e5"},
                marker={"color": ["#525252", "#9ca3af", "#60a5fa", "#34d399"][:len(metrics_df)]},
                text=[f"{v:.2f}%" for v in metrics_df["hit_rate_pct"]],
                textposition="outside",
                name="Hit-Rate@5 (%)",
                hovertemplate="<b>%{x}</b><br>Hit-Rate@5: %{y:.2f}%<extra></extra>",
            ),
            row=3,
            col=2,
        )

    fig.update_layout(
        title={
            "text": "EcomIQ Management Intelligence Report (Interactive BI Suite)",
            "x": 0.02,
            "font": {"size": 20, "color": "#f5f5f5"},
        },
        template="plotly_dark",
        paper_bgcolor="#090909",
        plot_bgcolor="#111111",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#d4d4d4", "size": 11},
        height=1150,
        margin={"t": 90, "b": 45, "l": 70, "r": 30},
        legend={"orientation": "h", "yanchor": "bottom", "y": -0.05, "x": 0},
    )
    fig.update_yaxes(title_text="Spend (£)", row=3, col=1, type="log")
    fig.update_xaxes(title_text="Recency (Days)", row=3, col=1)
    fig.update_yaxes(title_text="Hit-Rate@5 (%)", row=3, col=2, range=[0, 92])

    out_html = os.path.join(REPORTS_DIR, "EcomIQ_Management_Report.html")
    fig.write_html(out_html, include_plotlyjs="cdn", full_html=True)
    return out_html


def _styled_table(rows: list, col_widths: list) -> Table:
    """Create a clean formatted ReportLab table."""
    table = Table(rows, colWidths=col_widths)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def build_pdf_report(customers_df, products_df, metrics_df, include_uci_chart: bool = True) -> str:
    """Generate a clean executive PDF report for academic/management review."""
    out_pdf = os.path.join(REPORTS_DIR, "EcomIQ_Executive_Report.pdf")
    doc = SimpleDocTemplate(
        out_pdf,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "EcomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=6,
        textColor=colors.HexColor("#111827"),
    )
    sub_style = ParagraphStyle(
        "EcomSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#4b5563"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "EcomH2",
        parent=styles["Heading2"],
        fontSize=13,
        spaceBefore=12,
        spaceAfter=6,
        textColor=colors.HexColor("#1f2937"),
    )

    elements = []
    elements.append(Paragraph("E-Commerce Intelligence & Decision Support Platform (EcomIQ)", title_style))
    elements.append(Paragraph("Automated Executive & ML Evaluation Report | UCI Online Retail II (2009-2011)", sub_style))

    # 1. KPI Summary Table
    elements.append(Paragraph("1. Historical Platform KPI Summary", h2_style))
    total_cust = len(customers_df)
    total_prod = len(products_df)
    total_rev = customers_df["total_spending"].sum()
    total_orders = int(customers_df["total_orders"].sum())
    avg_aov = customers_df["avg_order_value"].mean()

    kpi_rows = [
        ["Metric", "Value", "Scope"],
        ["Total Historical Customers", f"{total_cust:,}", "Dec 2009 - May 2011"],
        ["Catalog Products (SKUs)", f"{total_prod:,}", "Cleaned historical items"],
        ["Total Historical Orders", f"{total_orders:,}", "Distinct customer invoices"],
        ["Total Historical Revenue", f"GBP {total_rev:,.2f}", "Aggregated customer spend"],
        ["Mean Customer Basket (AOV)", f"GBP {avg_aov:,.2f}", "Average order value per account"],
    ]
    kpi_table = _styled_table(kpi_rows, [2.3 * inch, 1.8 * inch, 2.5 * inch])
    elements.append(kpi_table)
    elements.append(Spacer(1, 10))

    # 2. Customer Segmentation Table
    elements.append(Paragraph("2. Customer RFM Segmentation Breakdown", h2_style))
    seg_grp = (
        customers_df.groupby("segment")
        .agg(
            customers=("CustomerID", "count"),
            revenue=("total_spending", "sum"),
            avg_recency=("recency_days", "mean"),
        )
        .sort_values("revenue", ascending=False)
    )
    seg_rows = [["Segment", "Customers", "Share %", "Total Spend (GBP)", "Avg Recency (Days)"]]
    for seg_name, r in seg_grp.iterrows():
        share = (r["customers"] / total_cust) * 100
        seg_rows.append([
            seg_name,
            f"{int(r['customers']):,}",
            f"{share:.1f}%",
            f"GBP {r['revenue']:,.2f}",
            f"{r['avg_recency']:.1f}",
        ])
    seg_table = _styled_table(seg_rows, [1.8 * inch, 1.0 * inch, 0.9 * inch, 1.6 * inch, 1.3 * inch])
    elements.append(seg_table)
    elements.append(Spacer(1, 10))

    # 3. ML Evaluation Table
    if metrics_df is not None and len(metrics_df) > 0:
        elements.append(Paragraph("3. Recommendation Model Evaluation", h2_style))
        ml_rows = [["Model", "Hits / Test", "Hit-Rate@5", "95% Wilson CI", "Lift vs Popularity"]]
        for _, r in metrics_df.iterrows():
            ml_rows.append([
                str(r["model"]),
                f"{int(r['hits'])} / {int(r['total_customers'])}",
                f"{r['hit_rate_pct']:.2f}%",
                f"[{r['ci_95_lower_pct']:.2f}%, {r['ci_95_upper_pct']:.2f}%]",
                f"{r['improvement_over_level1_pct']:+.2f}%",
            ])
        ml_table = _styled_table(ml_rows, [1.8 * inch, 1.0 * inch, 1.0 * inch, 1.6 * inch, 1.2 * inch])
        elements.append(ml_table)
        elements.append(Spacer(1, 12))

    # 4. Embed Official Evaluation Chart if available (UCI mode only to keep custom PDF lean & accurate)
    chart_path = os.path.join(FIGURES_DIR, "model_comparison_hit_rate.png")
    if include_uci_chart and os.path.exists(chart_path):
        elements.append(Paragraph("4. Model Hit-Rate@5 Visual Benchmark", h2_style))
        elements.append(Image(chart_path, width=6.3 * inch, height=3.3 * inch))

    doc.build(elements)
    return out_pdf


def generate_from_dataframes(customers_df: pd.DataFrame, products_df: pd.DataFrame, overview_data: dict, custom_models: list | None = None):
    """Regenerate interactive Plotly & PDF reports from in-memory uploaded DataFrames."""
    cust_copy = customers_df.copy()
    if "segment" not in cust_copy.columns:
        cust_copy["segment"] = cust_copy.apply(assign_segment, axis=1)
    if custom_models is not None:
        metrics_df = pd.DataFrame(custom_models)
        if len(metrics_df) > 0 and "hit_rate_at_5_pct" in metrics_df.columns:
            metrics_df = metrics_df.rename(columns={"hit_rate_at_5_pct": "hit_rate_pct", "improvement_vs_level1_pct": "improvement_over_level1_pct"})
    else:
        metrics_df = pd.read_csv(os.path.join(OUTPUTS_DIR, "model_evaluation_metrics.csv"))
    html_path = build_plotly_report(cust_copy, products_df, metrics_df, overview_data)
    pdf_path = build_pdf_report(cust_copy, products_df, metrics_df, include_uci_chart=(custom_models is None))
    return html_path, pdf_path


def generate_all():
    """Run both HTML (Plotly) and PDF report generators."""
    print("[Reports] Loading datasets...")
    customers_df, products_df, metrics_df, overview_data = load_report_data()

    html_path = build_plotly_report(customers_df, products_df, metrics_df, overview_data)
    print(f"  [OK] Interactive Plotly report saved: {html_path}")

    pdf_path = build_pdf_report(customers_df, products_df, metrics_df)
    print(f"  [OK] Executive PDF report saved:      {pdf_path}")
    return html_path, pdf_path


if __name__ == "__main__":
    generate_all()
