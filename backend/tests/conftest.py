"""Hạ tầng test dùng database Postgres THẬT (không giả lập DB).

- Dùng một database riêng tên *_test, tự tạo nếu chưa có, để không đụng dữ liệu thật.
- Chạy toàn bộ migration Alembic một lần cho cả phiên test.
- Sau mỗi test, xóa sạch dữ liệu các bảng để test sau bắt đầu từ trạng thái trống.

Nếu không kết nối được Postgres: test cần DB sẽ bị SKIP (trên máy cá nhân),
trừ khi đặt REQUIRE_DB=1 (CI đặt biến này để bắt buộc phải có DB).
"""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _test_database_url() -> str:
    if url := os.environ.get("TEST_DATABASE_URL"):
        return url
    base = make_url(get_settings().database_url)
    return base.set(database=f"{base.database}_test").render_as_string(hide_password=False)


def _ensure_database(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": target.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def db_engine():
    url = _test_database_url()
    try:
        _ensure_database(url)
    except OperationalError as exc:
        if os.environ.get("REQUIRE_DB") == "1":
            raise
        pytest.skip(f"Không kết nối được Postgres để test ({exc.__class__.__name__}).")

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")

    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine):
    session_factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    session = session_factory()
    yield session
    session.close()
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE species_images, species_sources, species_names, "
                "conservation_assessments, data_sources, species RESTART IDENTITY CASCADE"
            )
        )


@pytest.fixture
def api_client(db_session):
    """TestClient dùng session của test thay cho session thật (dependency override)."""
    app.dependency_overrides[get_db] = lambda: db_session
    yield TestClient(app)
    app.dependency_overrides.clear()
