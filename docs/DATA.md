# Dữ liệu của WILDVERSE

Tài liệu này ghi lại dữ liệu lấy từ đâu, theo giấy phép nào, được xử lý ra sao và vì sao chọn như vậy.

## 1. Chọn loài cho mô hình nhận diện

**Kết quả:** 38 loài động vật có ở Việt Nam/Đông Nam Á, lưu trong [`data/species_list.csv`](../data/species_list.csv).

**Cách chọn (dựa trên số liệu, không đoán):**

1. Lập 71 loài ứng viên ([`data/species_candidates_input.csv`](../data/species_candidates_input.csv)), gồm 9 cặp loài dễ nhầm.
2. Script [`ai/data_collection/count_species_photos.py`](../ai/data_collection/count_species_photos.py) đếm số quan sát
   iNaturalist **research-grade** có ảnh giấy phép **CC0 / CC-BY / CC-BY-NC**, trên toàn cầu và ở Việt Nam.
   Kết quả: [`data/species_candidates.csv`](../data/species_candidates.csv).
3. Giữ loài có ≥ 1.000 quan sát, cân bằng giữa các nhóm, giữ nguyên các cặp dễ nhầm.
   Ngoại lệ: chà vá chân đỏ (*Pygathrix nemaeus*, 670 quan sát) được giữ vì là loài cực kỳ nguy cấp, gần như toàn bộ ảnh ở Việt Nam.

| Nhóm | Số loài |
| --- | --- |
| Chim | 12 |
| Thú | 9 |
| Bò sát | 7 |
| Côn trùng | 6 |
| Lưỡng cư | 3 |
| Cá | 1 |

**Hạn chế đã biết:**

- **Lệch miền dữ liệu:** hổ, báo, voi có 0–9 quan sát research-grade ở Việt Nam (ảnh thú nuôi nhốt không đạt
  research-grade). Mô hình học các loài này chủ yếu từ ảnh ở Ấn Độ, châu Phi.
- **Mất cân bằng lớp:** nhiều nhất 121.274 quan sát (sẻ), ít nhất 670 (chà vá). Sẽ giới hạn số ảnh mỗi loài khi tải.
- **Tên khoa học thay đổi:** 4/71 tên không tìm thấy trên iNaturalist (ví dụ *Bubulcus ibis*), do hệ thống phân loại đã cập nhật.

## 2. Nguồn dữ liệu và giấy phép

| Dữ liệu | Nguồn | Giấy phép | Ghi công hiển thị |
| --- | --- | --- | --- |
| Phân loại học, tên chuẩn | GBIF Backbone Taxonomy (API v2 species match) | CC BY 4.0 | GBIF Secretariat |
| Hạng bảo tồn | Hạng IUCN do GBIF cung cấp kèm kết quả khớp tên | Theo điều khoản IUCN | "IUCN via GBIF" + liên kết trang loài GBIF |
| Tên thường (vi, en) | GBIF vernacular names, Wikidata, iNaturalist | CC BY / CC0 | Nguồn ghi ở từng tên |
| Mô tả | Wikipedia tiếng Việt và tiếng Anh (REST summary) | CC BY-SA 4.0 | "Wikipedia contributors" + liên kết bài gốc |
| Ảnh huấn luyện | iNaturalist (sẽ thêm ở tuần 5) | CC0 / CC BY / CC BY-NC | Tác giả + giấy phép từng ảnh |

Mỗi trường lấy từ nguồn nào được lưu trong bảng `species_sources`; API trả về danh sách này ở trang chi tiết loài.

## 3. Pipeline nạp loài

```
data/species_list.csv
        │
        ▼
GBIF v2 match ──► phân loại học, tên chuẩn, hạng IUCN
        │
GBIF vernacular ─► tên tiếng Việt / tiếng Anh
        │
Wikidata (P846 = GBIF taxon ID) ─► nhãn tiếng Việt, tên bài Wikipedia
        │
Wikipedia summary ─► mô tả vi / en
        │
        ▼
PostgreSQL: species, species_names, conservation_assessments, data_sources, species_sources
```

Chạy: `python -m app.etl.load_species` (trong thư mục `backend`, đã activate venv).

**Tính chất:**

- **Idempotent:** loài được nhận diện bằng `gbif_taxon_key`; chạy lại thì cập nhật, không tạo bản trùng (có test kiểm tra).
- **Có cache:** mọi phản hồi API lưu ở `data/raw/etl_cache/` (không commit). Chạy lại không gọi mạng.
  Muốn lấy dữ liệu mới thì xóa thư mục này.
- **Lịch sự với máy chủ:** tối đa 1 lần gọi/giây, có User-Agent nhận diện dự án, tự thử lại khi gặp lỗi 429/5xx.
- **Không im lặng khi có vấn đề:** tên không khớp, khớp gần đúng (FUZZY), tên đồng nghĩa, thiếu tên tiếng Việt
  đều được liệt kê trong báo cáo cuối lượt chạy.
- **Trạng thái xuất bản:** loài chỉ là `published` (hiện trên API) khi có ít nhất một đoạn mô tả.

## 4. Tầng tên toàn cầu: Catalogue of Life

Từ v3.0, mọi loài trong [Catalogue of Life](https://www.catalogueoflife.org/) (bản Extended
Release, khoảng 2,5 triệu loài) đều có một dòng trong bảng `species` với `status = 'stub'`:
mới có tên khoa học, tác giả, cây phân loại và tên thường tiếng Việt/Anh (nếu COL có). Mô tả,
ảnh, tình trạng bảo tồn được bổ sung sau, khi trang loài được mở.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
python -m app.etl.load_col --download     # tải xr_latest_coldp.zip (~1,2 GB) rồi nạp
```

- File tải về nằm ở `data/raw/col/` (đã có trong `.gitignore`). Lần sau chạy không cần
  `--download`; thêm `--force-download` để lấy bản mới.
- Script đọc thẳng file zip, không giải nén. Chỉ giữ tên được công nhận (accepted,
  provisionally accepted); bỏ tên đồng nghĩa và loài đã tuyệt chủng (`--include-extinct` để giữ).
- Khóa là `col_id`: chạy lại không tạo bản trùng. 38 loài nạp trước đó được nối với COL theo tên
  khoa học, giữ nguyên slug, mô tả và ảnh.
- Thử trên dữ liệu giả 450.000 loài: 20 giây, bảng `species` khoảng 190 MB. Bản thật cần khoảng
  1–2 GB trong Postgres cộng 1,2 GB cho file zip.
- Giấy phép: Catalogue of Life phát hành theo CC BY 4.0, cần ghi nguồn.
