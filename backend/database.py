import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, URL, text, inspect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker, declarative_base

# Load variables from .env
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost").strip()
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root").strip()
DB_PASSWORD = os.getenv("DB_PASSWORD", "").strip()
DB_NAME = os.getenv("DB_NAME", "insurance_fraud").strip()


def _build_mysql_url():
    return URL.create(
        drivername="mysql+pymysql",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
    )


def _create_engine_with_fallback():
    mysql_url = _build_mysql_url()
    mysql_engine = create_engine(mysql_url, pool_pre_ping=True)

    try:
        with mysql_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return mysql_engine
    except SQLAlchemyError:
        sqlite_url = f"sqlite:///./{DB_NAME}.db"
        return create_engine(sqlite_url, connect_args={"check_same_thread": False})


# Create SQLAlchemy engine. Prefer MySQL when configured and reachable, but fall
# back to SQLite to keep local development and terminal startup working without a
# running MySQL server.
engine = _create_engine_with_fallback()

def ensure_schema():
    """Add fields introduced after the original local database was created."""
    inspector = inspect(engine)
    additions = {
        "users": {
            "email": "VARCHAR(255)",
            "role": "VARCHAR(30) NOT NULL DEFAULT 'user'",
        },
        "claims": {
            "user_id": "INTEGER",
            "status": "VARCHAR(30) NOT NULL DEFAULT 'PENDING'",
            "rejection_reason": "VARCHAR(5000)",
            "reviewed_at": "DATETIME",
            "reviewed_by": "INTEGER",
            "document_path": "VARCHAR(500)",
        },
    }
    for table, columns in additions.items():
        existing = {column["name"] for column in inspector.get_columns(table)}
        for name, definition in columns.items():
            if name not in existing:
                with engine.begin() as connection:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {definition}"))

# Create database sessions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for our models
Base = declarative_base()


# FastAPI database dependency
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
