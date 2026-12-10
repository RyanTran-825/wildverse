"""Endpoint kiểm tra sức khỏe hệ thống.

/health     : backend có đang chạy không (không đụng DB) -> dùng cho hosting kiểm tra.
/health/db  : backend có nói chuyện được với Postgres không, và các extension đã bật chưa.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/health/db")
def health_db(db: Annotated[Session, Depends(get_db)]) -> dict:
    try:
        rows = db.execute(
            text(
                "SELECT extname, extversion FROM pg_extension "
                "WHERE extname IN ('postgis', 'vector', 'pg_trgm') ORDER BY extname"
            )
        ).all()
    except SQLAlchemyError as exc:
        # 503 = dịch vụ phụ thuộc (DB) chưa sẵn sàng
        detail = f"Database unavailable: {exc.__class__.__name__}"
        raise HTTPException(status_code=503, detail=detail) from exc

    return {"status": "ok", "extensions": {name: version for name, version in rows}}
