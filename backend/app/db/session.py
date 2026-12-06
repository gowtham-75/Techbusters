"""Engine/session factory and idempotent initialization."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base


def create_db_engine(database_url: str) -> Engine:
    kwargs: dict = {"future": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
        else:
            path = database_url.split("sqlite:///", 1)[-1]
            Path(path).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(database_url, **kwargs)

    if database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - driver hook
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def init_db(engine: Engine) -> None:
    """Create tables if missing. Safe to call repeatedly (see README for the Alembic path)."""
    Base.metadata.create_all(engine)
    if engine.dialect.name == "sqlite":
        _migrate_forward_approval_index(engine)


def _migrate_forward_approval_index(engine: Engine) -> None:
    """Allow one approval to atomically create one outbox row per recipient."""
    with engine.begin() as conn:
        indexes = conn.exec_driver_sql("PRAGMA index_list('simulated_forwards')").mappings().all()
        for index in indexes:
            if not index["unique"]:
                continue
            columns = conn.exec_driver_sql(
                f"PRAGMA index_info('{index['name']}')"
            ).mappings().all()
            if [column["name"] for column in columns] != ["approval_id"]:
                continue
            conn.exec_driver_sql(
                "CREATE TABLE simulated_forwards_migrating ("
                "id VARCHAR(48) NOT NULL PRIMARY KEY, thread_id VARCHAR(48) NOT NULL, "
                "message_id VARCHAR(32) NOT NULL, recipient_id VARCHAR(32) NOT NULL, "
                "recipient_name VARCHAR(80) NOT NULL, note TEXT, approval_id VARCHAR(48) NOT NULL, "
                "created_at DATETIME NOT NULL)"
            )
            conn.exec_driver_sql(
                "INSERT INTO simulated_forwards_migrating "
                "SELECT id, thread_id, message_id, recipient_id, recipient_name, note, approval_id, created_at "
                "FROM simulated_forwards"
            )
            conn.exec_driver_sql("DROP TABLE simulated_forwards")
            conn.exec_driver_sql("ALTER TABLE simulated_forwards_migrating RENAME TO simulated_forwards")
            conn.exec_driver_sql(
                "CREATE INDEX ix_simulated_forwards_thread_id ON simulated_forwards (thread_id)"
            )
            break
