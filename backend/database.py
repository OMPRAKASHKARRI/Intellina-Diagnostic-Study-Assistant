from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

import config

config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
config.CHROMA_DB_PATH.mkdir(parents=True, exist_ok=True)
if config.DATABASE_URL.startswith("sqlite:///") and ":memory:" not in config.DATABASE_URL:
    from pathlib import Path
    Path(config.DATABASE_URL[len("sqlite:///"):]).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False})


@event.listens_for(engine, "connect")
def _fk_pragma(dbapi_conn, _):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
