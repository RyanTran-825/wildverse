# Image chính thức của PostGIS (Postgres 17 + PostGIS 3.5), cài thêm pgvector.
# Lý do tự build: image chính thức không có sẵn cả hai extension cùng lúc.
FROM postgis/postgis:17-3.5

RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-17-pgvector \
    && rm -rf /var/lib/apt/lists/*
