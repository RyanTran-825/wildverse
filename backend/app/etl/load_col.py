"""Nạp tầng tên toàn cầu từ Catalogue of Life (COL) vào bảng species.

Catalogue of Life Extended Release có khoảng 2,5 triệu loài, phát hành dạng file nén ColDP
(~1,2 GB). Script này:

  1. (tùy chọn) tải file xr_latest_coldp.zip về data/raw/col/
  2. đọc thẳng NameUsage.tsv bên trong file zip (không giải nén, đỡ tốn ổ đĩa), chỉ giữ
     các tên đang được công nhận (accepted), đẩy vào bảng tạm col_usage bằng COPY
  3. dựng cây phân loại bằng truy vấn đệ quy: mỗi loài biết giới, ngành, lớp, bộ, họ, chi
  4. upsert vào species theo col_id với status = 'stub' (mới có tên, chưa có mô tả).
     Loài đã có sẵn (38 loài nạp từ GBIF) được nối với col_id theo tên khoa học, giữ nguyên
     slug, mô tả, ảnh.
  5. nạp tên thường tiếng Việt và tiếng Anh từ VernacularName.tsv
  6. nạp môi trường sống (biển, nước lợ, nước ngọt, trên cạn) theo cột environment
  7. xóa bảng tạm, in báo cáo

Chạy lại bao nhiêu lần cũng không tạo bản trùng (khóa là col_id).

Cách chạy (trong thư mục backend, đã kích hoạt .venv):
    python -m app.etl.load_col --download        # tải bản mới nhất rồi nạp
    python -m app.etl.load_col --zip đường/dẫn/xr_latest_coldp.zip
    python -m app.etl.load_col --environment-only  # chỉ nạp lại môi trường sống (vài phút)
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
import time
import zipfile
from collections.abc import Iterator
from pathlib import Path

import httpx
from sqlalchemy import Engine, text

from app.db.session import engine as default_engine

COL_URL = "https://download.checklistbank.org/col/xr_latest_coldp.zip"
DEFAULT_ZIP = Path(__file__).resolve().parents[3] / "data" / "raw" / "col" / "xr_latest_coldp.zip"

ACCEPTED = {"accepted", "provisionally accepted"}
# Mã ngôn ngữ trong ColDP là ISO 639-3 (vie, eng); đôi khi gặp mã 2 chữ
LANGUAGES = {"vie": "vi", "vi": "vi", "eng": "en", "en": "en"}

# csv mặc định giới hạn 128 KB mỗi ô; vài ô ghi chú của COL dài hơn
csv.field_size_limit(sys.maxsize)


# ---------------------------------------------------------------- tải file


def download(url: str, dest: Path) -> None:
    """Tải file lớn theo từng khúc (không giữ cả file trong RAM), báo tiến độ mỗi 50 MB."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"Đang tải {url}")
    with httpx.stream("GET", url, follow_redirects=True, timeout=60) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("content-length", 0))
        done, next_report = 0, 0
        with tmp.open("wb") as f:
            for chunk in resp.iter_bytes(1024 * 1024):
                f.write(chunk)
                done += len(chunk)
                if done >= next_report:
                    pct = f" ({done / total:.0%})" if total else ""
                    print(f"  {done / 1e6:,.0f} MB{pct}")
                    next_report += 50_000_000
    tmp.replace(dest)  # chỉ đổi tên khi tải xong: file dở dang không bị nhầm là file đủ
    print(f"Đã lưu {dest}")


# ---------------------------------------------------------------- đọc ColDP


def open_tsv(archive: zipfile.ZipFile, entity: str) -> Iterator[dict[str, str]]:
    """Đọc một bảng (vd. NameUsage) trong file zip, từng dòng một.

    Tên cột trong file có thể có tiền tố "col:" ("col:ID", "col:scientificName"); bỏ tiền tố
    để dùng tên ngắn. Không dùng ký tự trích dẫn: tên khoa học có thể chứa dấu ".
    """
    member = next(
        (n for n in archive.namelist() if n.rsplit("/", 1)[-1].lower() == f"{entity.lower()}.tsv"),
        None,
    )
    if member is None:
        raise SystemExit(f"Không thấy {entity}.tsv trong file zip")
    with archive.open(member) as raw:
        reader = csv.reader(
            io.TextIOWrapper(raw, encoding="utf-8", newline=""),
            delimiter="\t",
            quoting=csv.QUOTE_NONE,
        )
        header = [h.split(":")[-1].strip() for h in next(reader)]
        for row in reader:
            yield dict(zip(header, row, strict=False))


