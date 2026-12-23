
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


connect_args = {}

if settings.database_url.startswith("mysql"):
    connect_args = {
        "connect_timeout": 10,
        "ssl": {
            "ca": str(
                Path(__file__).resolve().parent.parent
                / "certs"
                / "isrgrootx1.pem"
            ),
            "check_hostname": True,
        },
    }

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=1800,
    connect_args=connect_args,
    future=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=Session,
)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
