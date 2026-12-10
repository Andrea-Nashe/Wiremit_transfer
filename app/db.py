# app/db.py
import os
import psycopg2
from psycopg2.extras import RealDictCursor


def get_connection():
    """Create a new PostgreSQL connection from environment variables."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "wiremit"),
        user=os.getenv("DB_USER", "wiremit_user"),
        password=os.getenv("DB_PASSWORD", "wiremit_pass"),
        cursor_factory=RealDictCursor,
    )


def get_db():
    """FastAPI dependency that yields a DB connection and closes it after the request."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()