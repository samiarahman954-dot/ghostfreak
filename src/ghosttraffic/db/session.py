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
