# Backend FastAPI cho môi trường production (chạy được trên cả x86 và ARM, vd. Oracle Ampere).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Cài thư viện trước, chép code sau: sửa code không phải cài lại thư viện khi build
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini pyproject.toml ./
COPY app ./app
COPY migrations ./migrations

# Cache gọi API nguồn (GBIF, Wikipedia...) nằm ở /data/raw/etl_cache: gắn volume vào /data
EXPOSE 8000

# Nâng cấp schema rồi chạy server. Một worker: hàng đợi làm giàu/dịch nằm trong bộ nhớ tiến trình.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
