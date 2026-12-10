# Image chính thức của pgvector (Postgres 17 trên Debian bookworm), cài thêm PostGIS.
#
# Vì sao không dùng postgis/postgis:17-3.5? Image đó dựng trên Debian bullseye; kho apt
# của PostgreSQL đã ngừng hỗ trợ bullseye nên không cài thêm pgvector được nữa.
# Ghim "-bookworm" để image không tự nhảy sang bản Debian khác khi tag thay đổi.
FROM pgvector/pgvector:pg17-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        postgresql-17-postgis-3 \
        postgresql-17-postgis-3-scripts \
    && rm -rf /var/lib/apt/lists/*