def accepted_usages(
    archive: zipfile.ZipFile, include_extinct: bool, stats: dict[str, int]
) -> Iterator[tuple]:
    for row in open_tsv(archive, "NameUsage"):
        stats["rows"] += 1
        status = (row.get("status") or "").strip().lower()
        if status not in ACCEPTED:
            stats["skipped_not_accepted"] += 1
            continue
        extinct = (row.get("extinct") or "").strip().lower() in {"true", "1", "yes"}
        if extinct and not include_extinct:
            stats["skipped_extinct"] += 1
            continue
        taxon_id = (row.get("ID") or "").strip()
        name = (row.get("scientificName") or "").strip()
        if not taxon_id or not name:
            continue
        yield (
            taxon_id,
            (row.get("parentID") or "").strip() or None,
            (row.get("rank") or "").strip().lower() or None,
            name[:300],
            (row.get("authorship") or "").strip()[:300] or None,
        )


def vernacular_names(archive: zipfile.ZipFile) -> Iterator[tuple]:
    for row in open_tsv(archive, "VernacularName"):
        lang = LANGUAGES.get((row.get("language") or "").strip().lower())
        name = (row.get("name") or "").strip()
        if lang and name and row.get("taxonID"):
            preferred = (row.get("preferred") or "").strip().lower() == "true"
            yield (row["taxonID"].strip(), name[:300], lang, preferred)


# ---------------------------------------------------------------- SQL

# Nhóm hiển thị trên web. COL xếp bò sát theo bộ, cá theo nhiều lớp khác nhau.
GROUP_SQL = """
CASE
  WHEN class = 'Mammalia' THEN 'Mammals'
  WHEN class = 'Aves' THEN 'Birds'
  WHEN class = 'Reptilia'
    OR "order" IN ('Squamata', 'Testudines', 'Crocodylia', 'Rhynchocephalia') THEN 'Reptiles'
  WHEN class = 'Amphibia' THEN 'Amphibians'
  WHEN class IN ('Actinopterygii', 'Chondrichthyes', 'Sarcopterygii', 'Myxini',
                 'Petromyzonti', 'Cephalaspidomorphi', 'Elasmobranchii', 'Holocephali',
                 'Teleostei') THEN 'Fish'
  WHEN class = 'Insecta' THEN 'Insects'
  WHEN kingdom = 'Animalia' THEN 'OtherAnimals'
  WHEN kingdom = 'Plantae' THEN 'Plants'
  WHEN kingdom = 'Fungi' THEN 'Fungi'
  ELSE 'Other'
END
"""

CREATE_STAGING = """
DROP TABLE IF EXISTS col_usage, col_tree, col_vernacular;
-- UNLOGGED: không ghi nhật ký WAL nên nạp nhanh hơn nhiều. Đây là bảng tạm, mất cũng không sao
CREATE UNLOGGED TABLE col_usage (
  id text, parent_id text, rank text, name text, authorship text
);
CREATE UNLOGGED TABLE col_vernacular (
  taxon_id text, name text, language text, preferred boolean
);
"""

