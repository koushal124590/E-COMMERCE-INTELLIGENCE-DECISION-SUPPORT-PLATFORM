"""
Backend & Full-Stack API Integration Tests
E-Commerce Intelligence & Decision Support Platform
"""

import io
import os
import sys
import unittest

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi.testclient import TestClient

from backend.database.data_loader import db
from frontend.app import app


class TestBackendAPI(unittest.TestCase):
    """Comprehensive test suite for FastAPI endpoints, workspaces, retraining & edge cases."""

    @classmethod
    def setUpClass(cls):
        db.load_all()
        cls.client = TestClient(app)

    def test_01_root(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("message", data)
        self.assertIn("interactive_docs", data)

    def test_02_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")

    def test_03_kpis(self):
        response = self.client.get("/api/kpis")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreater(data["total_customers"], 0)
        self.assertGreater(data["total_revenue_gbp"], 0)

    def test_04_recommendations_decision_tree(self):
        response = self.client.get("/api/recommendations/16128?model=decision_tree")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["customer_id"], 16128)
        self.assertEqual(len(data["recommendations"]), 5)
        self.assertIn("Decision Tree", data["model_used"])

    def test_05_recommendations_logistic_regression(self):
        response = self.client.get("/api/recommendations/16128?model=logistic_regression")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["customer_id"], 16128)
        self.assertEqual(len(data["recommendations"]), 5)
        self.assertIn("Logistic Regression", data["model_used"])

    def test_06_recommendations_fallback(self):
        response = self.client.get("/api/recommendations/999999?model=decision_tree")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["recommendations"]), 5)
        self.assertTrue(data["is_cold_start_fallback"])
        self.assertIn("Popularity", data["model_used"])

    def test_07_customer_profile(self):
        response = self.client.get("/api/customers/12347")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["customer_id"], 12347)
        self.assertIn("total_spending_gbp", data)
        self.assertIn("segment", data)

    def test_08_customer_not_found(self):
        response = self.client.get("/api/customers/9999999")
        self.assertEqual(response.status_code, 404)

    def test_09_popular_products(self):
        response = self.client.get("/api/products/popular")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["products"]), 5)

    def test_10_search_products(self):
        response = self.client.get("/api/products/search?query=HEART&limit=3")
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(response.json()["results"]), 3)

    def test_11_model_benchmarks(self):
        response = self.client.get("/api/models/benchmarks")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["models"]), 4)
        self.assertIn("statistical_tests", data)
        self.assertGreater(len(data["statistical_tests"]), 0)

    def test_12_dashboard_mount(self):
        response = self.client.get("/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("EcomIQ", response.text)
        self.assertIn("workspace.css", response.text)
        self.assertIn("app.js", response.text)

    def test_13_management_reports(self):
        html_resp = self.client.get("/reports/EcomIQ_Management_Report.html")
        self.assertEqual(html_resp.status_code, 200)
        self.assertIn("EcomIQ Management Intelligence Report", html_resp.text)

        pdf_resp = self.client.get("/reports/EcomIQ_Executive_Report.pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF"))

    def test_14_retrain_evaluate_excel_and_workspaces(self):
        """Test custom CSV retraining/evaluation, Excel .xlsx upload, and workspace isolation."""
        sample_path = os.path.join(BASE_DIR, "data", "sample_test_store.csv")
        try:
            with open(sample_path, "rb") as f:
                up_resp = self.client.post(
                    "/api/dataset/upload",
                    data={"business_name": "Business Alpha"},
                    files={"file": ("sample_test_store.csv", f.read(), "text/csv")},
                )
            self.assertEqual(up_resp.status_code, 200)
            up_data = up_resp.json()
            self.assertEqual(up_data["workspace_id"], "business_alpha")
            self.assertTrue(up_data["evaluation"]["retrained"])
            self.assertEqual(len(up_data["evaluation"]["models"]), 3)

            bench_resp = self.client.get("/api/models/benchmarks")
            self.assertEqual(bench_resp.status_code, 200)
            b_data = bench_resp.json()
            self.assertEqual(b_data["workspace_id"], "business_alpha")
            self.assertIn("precision_at_5_pct", b_data["models"][0])

            # Upload an Excel .xlsx dataset as Business Beta
            df_beta = pd.DataFrame([
                {"InvoiceNo": "B1", "StockCode": "BETA-1", "Description": "COFFEE BEANS", "Quantity": 2, "InvoiceDate": "2026-03-01", "UnitPrice": 15.0, "CustomerID": 88001, "Country": "France"},
                {"InvoiceNo": "B2", "StockCode": "BETA-2", "Description": "ESPRESSO POT", "Quantity": 1, "InvoiceDate": "2026-03-05", "UnitPrice": 45.0, "CustomerID": 88002, "Country": "France"},
            ])
            xlsx_buf = io.BytesIO()
            df_beta.to_excel(xlsx_buf, index=False, engine="openpyxl")
            xlsx_resp = self.client.post(
                "/api/dataset/upload",
                data={"business_name": "Business Beta"},
                files={"file": ("beta.xlsx", xlsx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
            self.assertEqual(xlsx_resp.status_code, 200)
            self.assertEqual(xlsx_resp.json()["workspace_id"], "business_beta")
            self.assertEqual(xlsx_resp.json()["total_customers"], 2)

            # Switch back to Business Alpha and confirm isolated data
            sw_resp = self.client.post("/api/workspaces/select/business_alpha")
            self.assertEqual(sw_resp.status_code, 200)
            self.assertEqual(self.client.get("/api/kpis").json()["total_customers"], 25)
        finally:
            reset_resp = self.client.post("/api/dataset/reset")
            self.assertEqual(reset_resp.status_code, 200)
            self.assertEqual(reset_resp.json()["dataset_mode"], "default")

    def test_15_small_dataset_fallback_and_deduplication(self):
        """Test duplicate removal and safe Popularity fallback on a small dataset."""
        small_csv = (
            "InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n"
            "INV1,S1,ITEM ONE,2,2026-01-05,10.0,60001,United Kingdom\n"
            "INV1,S1,ITEM ONE,2,2026-01-05,10.0,60001,United Kingdom\n"
            "INV2,S2,ITEM TWO,1,2026-01-06,20.0,60002,Germany\n"
        )
        try:
            resp = self.client.post(
                "/api/dataset/upload",
                files={"file": ("tiny_dups.csv", small_csv.encode("utf-8"), "text/csv")},
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["duplicates_removed"], 1)
            self.assertFalse(data["ml_activated"])
            self.assertEqual(data["active_engine"], "popularity")

            rec = self.client.get("/api/recommendations/60001?model=decision_tree").json()
            self.assertIn("Popularity", rec["model_used"])
        finally:
            self.client.post("/api/dataset/reset")

    def test_16_invalid_upload_edge_cases(self):
        """Test empty file, invalid extension, missing columns, and zero valid transactions."""
        # Empty file
        r_empty = self.client.post("/api/dataset/upload", files={"file": ("empty.csv", b"", "text/csv")})
        self.assertEqual(r_empty.status_code, 400)

        # Invalid extension
        r_ext = self.client.post("/api/dataset/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
        self.assertEqual(r_ext.status_code, 400)

        # Missing required columns
        r_cols = self.client.post("/api/dataset/upload", files={"file": ("bad.csv", b"col1,col2\n1,2\n", "text/csv")})
        self.assertEqual(r_cols.status_code, 400)

        # All cancellations / zero valid purchases
        only_cancels = (
            "InvoiceNo,StockCode,Quantity,InvoiceDate,UnitPrice,CustomerID\n"
            "C100,SKU1,-2,2026-01-01,10.0,123\n"
        )
        r_none = self.client.post("/api/dataset/upload", files={"file": ("cancels.csv", only_cancels.encode("utf-8"), "text/csv")})
        self.assertEqual(r_none.status_code, 400)

    def test_17_spaced_aliases_latin1_and_alphanumeric_ids(self):
        """Test spaced headers, semicolon + latin1 CSV encoding, and alphanumeric customer IDs."""
        tricky_csv = (
            "Invoice No;Stock Code;Product Name;Quantity;Invoice Date;Unit Price;Customer ID;Country\n"
            "INV-1;SKU-A;Café Mug £5;2;2026-01-10;5.50;CUST-101;France\n"
            "INV-2;SKU-B;Espresso Spoon;3;2026-02-12;3.25;CUST-102;Germany\n"
        )
        try:
            resp = self.client.post(
                "/api/dataset/upload",
                data={"business_name": "Euro Cafe"},
                files={"file": ("euro.csv", tricky_csv.encode("latin1"), "text/csv")},
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["workspace_id"], "euro_cafe")
            self.assertEqual(data["total_customers"], 2)
            self.assertEqual(data["total_products"], 2)
        finally:
            self.client.post("/api/dataset/reset")


if __name__ == "__main__":
    unittest.main()
