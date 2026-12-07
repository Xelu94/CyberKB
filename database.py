import os
import sys
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv


def _runtime_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


RUNTIME_DIR = _runtime_dir()
load_dotenv(dotenv_path=RUNTIME_DIR / ".env", encoding="utf-8", override=True)

_default_db = f"sqlite:///{RUNTIME_DIR / 'data' / 'cyberkb.db'}"
DATABASE_URL = os.getenv("DATABASE_URL", _default_db)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from models import (  # noqa: F401
        AuditProgress,
        Command,
        CVE,
        EntityRelation,
        GraphEntity,
        MitreTechnique,
        Note,
        OsintResult,
        Tool,
        User,
        Workspace,
        WorkspaceMember,
        entity_note_map,
        tool_note,
    )
    (RUNTIME_DIR / "data").mkdir(exist_ok=True)
    Base.metadata.create_all(bind=engine)
