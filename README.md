# WILDVERSE

AI-powered biodiversity encyclopedia: tra cứu loài, nhận diện động vật qua ảnh, tìm loài tương tự và trợ lý hỏi đáp có trích dẫn.

> Trạng thái: Tuần 1 – dựng nền tảng (repo, database, backend skeleton, CI).

## Kiến trúc (tóm tắt)

```
Next.js (frontend)  ──HTTP──>  FastAPI (backend)  ──SQL──>  PostgreSQL + PostGIS + pgvector
                                     │
                                     └── AI services (ONNX model, embeddings, RAG)
```

## Cấu trúc thư mục

| Thư mục | Nội dung |
| --- | --- |
| `backend/` | FastAPI API, models, migrations, tests |
| `frontend/` | Next.js app (tạo ở bước 4 trong `docs/SETUP.md`) |
| `ai/` | Code thu thập dữ liệu, huấn luyện, đánh giá mô hình |
| `data/` | Dữ liệu thô và đã xử lý (không commit lên Git) |
| `docker/` | Dockerfile cho Postgres có PostGIS + pgvector |
| `docs/` | Tài liệu kiến trúc, dữ liệu, model card |

## Chạy local

Xem hướng dẫn chi tiết từng bước cho Windows: [`docs/SETUP.md`](docs/SETUP.md).

```powershell
copy .env.example .env
docker compose up -d db
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Mở http://localhost:8000/docs để xem API.

## Ghi công

Danh sách thư viện, bộ dữ liệu và giấy phép sẽ được cập nhật trong `docs/DATA.md`.