BUILD_TREE = """
CREATE INDEX ON col_usage (id);
CREATE INDEX ON col_usage (parent_id);
ANALYZE col_usage;

-- Đi từ gốc xuống: mỗi nút mang theo giới, ngành, lớp... của tổ tiên.
CREATE UNLOGGED TABLE col_tree AS
WITH RECURSIVE t AS (
  SELECT u.id, u.rank, u.name, u.authorship,
         CASE WHEN u.rank = 'kingdom' THEN u.name END AS kingdom,
         CASE WHEN u.rank = 'phylum'  THEN u.name END AS phylum,
         CASE WHEN u.rank = 'class'   THEN u.name END AS class,
         CASE WHEN u.rank = 'order'   THEN u.name END AS "order",
         CASE WHEN u.rank = 'family'  THEN u.name END AS family,
         CASE WHEN u.rank = 'genus'   THEN u.name END AS genus,
         1 AS depth
  FROM col_usage u
  WHERE u.parent_id IS NULL
     OR NOT EXISTS (SELECT 1 FROM col_usage p WHERE p.id = u.parent_id)
  UNION ALL
  SELECT c.id, c.rank, c.name, c.authorship,
         COALESCE(CASE WHEN c.rank = 'kingdom' THEN c.name END, t.kingdom),
         COALESCE(CASE WHEN c.rank = 'phylum'  THEN c.name END, t.phylum),
         COALESCE(CASE WHEN c.rank = 'class'   THEN c.name END, t.class),
         COALESCE(CASE WHEN c.rank = 'order'   THEN c.name END, t."order"),
         COALESCE(CASE WHEN c.rank = 'family'  THEN c.name END, t.family),
         COALESCE(CASE WHEN c.rank = 'genus'   THEN c.name END, t.genus),
         t.depth + 1
  FROM col_usage c
  JOIN t ON c.parent_id = t.id
  WHERE t.depth < 60  -- chặn vòng lặp nếu dữ liệu nguồn có lỗi
)
SELECT * FROM t WHERE rank = 'species';

CREATE INDEX ON col_tree (id);
CREATE INDEX ON col_tree (name);
ANALYZE col_tree;
"""

# Loài đã có (nạp từ GBIF, chưa có col_id): nối với COL theo tên khoa học, ưu tiên cùng giới
LINK_EXISTING = """
UPDATE species s
SET col_id = m.id
FROM (
  SELECT DISTINCT ON (s2.id) s2.id AS species_id, t.id
  FROM species s2
  JOIN col_tree t ON t.name = s2.scientific_name
  WHERE s2.col_id IS NULL
  ORDER BY s2.id, (t.kingdom IS NOT DISTINCT FROM s2.kingdom) DESC, t.id
) m
WHERE s.id = m.species_id
  AND NOT EXISTS (SELECT 1 FROM species x WHERE x.col_id = m.id)
"""

UPSERT_SPECIES = f"""
WITH base AS (
  SELECT DISTINCT ON (t.id) t.*,
         trim(BOTH '-' FROM regexp_replace(lower(t.name), '[^a-z0-9]+', '-', 'g')) AS base_slug
  FROM col_tree t
  ORDER BY t.id
), counted AS (
  SELECT b.*, count(*) OVER (PARTITION BY base_slug) AS n FROM base b
)
INSERT INTO species (
  id, slug, scientific_name, authorship, rank, col_id, animal_group,
  kingdom, phylum, class_name, order_name, family, genus,
  is_cv_supported, status, created_at, updated_at
)
SELECT
  gen_random_uuid(),
  -- Tên trùng (hai giới) hoặc slug đã có chủ: thêm mã COL vào cuối để URL luôn duy nhất
  CASE
    WHEN c.n > 1 OR c.base_slug = ''
      OR EXISTS (SELECT 1 FROM species x
                 WHERE x.slug = c.base_slug AND x.col_id IS DISTINCT FROM c.id)
    THEN left(c.base_slug, 220) || '-' || lower(c.id)
    ELSE left(c.base_slug, 255)
  END,
  c.name, c.authorship, 'species', c.id, {GROUP_SQL},
  left(c.kingdom, 80), left(c.phylum, 80), left(c.class, 80), left(c."order", 80),
  left(c.family, 80), left(c.genus, 80),
  false, 'stub', now(), now()
FROM counted c
ON CONFLICT (col_id) DO UPDATE SET
  scientific_name = EXCLUDED.scientific_name,
  authorship      = EXCLUDED.authorship,
  kingdom         = EXCLUDED.kingdom,
  phylum          = EXCLUDED.phylum,
  class_name      = EXCLUDED.class_name,
  order_name      = EXCLUDED.order_name,
  family          = EXCLUDED.family,
  genus           = EXCLUDED.genus,
  -- Giữ nhóm và slug đã có: nhóm của 38 loài gốc do người chọn, slug là URL đã công khai
  animal_group    = COALESCE(species.animal_group, EXCLUDED.animal_group),
  updated_at      = now()
"""

