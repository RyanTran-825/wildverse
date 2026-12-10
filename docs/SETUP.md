# Hướng dẫn cài đặt – Tuần 1 (Windows)

Mỗi bước có phần **Làm** (lệnh cần chạy) và **Hiểu** (vì sao làm vậy). Chạy lệnh trong
PowerShell hoặc terminal của VS Code, tại thư mục `C:\Users\<tên>\source\repos\wildverse`.

---

## Bước 0 – Kiểm tra máy

**Làm**

```powershell
cd $HOME\source\repos\wildverse
powershell -ExecutionPolicy Bypass -File scripts\check-env.ps1
```

Cần có: Git, Python 3.11/3.12, Node.js 20+, Docker Desktop. Thiếu cái nào thì cài:

- Git: https://git-scm.com/download/win
- Python 3.12: https://www.python.org/downloads/ (tick "Add python.exe to PATH")
- Node.js LTS: https://nodejs.org/
- Docker Desktop: https://www.docker.com/products/docker-desktop/ (cần bật WSL 2)

**Hiểu** – Docker Desktop cùng image Postgres và dữ liệu ảnh sau này cần khá nhiều dung
lượng. Nếu ổ C còn dưới ~20 GB, hãy dọn bớt trước.

---

## Bước 1 – Biến thư mục thành Git repository

**Làm**

Trước tiên đưa file CI vào đúng chỗ (GitHub chỉ đọc workflow trong `.github\workflows\`):

```powershell
mkdir .github\workflows -Force
move scripts\ci.yml .github\workflows\ci.yml
```

Sau đó:

```powershell
git init -b main
git add .
git status          # đọc lại danh sách: KHÔNG được có .env, .venv, node_modules
git commit -m "chore: initial project skeleton"
```

**Hiểu**

- `git init` tạo lịch sử phiên bản cho dự án. Mỗi `commit` là một "điểm lưu" có thể quay lại.
- `.gitignore` liệt kê những thứ Git bỏ qua: bí mật (`.env`), môi trường ảo, dữ liệu nặng.
- Luôn xem `git status` trước khi commit: lộ mật khẩu lên GitHub là lỗi khó gỡ nhất.
- Tiền tố `chore:` theo chuẩn Conventional Commits (`feat`, `fix`, `docs`, `test`, `chore`).

Đưa lên GitHub: tạo repo trống tên `wildverse` trên github.com (không tick README), rồi:

```powershell
git remote add origin https://github.com/<username>/wildverse.git
git push -u origin main
```

Vào tab **Actions** trên GitHub: workflow CI sẽ tự chạy lint + test (file
`.github/workflows/ci.yml`).

---

## Bước 2 – Chạy database bằng Docker

**Làm**

```powershell
copy .env.example .env
docker compose up -d --build db
docker compose ps            # cột STATUS phải là "healthy"
docker compose logs db       # xem log nếu có lỗi
```

Kiểm tra extension bên trong database:

```powershell
docker exec -it wildverse-db psql -U wildverse -d wildverse -c "\dx"
```

Kết quả phải có `postgis`, `vector`, `pg_trgm`.

**Hiểu**

- **Docker container** = một "máy tính mini" chạy Postgres, cô lập khỏi Windows. Không cần
  cài Postgres trực tiếp; xóa đi cài lại chỉ mất vài giây.
- **Image** là bản thiết kế (`docker/postgres/Dockerfile`), **container** là bản đang chạy.
  Mình build image từ `postgis/postgis` rồi cài thêm `pgvector`.
- **Volume `pgdata`** giữ dữ liệu khi tắt container. `docker compose down -v` mới xóa dữ liệu.
- **Cổng 5433:5432**: Postgres trong container nghe ở 5432, máy bạn truy cập qua 5433 để
  không đụng Postgres cài sẵn (nếu có).
- **3 extension**: `postgis` cho bản đồ, `vector` cho embedding (tìm loài tương tự, RAG),
  `pg_trgm` cho tìm kiếm gần đúng theo tên.

---

## Bước 3 – Chạy backend FastAPI

**Làm**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate          # dòng lệnh sẽ có tiền tố (.venv)
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Mở trình duyệt:

- http://localhost:8000/health → `{"status":"ok"}`
- http://localhost:8000/health/db → danh sách 3 extension kèm phiên bản
- http://localhost:8000/docs → trang tài liệu API tự sinh, bấm "Try it out" để gọi thử

Mở terminal thứ hai (nhớ `activate` lại) để chạy kiểm tra:

```powershell
ruff check .
ruff format --check .
pytest -q
```

Nếu PowerShell chặn `activate`, chạy một lần:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**Hiểu**

- **venv**: mỗi dự án một bộ thư viện riêng, tránh xung đột với Anaconda hay dự án khác.
- **Luồng một request**: trình duyệt → `uvicorn` (web server) → `app/main.py` → router trong
  `app/api/health.py` → `get_db()` mở session → SQL tới Postgres → trả JSON.
- **`app/core/config.py`** đọc `DATABASE_URL` từ `.env`; đổi môi trường chỉ cần đổi `.env`.
- **`Depends(get_db)`** là dependency injection: FastAPI tự mở và đóng kết nối DB cho mỗi
  request, nên code endpoint không phải lo việc đó.
- **`/health` vs `/health/db`**: cái đầu cho biết server sống; cái sau cho biết DB sống. Khi
  deploy, dịch vụ hosting gọi `/health` để biết có cần khởi động lại không.
- **ruff** kiểm tra lỗi và định dạng; **pytest** chạy test. CI trên GitHub chạy đúng 3 lệnh này.

---

## Bước 4 – Tạo frontend Next.js

**Làm** (từ thư mục gốc `wildverse`, mở terminal mới)

```powershell
npx create-next-app@latest frontend --typescript --tailwind --eslint --app --src-dir --import-alias "@/*" --use-npm
cd frontend
npm run dev
```

Mở http://localhost:3000.

Sau đó cài shadcn/ui:

```powershell
npx shadcn@latest init
```

**Hiểu**

- `create-next-app` sinh khung dự án chuẩn; tự viết tay dễ sai cấu hình.
- **App Router** (thư mục `src/app/`): mỗi thư mục là một đường dẫn, ví dụ
  `src/app/species/page.tsx` → `/species`.
- **Tailwind** viết CSS bằng class (`p-4 text-green-800`); **shadcn/ui** chép component đẹp
  sẵn (Button, Card, Dialog) vào dự án để tùy chỉnh.

Commit lại:

```powershell
cd ..
git add frontend
git commit -m "feat: add Next.js frontend skeleton"
git push
```

---

## Xong tuần 1 khi

- [ ] `scripts\check-env.ps1` báo đủ công cụ
- [ ] Repo trên GitHub, tab Actions có dấu tick xanh
- [ ] `docker compose ps` báo `healthy`, `\dx` có 3 extension
- [ ] `/health/db` trả về 3 extension
- [ ] Next.js chạy ở localhost:3000
- [ ] Chốt `data/species_list.csv` với 30–40 loài (làm cùng Claude ở buổi sau)
