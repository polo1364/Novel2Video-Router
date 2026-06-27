from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import BASE_DIR, settings


class Base(DeclarativeBase):
    pass


def _make_engine():
    url = settings.database_url
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
        # 確保 sqlite 檔案所在目錄存在
        # 形如 sqlite:///./data/novel2video.sqlite3
        rel = url.split("sqlite:///")[-1]
        db_path = Path(rel)
        if not db_path.is_absolute():
            db_path = BASE_DIR / db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(url, connect_args=connect_args)


engine = _make_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI 依賴注入：每個 request 一個 session。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """建立所有資料表（MVP 不用 migration）。"""
    from . import models  # noqa: F401 確保 models 被載入註冊

    Base.metadata.create_all(bind=engine)