UPSERT_NAMES = """
INSERT INTO species_names (id, species_id, name, language, is_preferred, is_synonym, source)
SELECT gen_random_uuid(), v.species_id, v.name, v.language, v.preferred, false, 'COL'
FROM (
  SELECT DISTINCT ON (s.id, lower(cv.name), cv.language)
         s.id AS species_id, cv.name, cv.language, coalesce(cv.preferred, false) AS preferred
  FROM col_vernacular cv
  JOIN species s ON s.col_id = cv.taxon_id
  ORDER BY s.id, lower(cv.name), cv.language, cv.preferred DESC NULLS LAST
) v
-- Bỏ tên đã có (kể cả khác hoa/thường), vd. "Tiger" đã có từ GBIF
WHERE NOT EXISTS (
  SELECT 1 FROM species_names n
  WHERE n.species_id = v.species_id AND n.language = v.language
    AND lower(n.name) = lower(v.name)
)
ON CONFLICT (species_id, name, language) DO NOTHING
"""

REPORT = """
SELECT coalesce(kingdom, '(không rõ)') AS kingdom, count(*) AS n
FROM species WHERE col_id IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 12
"""


# ---------------------------------------------------------------- chạy


ENVIRONMENTS = {"marine", "brackish", "freshwater", "terrestrial"}


def environments(archive: zipfile.ZipFile, stats: dict[str, int]) -> Iterator[tuple]:
    """(mã COL, mảng môi trường) của các tên được công nhận có ghi môi trường sống."""
    for row in open_tsv(archive, "NameUsage"):
        raw = (row.get("environment") or "").strip().lower()
        if not raw or (row.get("status") or "").strip().lower() not in ACCEPTED:
            continue
        values = sorted({v.strip() for v in raw.split(",")} & ENVIRONMENTS)
        taxon_id = (row.get("ID") or "").strip()
        if values and taxon_id:
            stats["with_environment"] = stats.get("with_environment", 0) + 1
            yield (taxon_id, "{" + ",".join(values) + "}")  # dạng mảng của Postgres


def load_environment(archive: zipfile.ZipFile, engine: Engine, stats: dict[str, int]) -> None:
    """Ghi cột species.environment theo mã COL (chỉ cập nhật dòng có thay đổi)."""
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS col_env"))
        conn.execute(text("CREATE UNLOGGED TABLE col_env (id text PRIMARY KEY, env text[])"))
    copy_rows(engine, "col_env", "id, env", environments(archive, stats))
    with engine.begin() as conn:
        stats["environment_updated"] = conn.execute(
            text(
                "UPDATE species s SET environment = e.env FROM col_env e "
                "WHERE s.col_id = e.id AND s.environment IS DISTINCT FROM e.env::varchar(20)[]"
            )
        ).rowcount
        conn.execute(text("DROP TABLE col_env"))


def run_script(conn, sql: str) -> None:
    """Chạy nhiều câu SQL liền nhau (mỗi câu kết thúc bằng dấu ; ở cuối dòng)."""
    for stmt in sql.split(";\n"):
        body = "\n".join(line for line in stmt.splitlines() if not line.strip().startswith("--"))
        if body.strip():
            conn.execute(text(body))


def copy_rows(engine: Engine, table: str, columns: str, rows: Iterator[tuple]) -> int:
    """Đẩy hàng loạt dòng vào Postgres bằng COPY (nhanh hơn INSERT hàng chục lần)."""
    n = 0
    raw = engine.raw_connection()
    try:
        with raw.driver_connection.cursor() as cur:
            with cur.copy(f"COPY {table} ({columns}) FROM STDIN") as copy:
                for row in rows:
                    copy.write_row(row)
                    n += 1
                    if n % 500_000 == 0:
                        print(f"  {n:,} dòng...")
        raw.commit()
    finally:
        raw.close()
    return n


