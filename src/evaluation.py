"""
Model Evaluation & Comparison Script (Beginner-Friendly)
E-Commerce Intelligence & Decision Support Platform

What this file does:
1. Aligns all 4 models on the exact same 781 test customers.
2. Computes Hit-Rate@5, 95% Wilson confidence intervals, and % improvement over Popularity.
3. Runs paired statistical tests (McNemar's test + Paired Bootstrap 95% CI) on customer hits.
4. Generates 3 comparison charts and saves summary reports in outputs/.
"""

import math
import os
import tempfile

import numpy as np
import pandas as pd
from scipy.stats import binomtest

os.environ["MPLCONFIGDIR"] = tempfile.gettempdir()
import matplotlib.pyplot as plt
import seaborn as sns

PROCESSED_DIR = os.path.join("data", "processed")
OUTPUT_DIR = "outputs"
FIGURES_DIR = os.path.join(OUTPUT_DIR, "figures")
Z_SCORE_95 = 1.95996


def compute_wilson_ci(hits: int, total: int, z: float = Z_SCORE_95):
    """Calculate Hit-Rate and 95% Wilson score confidence interval."""
    if total == 0:
        return 0.0, 0.0, 0.0
    p = hits / total
    denom = 1 + (z ** 2) / total
    center = (p + (z ** 2) / (2 * total)) / denom
    margin = (z / denom) * math.sqrt((p * (1 - p) / total) + ((z ** 2) / (4 * (total ** 2))))
    return p, max(0.0, center - margin), min(1.0, center + margin)


def load_aligned_customer_hits() -> tuple[dict[str, pd.Series], pd.DataFrame]:
    """Load all 4 recommendation CSVs aligned on the exact same 781 test customers."""
    df_lr = pd.read_csv(os.path.join(PROCESSED_DIR, "logistic_regression_recommendations.csv"))
    df_dt = pd.read_csv(os.path.join(PROCESSED_DIR, "decision_tree_recommendations.csv"))
    test_customers = sorted(df_lr["CustomerID"].unique())

    df_rand = pd.read_csv(os.path.join(PROCESSED_DIR, "random_recommendations.csv"))
    df_pop = pd.read_csv(os.path.join(PROCESSED_DIR, "popularity_recommendations.csv"))

    models = {
        "Level 0 - Random": df_rand[df_rand["CustomerID"].isin(test_customers)],
        "Level 1 - Popularity": df_pop[df_pop["CustomerID"].isin(test_customers)],
        "Logistic Regression": df_lr,
        "Decision Tree": df_dt,
    }

    hits_by_model = {}
    rows = []
    for name, df in models.items():
        cust_hits = df.groupby("CustomerID")["was_hit"].max().reindex(test_customers, fill_value=0)
        hits_by_model[name] = cust_hits
        hits, total = int(cust_hits.sum()), len(cust_hits)
        hr, low, high = compute_wilson_ci(hits, total)
        se = math.sqrt((hr * (1 - hr)) / total) if total > 0 else 0.0
        rows.append({
            "model": name,
            "hits": hits,
            "total_customers": total,
            "hit_rate_at_5": hr,
            "hit_rate_pct": round(hr * 100, 2),
            "standard_error": round(se, 4),
            "ci_95_lower_pct": round(low * 100, 2),
            "ci_95_upper_pct": round(high * 100, 2),
            "ci_margin_pct": round((high - hr) * 100, 2),
        })

    results = pd.DataFrame(rows)
    pop_hr = results.loc[results["model"] == "Level 1 - Popularity", "hit_rate_at_5"].iloc[0]

    imps, statuses = [], []
    for _, r in results.iterrows():
        if r["model"] == "Level 1 - Popularity":
            imps.append(0.0)
            statuses.append("Reference Baseline (Level 1)")
        else:
            imp = round(((r["hit_rate_at_5"] - pop_hr) / pop_hr) * 100, 2)
            imps.append(imp)
            statuses.append(f"+{imp:.2f}% improvement over Level 1" if imp > 0 else f"{imp:.2f}% below Level 1")

    results["improvement_over_level1_pct"] = imps
    results["status"] = statuses
    return hits_by_model, results


def run_paired_statistical_tests(hits_by_model: dict[str, pd.Series], n_boot: int = 2000) -> pd.DataFrame:
    """
    Run McNemar's exact binomial test and Paired Bootstrap 95% CI on matched
    customer hit indicators (N = 781).
    """
    comparisons = [
        ("Decision Tree", "Level 1 - Popularity"),
        ("Logistic Regression", "Level 1 - Popularity"),
        ("Decision Tree", "Logistic Regression"),
    ]
    rng = np.random.default_rng(42)
    test_rows = []

    for model_a, model_b in comparisons:
        a = hits_by_model[model_a].to_numpy(dtype=int)
        b = hits_by_model[model_b].to_numpy(dtype=int)

        # Discordant customer pairs: n10 (A hit, B miss) and n01 (A miss, B hit)
        n10 = int(np.sum((a == 1) & (b == 0)))
        n01 = int(np.sum((a == 0) & (b == 1)))
        discordant = n10 + n01

        if discordant > 0:
            p_val = float(binomtest(min(n10, n01), n=discordant, p=0.5).pvalue)
            chi2_cc = ((abs(n10 - n01) - 1) ** 2) / discordant if abs(n10 - n01) >= 1 else 0.0
        else:
            p_val, chi2_cc = 1.0, 0.0

        # Paired bootstrap 95% CI for Hit-Rate@5 difference (percentage points)
        diffs = (a - b) * 100.0
        mean_diff = float(np.mean(diffs))
        idx = rng.integers(0, len(diffs), size=(n_boot, len(diffs)))
        boot_means = diffs[idx].mean(axis=1)
        ci_low, ci_high = np.percentile(boot_means, [2.5, 97.5])

        test_rows.append({
            "comparison": f"{model_a} vs {model_b}",
            "n_customers": len(a),
            "only_model_a_hits": n10,
            "only_model_b_hits": n01,
            "diff_hit_rate_pp": round(mean_diff, 2),
            "paired_bootstrap_95_ci_low_pp": round(float(ci_low), 2),
            "paired_bootstrap_95_ci_high_pp": round(float(ci_high), 2),
            "mcnemar_chi2_cc": round(float(chi2_cc), 4),
            "mcnemar_exact_p_value": p_val,
            "significant_at_0_05": bool(p_val < 0.05),
        })

    return pd.DataFrame(test_rows)


