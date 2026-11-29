# Model Evaluation & Performance Comparison Table

| model                |   hits |   total_customers |   hit_rate_at_5 |   hit_rate_pct |   standard_error |   ci_95_lower_pct |   ci_95_upper_pct |   ci_margin_pct |   improvement_over_level1_pct | status                           |
|:---------------------|-------:|------------------:|----------------:|---------------:|-----------------:|------------------:|------------------:|----------------:|------------------------------:|:---------------------------------|
| Level 0 - Random     |    146 |               781 |        0.18694  |          18.69 |           0.014  |             16.12 |             21.58 |            2.89 |                        -60.86 | -60.86% below Level 1            |
| Level 1 - Popularity |    373 |               781 |        0.477593 |          47.76 |           0.0179 |             44.28 |             51.26 |            3.51 |                          0    | Reference Baseline (Level 1)     |
| Logistic Regression  |    586 |               781 |        0.75032  |          75.03 |           0.0155 |             71.88 |             77.94 |            2.91 |                         57.1  | +57.10% improvement over Level 1 |
| Decision Tree        |    594 |               781 |        0.760563 |          76.06 |           0.0153 |             72.94 |             78.92 |            2.86 |                         59.25 | +59.25% improvement over Level 1 |

## Paired Statistical Tests (McNemar & Paired Bootstrap)

| comparison                                  |   n_customers |   only_model_a_hits |   only_model_b_hits |   diff_hit_rate_pp |   paired_bootstrap_95_ci_low_pp |   paired_bootstrap_95_ci_high_pp |   mcnemar_chi2_cc |   mcnemar_exact_p_value | significant_at_0_05   |
|:--------------------------------------------|--------------:|--------------------:|--------------------:|-------------------:|--------------------------------:|---------------------------------:|------------------:|------------------------:|:----------------------|
| Decision Tree vs Level 1 - Popularity       |           781 |                 262 |                  41 |              28.3  |                           24.2  |                            31.89 |          159.736  |             1.39753e-40 | True                  |
| Logistic Regression vs Level 1 - Popularity |           781 |                 247 |                  34 |              27.27 |                           23.69 |                            30.99 |          159.943  |             4.54378e-41 | True                  |
| Decision Tree vs Logistic Regression        |           781 |                  50 |                  42 |               1.02 |                           -1.54 |                             3.46 |            0.5326 |             0.465707    | False                 |
