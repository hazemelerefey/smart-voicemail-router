"""Database engine and session management (PostgreSQL in production, SQLite WAL fallback)."""

from __future__ import annotations

import logging
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

logger = logging.getLogger("svr_platform.database")


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str) -> Engine:
    connect_args: dict = {}
    if database_url.startswith("sqlite"):
        if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
            db_file = Path(database_url.replace("sqlite:///", "", 1))
            db_file.parent.mkdir(parents=True, exist_ok=True)
        connect_args = {"check_same_thread": False, "timeout": 30}
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )
    if database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_conn, _connection_record) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.close()

    return engine


class DatabaseManager:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.engine = build_engine(database_url)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)
        inspector = inspect(self.engine)
        is_sqlite = self.database_url.startswith("sqlite")
        dt_type = "DATETIME" if is_sqlite else "TIMESTAMP WITH TIME ZONE"

        table_migrations: dict[str, tuple[tuple[str, str], ...]] = {
            "users": (("department_id", "VARCHAR(36)"),),
            "agents": (
                ("department_id", "VARCHAR(36)"),
                ("employee_code", "VARCHAR(24)"),
                ("email", "VARCHAR(255)"),
                ("job_title", "VARCHAR(120) NOT NULL DEFAULT 'Telecom Care Specialist'"),
                ("shift", "VARCHAR(32) NOT NULL DEFAULT 'morning'"),
                ("experience_level", "VARCHAR(32) NOT NULL DEFAULT 'mid'"),
                ("tech_skills", "JSON NOT NULL DEFAULT '[]'"),
                ("soft_skills", "JSON NOT NULL DEFAULT '[]'"),
                ("languages", "JSON NOT NULL DEFAULT '[]'"),
            ),
            "tickets": (
                ("transcript_verification_json", "JSON"),
                ("callback_attempts_count", "INTEGER NOT NULL DEFAULT 0"),
                ("last_call_id", "VARCHAR(36)"),
                ("resolved_at", dt_type),
                ("department_id", "VARCHAR(36)"),
                ("sla_target_minutes", "INTEGER"),
                ("sla_started_at", dt_type),
                ("sla_due_at", dt_type),
                ("first_callback_at", dt_type),
                ("response_time_seconds", "INTEGER"),
                ("sla_delay_seconds", "INTEGER"),
            ),
            "agent_chat_sessions": (
                ("is_activated", "BOOLEAN NOT NULL DEFAULT TRUE" if not is_sqlite else "INTEGER NOT NULL DEFAULT 1"),
                ("agent_persona", "VARCHAR(40) NOT NULL DEFAULT 'specialist'"),
            ),
        }

        with self.engine.begin() as conn:
            for tbl, col_specs in table_migrations.items():
                if not inspector.has_table(tbl):
                    continue
                existing_cols = {col["name"] for col in inspector.get_columns(tbl)}
                for col_name, col_ddl in col_specs:
                    if col_name not in existing_cols:
                        conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN {col_name} {col_ddl}"))
            if inspector.has_table("tickets"):
                conn.execute(
                    text("CREATE INDEX IF NOT EXISTS ix_tickets_dept_status_created ON tickets (department_id, status, created_at)")
                )
                conn.execute(
                    text("CREATE INDEX IF NOT EXISTS ix_tickets_agent_created ON tickets (assigned_agent_id, created_at)")
                )

        if not self.database_url.startswith("sqlite"):
            try:
                with self.engine.begin() as conn:
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                    if inspector.has_table("agent_solution_memory"):
                        sol_cols = {c["name"] for c in inspector.get_columns("agent_solution_memory")}
                        if "embedding_vec" not in sol_cols:
                            conn.execute(
                                text("ALTER TABLE agent_solution_memory ADD COLUMN embedding_vec vector(1024)")
                            )
                        conn.execute(
                            text(
                                "CREATE INDEX IF NOT EXISTS ix_solution_mem_hnsw "
                                "ON agent_solution_memory USING hnsw (embedding_vec vector_cosine_ops)"
                            )
                        )
            except Exception as exc:
                logger.warning("pgvector extension setup skipped (JSON/NumPy fallback active): %s", exc)

    def session(self) -> Generator[Session, None, None]:
        db = self.session_factory()
        try:
            yield db
        finally:
            db.close()
