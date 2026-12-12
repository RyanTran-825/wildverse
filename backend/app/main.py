"""Điểm khởi đầu của backend.

Chạy: uvicorn app.main:app --reload
      (app.main = file app/main.py, :app = biến `app` bên dưới)
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health, species
from app.core.config import get_settings

settings = get_settings()

# Log của chính ứng dụng (app.*: làm giàu nội dung, dịch...) hiện trong cửa sổ uvicorn
_handler = logging.StreamHandler()
_handler.setFormatter(
    logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%H:%M:%S")
)
_app_log = logging.getLogger("app")
if not _app_log.handlers:
    _app_log.addHandler(_handler)
_app_log.setLevel(logging.INFO)

app = FastAPI(
    title="WILDVERSE API",
    version="0.1.0",
    description="API cho bách khoa đa dạng sinh học WILDVERSE.",
)

# CORS: cho phép frontend (localhost:3000) gọi API ở domain khác (localhost:8000).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(species.router)
