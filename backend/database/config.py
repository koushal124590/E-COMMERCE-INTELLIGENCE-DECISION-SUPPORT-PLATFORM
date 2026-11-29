"""
Database Connection & Engine Configuration
E-Commerce Intelligence & Decision Support Platform

==============================================================================
STUDENT GUIDE / VIVA CHEAT SHEET:
------------------------------------------------------------------------------
What does this file do?
- Configures how our backend connects to a PostgreSQL relational database.
- Uses SQLAlchemy (Python's most popular Object-Relational Mapping library).

How does Fallback work?
- If PostgreSQL is running on your machine (or in the cloud), SQLAlchemy connects
  and queries the SQL database.
- If PostgreSQL is NOT running, our helper function `check_db_connection()` returns
  False. Our backend automatically uses the fast CSV files in memory instead!
- This ensures your project works everywhere, even on a university lab computer
  without PostgreSQL installed!
==============================================================================
"""

import os
import sys
import time

# Ensure project root is in sys.path so direct execution works without ModuleNotFoundError
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

# Load any custom connection strings from a .env file (if it exists)
load_dotenv()

# Default PostgreSQL Connection String
# Format: postgresql+psycopg2://[username]:[password]@[host]:[port]/[database_name]
DEFAULT_DB_URL = "postgresql+psycopg2://postgres:postgres@localhost:5432/ecommerce_db"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DB_URL)

# Make sure we use psycopg2 driver (handles postgres:// or postgresql://)
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

# Supabase requires SSL; ensure sslmode=require for remote supabase hosts
if "supabase" in DATABASE_URL and "sslmode=" not in DATABASE_URL:
    separator = "&" if "?" in DATABASE_URL else "?"
    DATABASE_URL = f"{DATABASE_URL}{separator}sslmode=require"

# Global variables to reuse connection pool
_engine = None
_SessionLocal = None
_is_connected = None
_last_check_time = 0.0


def get_engine():
    """
    Creates and returns the SQLAlchemy Engine.
    The Engine manages a pool of database connections.
    """
    global _engine
    if _engine is None:
        try:
            is_local = "localhost" in DATABASE_URL or "127.0.0.1" in DATABASE_URL
            timeout = 1 if is_local else 5
            _engine = create_engine(
                DATABASE_URL,
                pool_pre_ping=True,  # Automatically tests connection before using it
                pool_size=10,
                max_overflow=20,
                connect_args={"connect_timeout": timeout} if "postgresql" in DATABASE_URL else {}
            )
        except (SQLAlchemyError, OSError, Exception) as err:  # noqa: BLE001
            print(f"[Database] Notice: Engine could not be initialized ({err}). Using CSV mode.")
            _engine = None
    return _engine


def get_session_factory():
    """
    Returns a session maker. A session is used to make SQL queries.
    """
    global _SessionLocal
    if _SessionLocal is None:
        eng = get_engine()
        if eng is not None:
            _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    return _SessionLocal


def check_db_connection() -> bool:
    """
    Quickly tests if PostgreSQL is alive and accepting queries.
    
    Performance Tip for University Viva:
    - We cache the result for 30 seconds.
    - If the database is offline, caching prevents testing connection on every
      click, keeping the API running at lightning-fast speed!
    """
    global _is_connected, _last_check_time
    now = time.time()

    # Reuse cached connection status if checked within the last 30 seconds
    if _is_connected is not None and (now - _last_check_time) < 30.0:
        return _is_connected

    _last_check_time = now
    try:
        eng = get_engine()
        if eng is None:
            _is_connected = False
            return False

        # Run a simple 'SELECT 1' test query
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        _is_connected = True
        return True
    except (SQLAlchemyError, OSError, Exception):  # noqa: BLE001
        # PostgreSQL is not running or unreachable -> use CSV in-memory fallback
        _is_connected = False
        return False


def get_db():
    """
    FastAPI dependency for endpoints that need direct database access.
    Automatically opens a session and closes it when the request is done.
    """
    session_factory = get_session_factory()
    if session_factory is None:
        yield None
        return

    session = session_factory()
    try:
        yield session
    finally:
        session.close()


if __name__ == "__main__":
    print("=" * 60)
    print("  Database Configuration - Self Test")
    print("=" * 60)
    is_online = check_db_connection()
    print(f"Target Database URL: {DATABASE_URL.split('@')[-1] if '@' in DATABASE_URL else DATABASE_URL}")
    print(f"PostgreSQL Online:   {is_online}")
    if not is_online:
        print("[Notice] PostgreSQL not running. System safely uses CSV fallback mode.")
    print("=" * 60)
