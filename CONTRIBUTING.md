# Quy trình làm việc

`main` luôn ở trạng thái chạy được. Không commit thẳng lên `main`: mọi thay đổi đi qua một
nhánh riêng và một Pull Request (PR), CI chạy xanh rồi mới gộp vào.

## Vòng đời một thay đổi

```powershell
# 1. Bắt đầu từ main mới nhất
git switch main
git pull

# 2. Tạo nhánh cho đúng một việc
git switch -c feat/habitat-filter

# 3. Làm việc, commit từng bước nhỏ có ý nghĩa
git add -A
git commit -m "feat(explore): filter species by habitat"

# 4. Trước khi đẩy lên: tự chạy kiểm tra như CI
cd backend;  ruff check .; ruff format --check .; pytest -q;  cd ..
cd frontend; npm run lint; npm run build;                     cd ..

# 5. Đẩy nhánh lên GitHub, mở Pull Request
git push -u origin feat/habitat-filter
```

Sau `git push`, GitHub in ra một đường dẫn "Create a pull request". Mở đường dẫn đó, viết mô
tả theo mẫu bên dưới, bấm **Create pull request**.

6. Đợi CI (job `backend` và `frontend`) chạy xong và xanh. Đỏ thì sửa trên cùng nhánh, commit,
   `git push` lại: PR tự cập nhật.
7. Tự đọc lại thay đổi ở tab **Files changed** (người phỏng vấn sẽ đọc đúng chỗ này).
8. Bấm **Squash and merge**: cả nhánh thành một commit gọn trên `main`. Tiêu đề commit lấy
   theo tiêu đề PR. Xong bấm **Delete branch**.
9. Về máy dọn dẹp:

```powershell
git switch main
git pull
git branch -d feat/habitat-filter
```

## Đặt tên nhánh

`<loại>/<mô-tả-ngắn>`, chữ thường, nối bằng gạch ngang:

| Loại | Dùng khi | Ví dụ |
|---|---|---|
| `feat/` | thêm tính năng | `feat/vi-translation` |
| `fix/` | sửa lỗi | `fix/map-style-reload` |
| `perf/` | tăng tốc | `perf/listing-index` |
| `refactor/` | sửa cấu trúc code, không đổi hành vi | `refactor/enrich-pipeline` |
| `docs/` | tài liệu | `docs/contributing` |
| `chore/` | cấu hình, thư viện, CI | `chore/ci-postgres` |
| `data/` | dữ liệu, ETL | `data/col-environment` |

## Commit message: Conventional Commits

```
<loại>(<phạm vi>): <mô tả ngắn, thể mệnh lệnh, tiếng Anh>

<thân (tùy chọn): vì sao thay đổi, cách làm>
```

- Loại giống tên nhánh: `feat`, `fix`, `perf`, `refactor`, `docs`, `test`, `chore`, `data`.
- Phạm vi gợi ý: `api`, `etl`, `explore`, `species`, `map`, `home`, `ci`, `db`.
- Ví dụ:
  - `feat(api): add habitat filter and sort options to species list`
  - `fix(map): skip redundant style reload on mount`
  - `perf(api): filter by habitat index before sorting rare combinations`
  - `data(etl): load habitat from Catalogue of Life NameUsage`

Mỗi commit làm đúng một việc và để code ở trạng thái chạy được.

## Mẫu mô tả Pull Request

```markdown
## Vì sao
Vấn đề hoặc nhu cầu (vd. dịch bài mất ~60 giây mỗi loài).

## Thay đổi
- ...

## Kiểm tra
- [ ] pytest, ruff, eslint, next build chạy xanh trên máy
- [ ] Đã thử trên trình duyệt: <trang nào, kết quả>
- [ ] Có migration? Đã chạy `alembic upgrade head`

## Ảnh chụp / số đo
(trước / sau nếu có)
```

## Database

- Đổi model thì tạo migration trong cùng PR: `alembic revision --autogenerate -m "..."`, đọc lại
  file sinh ra rồi chạy `alembic upgrade head`. `alembic check` phải báo không còn thay đổi.
- Không sửa migration đã gộp vào `main`; cần đổi thì tạo migration mới.

## Bí mật

Không commit `.env` hay API key. Biến mới thêm vào `.env.example` (để trống giá trị) kèm chú thích.
