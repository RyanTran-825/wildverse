-- Chạy MỘT lần, khi database được tạo lần đầu (volume còn trống).
-- postgis: kiểu dữ liệu địa lý (điểm quan sát, bản đồ)
-- vector:  kiểu vector cho embedding ảnh/văn bản (pgvector)
-- pg_trgm: tìm kiếm gần đúng theo tên loài ("tigr" vẫn ra "tiger")
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
