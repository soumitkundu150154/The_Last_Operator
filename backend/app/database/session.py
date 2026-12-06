from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_schema_migrations(target_engine=None) -> None:
    """Safely add Milestone 4/5 columns to pre-existing SQLite tables without dropping data."""
    eng = target_engine or engine
    if not str(eng.url).startswith("sqlite"):
        return

    column_migrations = [
        ("scenarios", "dataset_version", "VARCHAR(32) NOT NULL DEFAULT '1.1.0'"),
        ("scenarios", "split", "VARCHAR(32) NOT NULL DEFAULT 'train'"),
        ("model_evaluations", "submission_source", "VARCHAR(32) NOT NULL DEFAULT 'manual'"),
        ("model_evaluations", "run_id", "VARCHAR(64)"),
    ]

    with eng.begin() as conn:
        for table, column, col_def in column_migrations:
            rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
            existing_cols = {row[1] for row in rows}
            if existing_cols and column not in existing_cols:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
