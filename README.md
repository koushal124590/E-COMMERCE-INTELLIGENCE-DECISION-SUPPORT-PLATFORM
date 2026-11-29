# E-Commerce Intelligence & Decision Support Platform (EcomIQ)

An end-to-end Machine Learning, Analytics, and Decision Support Platform for E-Commerce.
Built with Python, Scikit-Learn, FastAPI, PostgreSQL, and modern browser-native frontend dashboard.

---

## 🎓 Academic / Student Quick Start

### 1. How to Run the Entire Application
Run this single command from the project root:

```bash
python -m uvicorn frontend.app:app --host 127.0.0.1 --port 8000 --reload
```

Once running, open your web browser to:
- **Interactive Dashboard:** [http://127.0.0.1:8000/dashboard/](http://127.0.0.1:8000/dashboard/)
- **API Swagger Documentation:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **API Health Check:** [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

### 2. How to Run Backend Unit Tests
To verify all 12 backend test cases:

```bash
python -m unittest tests/test_backend.py
```

Expected result: `Ran 12 tests in ~3-6s. OK`.

---

## 📊 Project Architecture

```
                          ┌────────────────────────────────┐
                          │   Frontend Web Dashboard       │
                          │ (HTML5 / Vanilla JS / CSS3)    │
                          │   http://127.0.0.1:8000/       │
                          └───────────────┬────────────────┘
                                          │ HTTP GET / REST
                                          ▼
                          ┌────────────────────────────────┐
                          │     FastAPI Application        │
                          │     (backend/main.py)          │
                          └───────────────┬────────────────┘
                                          │
                                          ▼
                          ┌────────────────────────────────┐
                          │       API Routes Layer         │
                          │   (backend/api/routes.py)      │
                          └───────────────┬────────────────┘
                                          │
                  ┌───────────────────────┴───────────────────────┐
                  ▼                                               ▼
     ┌────────────────────────┐                     ┌────────────────────────┐
     │ Recommendation Service │                     │   Analytics Service    │
     │  (Top-5 Recommendations│                     │ (RFM Metrics, KPIs,    │
     │   DT, LR, Cold-Start)  │                     │  Product Search)       │
     └────────────┬───────────┘                     └────────────┬───────────┘
                  │                                               │
                  └───────────────────────┬───────────────────────┘
                                          ▼
                       ┌─────────────────────────────────────┐
                       │      Data & Storage Layer           │
                       │                                     │
                       │  Mode A: Fast In-Memory CSV Loader  │
                       │          (backend/data_loader.py)   │
                       │                                     │
                       │  Mode B: PostgreSQL via SQLAlchemy  │
                       │          (backend/database/)        │
                       └─────────────────────────────────────┘
```

---

## 🏆 Machine Learning Model Results

Our models were evaluated on an unseen test cohort of **781 customers** during the evaluation period (June–December 2011) using the rigorous metric **Hit-Rate@5**:

| Recommendation Engine | Description | Hits (out of 781) | Hit-Rate@5 (%) | 95% Confidence Interval | Improvement vs Popularity |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Decision Tree (ML)** | Personalized Non-Linear Model | **594** | **76.06%** | [73.07%, 79.04%] | **+52.36%** 🚀 |
| **Logistic Regression (ML)** | Personalized Linear Model | **586** | **75.03%** | [72.00%, 78.06%] | **+50.30%** 🚀 |
| **Popularity Baseline** | Top 5 Global Bestsellers | 390 | 49.92% | [46.42%, 53.43%] | Baseline (0.0%) |
| **Random Baseline** | Uniform Random Products | 141 | 18.05% | [15.36%, 20.75%] | -63.84% |

**Key Finding:** Machine learning personalized models achieve a **+52.36% improvement** over standard popularity recommendations, proving the immense business value of customer purchase pattern learning.

---

## 📁 Project Directory Structure

```
.
├── backend/                             # Clean, student-friendly FastAPI Backend
│   ├── main.py                          # Application entry point, CORS, startup logic
│   ├── api/
│   │   └── routes.py                    # 7 REST API endpoints
│   ├── services/
│   │   ├── recommendation_service.py    # Top-5 recommendation engine & cold-start
│   │   └── analytics_service.py         # Business KPIs, RFM segmentation, product search
│   └── database/
│       ├── data_loader.py               # In-memory CSV cache (fast load on startup)
│       ├── config.py                    # PostgreSQL connection with automatic fallback
│       ├── models.py                    # SQLAlchemy database tables (Customer, Product, Recs)
│       └── migrate_to_postgres.py       # 1-click database migration script
├── data/
│   └── processed/                       # Cleaned, feature-engineered datasets
│       ├── customer_features.csv        # RFM metrics for 4,933 customers
│       ├── product_features.csv         # Popularity & velocity for 4,235 products
│       ├── decision_tree_recommendations.csv
│       ├── logistic_regression_recommendations.csv
│       └── top5_popular_products.csv
├── docs/
│   └── SRS.md                           # Software Requirements Specification (IEEE style)
├── frontend/                            # Dashboard web interface
│   ├── app.py                           # Mounts dashboard on FastAPI server
│   ├── static/                          # HTML5, CSS3, JavaScript interface
│   └── pack_dashboard.py                # Bundler for portable offline HTML
├── models/
│   └── trained_models/                  # Saved Scikit-Learn models (.joblib)
├── notebooks/                           # Step-by-Step Educational Jupyter Notebooks
│   ├── DATA_preprocessing.ipynb         # Data cleaning & transactions
│   ├── Part1_Feature_Engineering.ipynb  # Customer, product & interaction metrics
│   ├── Part2_Baseline_Recommendations.ipynb # Random & Popularity baselines
│   ├── Part3_Machine_Learning_Models.ipynb   # Decision Tree & Logistic Regression training
│   ├── Part4_Model_Evaluation.ipynb     # Hit-Rate@5, 95% CIs, and comparison plots
│   └── Part5_Backend_API_Testing.ipynb  # Automated API testing & JSON responses
├── outputs/                             # Evaluation reports, summary tables & charts
├── powerbi/
│   └── reports/POWERBI_GUIDE.md         # Power BI Desktop import & DAX measures guide
├── src/                                 # Modular Python ML & analytics pipeline scripts
├── tests/
│   └── test_backend.py                  # 12 automated unit tests
├── BACKEND_STUDENT_GUIDE.md             # Beginner-friendly code explanation & Viva Q&A
└── README.md                            # This file
```

---

## 🌐 REST API Endpoints Overview

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | API welcome banner and available route links |
| `GET` | `/api/health` | Server health check (returns `status: healthy`) |
| `GET` | `/api/kpis` | Platform business metrics: customers, revenue, orders, AOV |
| `GET` | `/api/recommendations/{cust_id}` | Top-5 recommendations using Decision Tree or Logistic Regression |
| `GET` | `/api/customers/{cust_id}` | Customer RFM metrics and segment (VIP, Loyal, Regular, At-Risk) |
| `GET` | `/api/products/popular` | Top 5 bestselling products |
| `GET` | `/api/products/search` | Search product catalog by description keyword or StockCode |
| `GET` | `/api/models/benchmarks` | Model evaluation metrics and confidence intervals |

---

## 💡 Student, Academic & Viva Documentation
- **[BACKEND_STUDENT_GUIDE.md](file:///c:/projects/Ecommerce%20intellegence%20and%20desicion%20making%20platform/BACKEND_STUDENT_GUIDE.md)** — Beginner-friendly backend code walkthrough & Viva Q&A
- **[docs/SRS.md](file:///c:/projects/Ecommerce%20intellegence%20and%20desicion%20making%20platform/docs/SRS.md)** — Formal Software Requirements Specification (SRS)
- **[powerbi/reports/POWERBI_GUIDE.md](file:///c:/projects/Ecommerce%20intellegence%20and%20desicion%20making%20platform/powerbi/reports/POWERBI_GUIDE.md)** — Step-by-step Power BI Desktop & DAX setup guide