def load(
    zip_path: Path,
    engine: Engine = default_engine,
    include_extinct: bool = False,
    keep_staging: bool = False,
) -> dict[str, int]:
    started = time.monotonic()
    stats = {"rows": 0, "skipped_not_accepted": 0, "skipped_extinct": 0}

    def step(msg: str) -> None:
        print(f"[{time.monotonic() - started:6.0f}s] {msg}")

    with engine.begin() as conn:
        run_script(conn, CREATE_STAGING)

    with zipfile.ZipFile(zip_path) as archive:
        step("Đọc NameUsage.tsv (tên được công nhận)...")
        stats["accepted"] = copy_rows(
            engine,
            "col_usage",
            "id, parent_id, rank, name, authorship",
            accepted_usages(archive, include_extinct, stats),
        )
        step(f"Đã đọc {stats['rows']:,} dòng, giữ {stats['accepted']:,}")

        step("Đọc VernacularName.tsv (tên tiếng Việt, tiếng Anh)...")
        stats["vernacular"] = copy_rows(
            engine,
            "col_vernacular",
            "taxon_id, name, language, preferred",
            vernacular_names(archive),
        )

    with engine.begin() as conn:
        step("Dựng cây phân loại...")
        run_script(conn, BUILD_TREE)
        stats["species_in_col"] = conn.scalar(text("SELECT count(*) FROM col_tree")) or 0
        step(f"{stats['species_in_col']:,} loài")

        stats["linked_existing"] = conn.execute(text(LINK_EXISTING)).rowcount
        step(f"Nối {stats['linked_existing']} loài có sẵn với mã COL")

        step("Ghi vào bảng species (lần đầu mất vài phút vì phải dựng index tìm kiếm)...")
        stats["species_upserted"] = conn.execute(text(UPSERT_SPECIES)).rowcount

        step("Ghi tên thường...")
        stats["names_added"] = conn.execute(text(UPSERT_NAMES)).rowcount

        if not keep_staging:
            conn.execute(text("DROP TABLE IF EXISTS col_usage, col_tree, col_vernacular"))

    step("Ghi môi trường sống (biển, nước ngọt, trên cạn...)...")
    with zipfile.ZipFile(zip_path) as archive:
        load_environment(archive, engine, stats)

    with engine.connect() as conn:
        conn.execute(text("ANALYZE species"))
        conn.execute(text("ANALYZE species_names"))
        conn.commit()
        print("\nSố loài theo giới:")
        for kingdom, n in conn.execute(text(REPORT)):
            print(f"  {kingdom:<20} {n:>10,}")
        vi = conn.scalar(
            text("SELECT count(DISTINCT species_id) FROM species_names WHERE language = 'vi'")
        )
        print(f"  Loài có tên tiếng Việt: {vi:,}")

    step("Xong")
    for key, value in stats.items():
        print(f"  {key}: {value:,}")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Nạp Catalogue of Life vào bảng species")
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP, help="file ColDP .zip")
    parser.add_argument("--download", action="store_true", help=f"tải trước từ {COL_URL}")
    parser.add_argument("--force-download", action="store_true", help="tải lại dù đã có file")
    parser.add_argument("--include-extinct", action="store_true", help="giữ cả loài đã tuyệt chủng")
    parser.add_argument("--keep-staging", action="store_true", help="giữ bảng tạm để kiểm tra")
    parser.add_argument(
        "--environment-only",
        action="store_true",
        help="chỉ nạp môi trường sống cho các loài đã có (không nạp lại tên)",
    )
    args = parser.parse_args()

    if args.download and (args.force_download or not args.zip.exists()):
        download(COL_URL, args.zip)
    if not args.zip.exists():
        raise SystemExit(f"Không thấy {args.zip}. Chạy lại với --download để tải về.")
    if args.environment_only:
        started, stats = time.monotonic(), {}
        print("Đọc NameUsage.tsv, ghi môi trường sống...")
        with zipfile.ZipFile(args.zip) as archive:
            load_environment(archive, default_engine, stats)
        with default_engine.connect() as conn:
            conn.execute(text("ANALYZE species"))
            conn.commit()
        print(f"Xong sau {time.monotonic() - started:.0f}s: {stats}")
        return
    load(args.zip, include_extinct=args.include_extinct, keep_staging=args.keep_staging)


if __name__ == "__main__":
    main()
