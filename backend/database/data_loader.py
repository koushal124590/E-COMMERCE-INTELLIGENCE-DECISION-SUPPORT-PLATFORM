"""
Data Loader Module for Backend (Multi-Workspace Ready)
E-Commerce Intelligence & Decision Support Platform

What does this file do?
- Loads the default UCI Online Retail II CSVs and baseline .joblib models once at startup.
- Holds isolated per-business workspaces in memory so uploading Business A vs Business B
  never mixes their datasets, retrained ML models, evaluation metrics, or reports.
"""

import os
import sys

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import joblib
import pandas as pd

BASE_DIR = _PROJECT_ROOT
DATA_DIR = os.path.join(BASE_DIR, "data", "processed")
MODEL_DIR = os.path.join(BASE_DIR, "models", "trained_models")
OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")


class DataLoader:
    """Manages active datasets, per-business ML models, and isolated business workspaces."""

    def __init__(self):
        self.customers_df = None
        self.products_df = None
        self.cp_features_df = None
        self.dt_recommendations_df = None
        self.lr_recommendations_df = None
        self.popularity_recommendations_df = None
        self.top5_popular_df = None
        self.evaluation_metrics_df = None
        self.statistical_tests_df = None

        # Pre-trained default UCI models
        self.dt_model = None
        self.lr_model = None
        self.scaler = None

        # Business workspace & custom-trained model state
        self.workspace_id = "default"
        self.dataset_mode = "default"
        self.dataset_name = "UCI Online Retail II (Default)"
        self.uploaded_at = None
        self.live_snapshots = {}

        # Per-business custom models & evaluation
        self.custom_dt_model = None
        self.custom_lr_model = None
        self.custom_scaler = None
        self.ml_activated = True
        self.active_engine = "decision_tree"
        self.custom_evaluation = None

        # Isolated workspace store: {workspace_id: state_dict}
        self.workspaces: dict[str, dict] = {}
        self.reports_dirty = False
        self.is_loaded = False

    def save_active_workspace(self):
        """Snapshot current workspace pointers into isolated registry (capped for low-RAM hosts)."""
        if self.workspace_id != "default" and self.workspace_id not in self.workspaces:
            custom_keys = [k for k in self.workspaces if k != "default"]
            while len(custom_keys) >= 3:
                oldest = custom_keys.pop(0)
                self.workspaces.pop(oldest, None)
        self.workspaces[self.workspace_id] = {
            "workspace_id": self.workspace_id,
            "dataset_mode": self.dataset_mode,
            "dataset_name": self.dataset_name,
            "uploaded_at": self.uploaded_at,
            "customers_df": self.customers_df,
            "products_df": self.products_df,
            "cp_features_df": self.cp_features_df,
            "dt_recommendations_df": self.dt_recommendations_df,
            "lr_recommendations_df": self.lr_recommendations_df,
            "popularity_recommendations_df": self.popularity_recommendations_df,
            "top5_popular_df": self.top5_popular_df,
            "live_snapshots": self.live_snapshots,
            "custom_dt_model": self.custom_dt_model,
            "custom_lr_model": self.custom_lr_model,
            "custom_scaler": self.custom_scaler,
            "ml_activated": self.ml_activated,
            "active_engine": self.active_engine,
            "custom_evaluation": self.custom_evaluation,
        }

    def activate_workspace(self, workspace_id: str) -> bool:
        """Switch active workspace cleanly without mixing business data."""
        if workspace_id not in self.workspaces:
            return False
        state = self.workspaces[workspace_id]
        for key, val in state.items():
            setattr(self, key, val)
        return True

    def reset_to_default(self):
        """Restore default UCI workspace cleanly."""
        if "default" in self.workspaces:
            self.activate_workspace("default")
            return
        self.workspace_id = "default"
        self.dataset_mode = "default"
        self.dataset_name = "UCI Online Retail II (Default)"
        self.uploaded_at = None
        self.live_snapshots = {}
        self.custom_dt_model = None
        self.custom_lr_model = None
        self.custom_scaler = None
        self.ml_activated = True
        self.active_engine = "decision_tree"
        self.custom_evaluation = None
        self.is_loaded = False
        self.load_all()

    def load_all(self):
        """Load default UCI CSVs and trained ML models into memory once."""
        if self.is_loaded:
            return

        print("[Backend] Loading datasets and machine learning models into memory...")

        cust_file = os.path.join(DATA_DIR, "customer_features.csv")
        if os.path.exists(cust_file):
            self.customers_df = pd.read_csv(cust_file)
            print(f"  [OK] Loaded {len(self.customers_df):,} customer profiles.")

        prod_file = os.path.join(DATA_DIR, "product_features.csv")
        if os.path.exists(prod_file):
            self.products_df = pd.read_csv(prod_file)
            print(f"  [OK] Loaded {len(self.products_df):,} catalog products.")

        cp_file = os.path.join(DATA_DIR, "customer_product_features.csv")
        if os.path.exists(cp_file):
            self.cp_features_df = pd.read_csv(cp_file)

        for attr, fname in [
            ("dt_recommendations_df", "decision_tree_recommendations.csv"),
            ("lr_recommendations_df", "logistic_regression_recommendations.csv"),
            ("popularity_recommendations_df", "popularity_recommendations.csv"),
            ("top5_popular_df", "top5_popular_products.csv"),
        ]:
            fpath = os.path.join(DATA_DIR, fname)
            if os.path.exists(fpath):
                setattr(self, attr, pd.read_csv(fpath))

        metrics_file = os.path.join(OUTPUTS_DIR, "model_evaluation_metrics.csv")
        if os.path.exists(metrics_file):
            self.evaluation_metrics_df = pd.read_csv(metrics_file)

        stats_file = os.path.join(OUTPUTS_DIR, "statistical_tests.csv")
        if os.path.exists(stats_file):
            self.statistical_tests_df = pd.read_csv(stats_file)

        for attr, fname in [
            ("dt_model", "decision_tree.joblib"),
            ("lr_model", "logistic_regression.joblib"),
            ("scaler", "feature_scaler.joblib"),
        ]:
            fpath = os.path.join(MODEL_DIR, fname)
            if os.path.exists(fpath):
                try:
                    setattr(self, attr, joblib.load(fpath))
                except Exception as err:  # noqa: BLE001
                    print(f"  [Warning] Could not load {fname}: {err}")

        self.is_loaded = True
        self.save_active_workspace()
        print("[Backend] All datasets and models ready in memory!\n")


db = DataLoader()

if __name__ == "__main__":
    print("=" * 60)
    print("  Data Loader - Self Test")
    print("=" * 60)
    db.load_all()
    print(f"Workspaces loaded: {list(db.workspaces.keys())}")
    print("=" * 60)
