from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ghosttraffic.config import settings

_is_sqlite = settings.database_url.startswith("sqlite")
_connect_args = {"check_same_thread": False} if _is_sqlite else {}
_engine: Engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    future=True,
    connect_args=_connect_args,
)


# v0.12.48: SQLite concurrency hardening.
# With default DELETE journal mode and concurrency=3, worker loops can
# race on the sessions table and trigger "database is locked" errors
# at chef's throughput. WAL + busy_timeout fixes both:
#   - WAL: writers don't block readers, readers don't block writers
#   - busy_timeout: give the kernel 5 s to resolve the conflict
#     instead of returning error immediately
if _is_sqlite:
    @event.listens_for(_engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        try:
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=5000")   # 5 s
            cur.execute("PRAGMA synchronous=NORMAL")  # WAL-safe
            cur.execute("PRAGMA foreign_keys=ON")
        finally:
            cur.close()


_SessionFactory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)


def get_engine() -> Engine:
    return _engine


@contextmanager
def db_session() -> Iterator[Session]:
    sess = _SessionFactory()
    try:
        yield sess
        sess.commit()
    except Exception:
        sess.rollback()
        raise
    finally:
        sess.close()


# v0.12.110 — in-place column sync. Base.metadata.create_all() only
# creates missing TABLES, not missing COLUMNS in existing tables. When
# chef upgrades a .exe over an existing .ghosttraffic.db, any v0.12.109+
# columns are absent → OperationalError on every query that selects
# them (profiles.cookie_jar_seeded, campaign_state.consecutive_block_hits,
# ...). SQLite's ALTER TABLE ADD COLUMN is cheap and safe (no lock,
# default-nullable allowed), so on startup we introspect each table
# and ADD anything the ORM model declares but the DB lacks.
def sync_schema_columns() -> list[str]:
    """ALTER TABLE ADD COLUMN for every ORM-declared column missing
    from the live DB. Returns a list of 'table.column' strings added.

    Non-destructive: never drops, renames, or retypes. Columns with
    default values get the default baked into the ADD COLUMN DDL so
    existing rows get a sane value. SQLite only — a no-op on other
    backends (Alembic migrations should handle those).
    """
    from sqlalchemy import inspect, text
    from ghosttraffic.db.models import Base as _Base
    added: list[str] = []
    if not _is_sqlite:
        return added
    insp = inspect(_engine)
    existing_tables = set(insp.get_table_names())
    with _engine.begin() as conn:
        for table_name, table in _Base.metadata.tables.items():
            if table_name not in existing_tables:
                continue
            db_cols = {c["name"] for c in insp.get_columns(table_name)}
            for col in table.columns:
                if col.name in db_cols:
                    continue
                # Build the column DDL. SQLite is lenient about types;
                # keep it simple: "<name> <type> [DEFAULT …]".
                col_type = col.type.compile(dialect=_engine.dialect)
                ddl = f'"{col.name}" {col_type}'
                # Nullable: SQLite's ADD COLUMN requires NULL or a
                # literal/CURRENT_TIMESTAMP default when NOT NULL.
                if col.default is not None and getattr(
                        col.default, "is_scalar", False):
                    val = col.default.arg
                    if isinstance(val, bool):
                        val = 1 if val else 0
                    if isinstance(val, str):
                        val = f"'{val.replace(chr(39), chr(39)*2)}'"
                    ddl += f" DEFAULT {val}"
                elif not col.nullable:
                    # Safety fallback: keep nullable so ALTER doesn't
                    # fail; the ORM default fills new rows going fwd.
                    pass
                stmt = f'ALTER TABLE "{table_name}" ADD COLUMN {ddl}'
                try:
                    conn.execute(text(stmt))
                    added.append(f"{table_name}.{col.name}")
                except Exception as _e:
                    # Column may already exist (race) or be unsupported;
                    # skip rather than fail startup.
                    pass
    return added
