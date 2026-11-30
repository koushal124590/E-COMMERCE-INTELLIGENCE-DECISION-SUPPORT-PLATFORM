"""
FastAPI Backend Application Entrypoint
E-Commerce Intelligence & Decision Support Platform (EcomIQ)

==============================================================================
STUDENT GUIDE / VIVA CHEAT SHEET:
------------------------------------------------------------------------------
What is this file?
- This is the "main front door" of our web backend.
- It creates the FastAPI web application, sets up CORS (so web browsers can
  talk to it), loads our data into memory on startup, and registers all the
  API endpoints (URLs) defined in `backend/api/routes.py`.

How do you run it?
- Command: uvicorn backend.main:app --reload --port 8000
- Then open your browser to: http://127.0.0.1:8000/docs
- FastAPI will automatically show an interactive Swagger page where you can
  click and test every endpoint with real data!
==============================================================================
"""

import os
import sys
from contextlib import asynccontextmanager

# Clamp BLAS/OpenMP thread pools before NumPy/Scikit-Learn import to prevent
# multi-core thread arena OOM spikes on 512 MB containers (e.g., Render Free Tier).
for _env_key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_env_key, "1")

# -----------------------------------------------------------------------------
# STEP 1: Add Project Root to Python Path
# -----------------------------------------------------------------------------
# This ensures Python can find 'backend', 'data', and other folders
# no matter which folder you run the command from.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import router as api_router

# Import our custom modules
from backend.database.data_loader import db


# -----------------------------------------------------------------------------
# STEP 2: Server Lifespan (Startup & Shutdown)
# -----------------------------------------------------------------------------
# When the server starts up, we want to load our CSV files and machine learning
# models into memory ONCE so that all future API requests are super fast.
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs automatically when the FastAPI server starts and stops.
    """
    print("\n" + "=" * 60)
    print("  Starting E-Commerce Intelligence API Server...")
    print("=" * 60)
    
    # Load all datasets and ML models into memory
    db.load_all()
    
    print("\n[SUCCESS] Server is ready!")
    print("Interactive Documentation: http://127.0.0.1:8000/docs")
    print("Health Check Endpoint:     http://127.0.0.1:8000/api/health")
    print("=" * 60 + "\n")
    
    yield  # The server is now running and serving user requests
    
    # This runs when you press CTRL+C to stop the server
    print("\n[INFO] Server shutting down safely. Goodbye!")


# -----------------------------------------------------------------------------
# STEP 3: Create FastAPI App
# -----------------------------------------------------------------------------
app = FastAPI(
    title="E-Commerce Intelligence & Decision Support API",
    description="""
    ## University Student / Academic Project API
    A beginner-friendly REST API for E-Commerce analytics and product recommendations.
    
    ### Key Features:
    * **Top-5 Recommendations:** Machine Learning models (Decision Tree & Logistic Regression).
    * **Customer Analytics:** RFM (Recency, Frequency, Monetary) segmentation.
    * **Product Catalog:** Bestsellers, inventory velocity, and search.
    * **Model Evaluation:** Hit-Rate@5 benchmarks comparing ML models against popularity.
    """,
    version="1.0.0",
    lifespan=lifespan
)


# -----------------------------------------------------------------------------
# STEP 4: Configure CORS (Cross-Origin Resource Sharing)
# -----------------------------------------------------------------------------
# Why do we need CORS?
# Browsers block web pages from fetching data from a different port/domain by default.
# Allowing CORS lets our HTML frontend dashboard (e.g. at /dashboard/) talk to our API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        # Allow requests from any origin
    allow_credentials=True,
    allow_methods=["*"],        # Allow all HTTP methods (GET, POST, etc.)
    allow_headers=["*"],        # Allow all HTTP headers
)


# -----------------------------------------------------------------------------
# STEP 5: Register API Endpoints
# -----------------------------------------------------------------------------
# All endpoints in 'routes.py' will be prefixed with '/api'
# Example: /health becomes /api/health
app.include_router(api_router, prefix="/api")


# -----------------------------------------------------------------------------
# STEP 6: Root Welcome Route
# -----------------------------------------------------------------------------
@app.get("/", tags=["Root"])
def root():
    """
    Root endpoint. When someone visits http://127.0.0.1:8000/
    this provides a friendly welcome message with direct links.
    """
    return {
        "message": "Welcome to the E-Commerce Intelligence & Decision Support API!",
        "status": "online",
        "interactive_docs": "http://localhost:8000/docs",
        "health_check": "http://localhost:8000/api/health",
        "sample_endpoints": {
            "platform_kpis": "/api/kpis",
            "customer_recommendations": "/api/recommendations/16128?model=decision_tree",
            "customer_profile": "/api/customers/12347",
            "popular_products": "/api/products/popular",
            "model_benchmarks": "/api/models/benchmarks"
        }
    }


# -----------------------------------------------------------------------------
# STEP 7: Run directly with Python (Optional)
# -----------------------------------------------------------------------------
# You can run this file directly by typing: python backend/main.py
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