def create_charts(results: pd.DataFrame):
    """Save the 3 evaluation figures in outputs/figures/."""
    print("[2/3] Generating comparison charts...")
    os.makedirs(FIGURES_DIR, exist_ok=True)
    sns.set_theme(style="whitegrid", font_scale=1.05)
    colors = ["#95a5a6", "#3498db", "#2ecc71", "#e67e22"]

    _, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(results["model"], results["hit_rate_pct"], yerr=results["ci_margin_pct"], capsize=6, color=colors, edgecolor="#2c3e50")
    ax.set_title("Hit-Rate@5 Comparison (N=781 Test Customers)", fontsize=14, weight="bold")
    ax.set_ylabel("Hit-Rate@5 (%)")
    ax.set_ylim(0, 100)
    for bar, rate, margin in zip(bars, results["hit_rate_pct"], results["ci_margin_pct"], strict=False):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + margin + 2, f"{rate:.1f}%\n[±{margin:.1f}%]", ha="center", weight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, "model_comparison_hit_rate.png"), dpi=300)
    plt.close()

    _, ax = plt.subplots(figsize=(9, 5))
    sub = results[results["model"] != "Level 1 - Popularity"]
    bar_colors = ["#e74c3c" if v < 0 else "#27ae60" for v in sub["improvement_over_level1_pct"]]
    ax.barh(sub["model"], sub["improvement_over_level1_pct"], color=bar_colors, edgecolor="#2c3e50")
    ax.axvline(0, color="black", linewidth=1.2)
    ax.set_title("Relative Improvement vs. Level 1 Popularity Baseline", fontsize=14, weight="bold")
    ax.set_xlabel("Improvement (%)")
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, "improvement_over_popularity.png"), dpi=300)
    plt.close()

    _, ax = plt.subplots(figsize=(10, 5))
    y_pos = np.arange(len(results))[::-1]
    for i, y in enumerate(y_pos):
        low, high, rate = results.loc[i, "ci_95_lower_pct"], results.loc[i, "ci_95_upper_pct"], results.loc[i, "hit_rate_pct"]
        ax.plot([low, high], [y, y], color=colors[i], linewidth=3)
        ax.plot(rate, y, "o", color=colors[i], markersize=8, markeredgecolor="black")
        ax.text(high + 1.2, y, f"{rate:.1f}% [{low:.1f}%, {high:.1f}%]", va="center", weight="bold")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(results["model"])
    ax.set_xlim(10, 95)
    ax.set_title("95% Confidence Intervals for Hit-Rate@5", fontsize=14, weight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, "confidence_intervals.png"), dpi=300)
    plt.close()


def save_outputs(results: pd.DataFrame, stats_df: pd.DataFrame):
    """Save CSV, Markdown, statistical tests, and text summary reports in outputs/."""
    print("[3/3] Saving evaluation outputs & statistical tests...")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    results.to_csv(os.path.join(OUTPUT_DIR, "model_evaluation_metrics.csv"), index=False)
    stats_df.to_csv(os.path.join(OUTPUT_DIR, "statistical_tests.csv"), index=False)

    with open(os.path.join(OUTPUT_DIR, "model_comparison_table.md"), "w", encoding="utf-8") as f:
        f.write("# Model Evaluation & Performance Comparison Table\n\n")
        f.write(results.to_markdown(index=False) + "\n\n")
        f.write("## Paired Statistical Tests (McNemar & Paired Bootstrap)\n\n")
        f.write(stats_df.to_markdown(index=False) + "\n")

    with open(os.path.join(OUTPUT_DIR, "evaluation_summary.txt"), "w", encoding="utf-8") as f:
        f.write("E-COMMERCE INTELLIGENCE PLATFORM - MODEL EVALUATION SUMMARY\n")
        f.write("Evaluated Cohort: 781 Test Customers (June - December 2011)\n\n")
        f.write(results.to_string(index=False) + "\n\n")
        f.write("PAIRED STATISTICAL TESTS (McNemar's Exact Binomial + 2,000-Sample Paired Bootstrap 95% CI):\n")
        f.write(stats_df.to_string(index=False) + "\n")
    print("  [OK] Evaluation metrics, statistical tests, and charts saved.")


def run_evaluation_pipeline():
    print("[1/3] Evaluating all 4 models & paired statistical tests on 781 test customers...")
    hits_by_model, results = load_aligned_customer_hits()
    stats_df = run_paired_statistical_tests(hits_by_model)
    create_charts(results)
    save_outputs(results, stats_df)
    print("\n--- Hit-Rate@5 Summary ---")
    print(results[["model", "hits", "hit_rate_pct", "improvement_over_level1_pct"]].to_string(index=False))
    print("\n--- Paired Statistical Tests ---")
    print(stats_df[["comparison", "diff_hit_rate_pp", "paired_bootstrap_95_ci_low_pp", "paired_bootstrap_95_ci_high_pp", "mcnemar_exact_p_value", "significant_at_0_05"]].to_string(index=False))
    return results, stats_df


if __name__ == "__main__":
    run_evaluation_pipeline()
