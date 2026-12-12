from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

settings = get_settings()

# Ensure SQLite data directory exists when using a file-backed DB
if settings.sqlite_data_dir is not None:
    settings.sqlite_data_dir.mkdir(parents=True, exist_ok=True)

connect_args = {"check_same_thread": False, "timeout": 30} if settings.database_url.startswith("sqlite") else {}

is_file_sqlite = settings.database_url.startswith("sqlite") and ":memory:" not in settings.database_url
engine_kwargs: dict = {
    "connect_args": connect_args,
    "pool_pre_ping": True,
}
if is_file_sqlite:
    engine_kwargs["poolclass"] = NullPool
else:
    engine_kwargs["pool_size"] = 30
    engine_kwargs["max_overflow"] = 60

engine = create_engine(
    settings.database_url,
    **engine_kwargs,
)


_wal_configured = False


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
    global _wal_configured
    if settings.database_url.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        if not _wal_configured:
            cursor.execute("PRAGMA journal_mode=WAL;")
            _wal_configured = True
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
