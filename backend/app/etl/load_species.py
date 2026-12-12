"""Nạp danh sách loài vào database.

Chạy từ thư mục backend (đã activate .venv, database đang chạy, đã `alembic upgrade head`):
    python -m app.etl.load_species
    python -m app.etl.load_species --limit 3        # thử với 3 loài đầu
    python -m app.etl.load_species --csv ../data/species_list.csv

Chạy lại bao nhiêu lần cũng được: loài đã có thì được CẬP NHẬT, không tạo bản trùng.
"""

import argparse
import csv
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.etl.http import CachedClient
from app.etl.sources import (
    InatPhoto,
    clean_vi_name,
    gbif_match,
    gbif_vernacular_names,
    inat_observation_photos,
    inat_taxon_photos,
    looks_scientific,
    vi_name_from_extract,
    wikidata_lookup,
    wikipedia_summary,
)
from app.models import (
    ConservationAssessment,
    DataSource,
    Species,
    SpeciesImage,
    SpeciesName,
    SpeciesSource,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CSV = REPO_ROOT / "data" / "species_list.csv"
CACHE_DIR = REPO_ROOT / "data" / "raw" / "etl_cache"

LICENSES = {
    "GBIF": ("CC BY 4.0", "GBIF Backbone Taxonomy, GBIF Secretariat"),
    "Wikidata": ("CC0 1.0", "Wikidata contributors"),
    "Wikipedia": ("CC BY-SA 4.0", "Wikipedia contributors"),
    "iNaturalist": ("Theo từng ảnh (CC)", "iNaturalist contributors"),
    "Wikimedia Commons": (
        "Theo từng ảnh (CC / phạm vi công cộng)",
        "Wikimedia Commons contributors",
    ),
    "PhyloPic": ("Theo từng hình (CC / phạm vi công cộng)", "PhyloPic contributors"),
}


def slugify(text: str) -> str:
    # "đ" không tách dấu được bằng NFKD nên phải đổi tay trước
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@dataclass
class LoadReport:
    loaded: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def get_or_create_source(db: Session, provider: str, url: str) -> DataSource:
    source = db.scalar(select(DataSource).where(DataSource.url == url))
    if source is None:
        license_, attribution = LICENSES[provider]
        source = DataSource(provider=provider, url=url, license=license_, attribution=attribution)
        db.add(source)
        db.flush()
    return source


def link_source(db: Session, species: Species, source: DataSource, field_name: str) -> None:
    key = (species.id, source.id, field_name)
    if db.get(SpeciesSource, key) is None:
        db.add(SpeciesSource(species_id=species.id, data_source_id=source.id, field=field_name))


def add_name(
    species: Species, name: str, language: str, source: str, *, preferred=False, synonym=False
) -> None:
    for existing in species.names:
        if existing.name.casefold() == name.casefold() and existing.language == language:
            existing.is_preferred = existing.is_preferred or preferred
            return
    species.names.append(
        SpeciesName(
            name=name,
            language=language,
            source=source,
            is_preferred=preferred,
            is_synonym=synonym,
        )
    )


def load_one(db: Session, client: CachedClient, row: dict, report: LoadReport) -> None:
    input_name = row["scientific_name"].strip()

    # 1. GBIF: chuẩn hóa tên + phân loại học
    taxon = gbif_match(client, input_name)
    if taxon is None or taxon.match_type == "NONE":
        report.warnings.append(f"{input_name}: GBIF không khớp được tên -> bỏ qua")
        return
    if taxon.match_type != "EXACT":
        report.warnings.append(
            f"{input_name}: GBIF khớp kiểu {taxon.match_type} -> '{taxon.scientific_name}'"
        )
    if taxon.is_synonym:
        report.warnings.append(f"{input_name}: là tên đồng nghĩa trên GBIF, cần xem lại")

    species = db.scalar(select(Species).where(Species.gbif_taxon_key == taxon.key))
    if species is None:
        species = db.scalar(select(Species).where(Species.scientific_name == input_name))
    if species is None:
        species = Species(scientific_name=input_name, slug=slugify(input_name))
        db.add(species)

    species.gbif_taxon_key = taxon.key
    species.inat_taxon_id = int(row["inat_taxon_id"]) if row.get("inat_taxon_id") else None
    species.animal_group = row["group"]
    species.kingdom = taxon.ranks.get("kingdom")
    species.phylum = taxon.ranks.get("phylum")
    species.class_name = taxon.ranks.get("class")
    species.order_name = taxon.ranks.get("order")
    species.family = taxon.ranks.get("family")
    species.genus = taxon.ranks.get("genus")
    species.is_cv_supported = True
    # Dựng lại tên và nguồn từ đầu mỗi lần chạy: tên sai của lần trước không còn sót lại.
    # (Rẻ, vì phản hồi API đã nằm trong cache.)
    species.names.clear()
    species.sources.clear()
    db.flush()  # cần species.id cho các bảng liên kết

    gbif_source = get_or_create_source(db, "GBIF", f"https://www.gbif.org/species/{taxon.key}")
    link_source(db, species, gbif_source, "taxonomy")
    add_name(species, input_name, "la", "GBIF", preferred=True)
    if taxon.scientific_name != input_name:
        add_name(species, taxon.scientific_name, "la", "GBIF", synonym=True)

    if taxon.iucn_code:
        assessment = next((a for a in species.conservation if a.source == "IUCN via GBIF"), None)
        if assessment is None:
            species.conservation.append(
                ConservationAssessment(category=taxon.iucn_code, source="IUCN via GBIF")
            )
        else:
            assessment.category = taxon.iucn_code
        link_source(db, species, gbif_source, "conservation")

    # 2. Tên thường từ GBIF
    vernacular = gbif_vernacular_names(client, taxon.key)
    for name, lang in vernacular:
        if lang == "vi":
            if looks_scientific(name):
                continue
            name = clean_vi_name(name)
        add_name(species, name, lang, "GBIF")
    if row.get("common_name_en"):
        add_name(species, row["common_name_en"], "en", "iNaturalist", preferred=True)
    # Cột tùy chọn trong CSV: tên tiếng Việt do người kiểm tra nhập tay (ưu tiên cao nhất)
    if row.get("common_name_vi"):
        add_name(species, clean_vi_name(row["common_name_vi"]), "vi", "manual", preferred=True)

    def has_preferred_vi() -> bool:
        return any(n.language == "vi" and n.is_preferred for n in species.names)

    # 3. Wikidata: tên tiếng Việt chuẩn + liên kết Wikipedia
    entity = wikidata_lookup(client, taxon.key, input_name)
    wiki_titles: dict[str, str] = {}
    if entity is None:
        report.warnings.append(f"{input_name}: không tìm thấy trên Wikidata")
    else:
        species.wikidata_id = entity.qid
        wiki_titles = entity.wiki_titles
        wd_source = get_or_create_source(
            db, "Wikidata", f"https://www.wikidata.org/wiki/{entity.qid}"
        )
        label_vi = entity.labels.get("vi")
        # Nhãn tiếng Việt trên Wikidata đôi khi chỉ là tên khoa học (kể cả tên cũ): bỏ qua
        if label_vi and not looks_scientific(label_vi) and not has_preferred_vi():
            add_name(species, clean_vi_name(label_vi), "vi", "Wikidata", preferred=True)
            link_source(db, species, wd_source, "common_name_vi")

    # 4. Wikipedia: mô tả tóm tắt. Không có liên kết từ Wikidata thì thử tiêu đề = tên khoa học
    #    (Wikipedia thường có trang chuyển hướng từ tên khoa học tới bài chính).
    for lang in ("vi", "en"):
        summary = wikipedia_summary(client, lang, wiki_titles.get(lang) or input_name)
        if summary is None:
            continue
        setattr(species, f"description_{lang}", summary.extract)
        setattr(species, f"wikipedia_url_{lang}", summary.url)
        wp_source = get_or_create_source(db, "Wikipedia", summary.url)
        link_source(db, species, wp_source, f"description_{lang}")
        if lang == "vi" and not has_preferred_vi():
            guessed = vi_name_from_extract(summary.extract, input_name)
            if guessed:
                add_name(species, clean_vi_name(guessed), "vi", "Wikipedia", preferred=True)
                link_source(db, species, wp_source, "common_name_vi")
                report.warnings.append(
                    f"{input_name}: tên tiếng Việt '{guessed}' lấy từ câu mở đầu "
                    "Wikipedia, nên kiểm tra lại"
                )

    # 5. Ảnh hiển thị từ iNaturalist (dựng lại mỗi lần chạy, giống tên)
    load_images(db, client, species, report)

    if not any(n.language == "vi" for n in species.names):
        report.warnings.append(f"{input_name}: chưa có tên tiếng Việt")

    species.status = "published" if (species.description_vi or species.description_en) else "draft"
    db.commit()
    report.loaded.append(input_name)


MAX_IMAGES = 24  # ảnh hiển thị mỗi loài: ảnh đại diện + ảnh từ các quan sát


def fetch_photos(client: CachedClient, inat_taxon_id: int | None) -> list[InatPhoto]:
    """Ảnh đại diện (cộng đồng chọn) trước, rồi ảnh từ các quan sát được xác minh."""
    if not inat_taxon_id:
        return []
    photos = inat_taxon_photos(client, inat_taxon_id)
    seen = {p.id for p in photos}
    for photo in inat_observation_photos(client, inat_taxon_id, limit=MAX_IMAGES):
        if len(photos) >= MAX_IMAGES:
            break
        if photo.id not in seen:
            photos.append(photo)
            seen.add(photo.id)
    return photos


def save_images(db: Session, species: Species, photos: list[InatPhoto], report: LoadReport) -> None:
    """Dựng lại danh sách ảnh của loài (chạy lại không tạo bản trùng)."""
    species.images.clear()
    db.flush()
    for photo in photos:
        used_elsewhere = db.scalar(
            select(SpeciesImage.id).where(
                SpeciesImage.source == photo.source,
                SpeciesImage.external_id == str(photo.id),
                SpeciesImage.species_id != species.id,
            )
        )
        if used_elsewhere:
            continue
        position = len(species.images)
        species.images.append(
            SpeciesImage(
                source=photo.source,
                external_id=str(photo.id),
                thumbnail_url=photo.thumbnail_url,
                image_url=photo.image_url,
                large_url=photo.large_url,
                source_url=photo.source_url,
                attribution=photo.attribution[:300],
                photographer=photo.photographer,
                license=photo.license,
                width=photo.width,
                height=photo.height,
                position=position,
                is_primary=position == 0,
            )
        )
    if species.images:
        # Ghi nguồn cho từng nơi cung cấp ảnh (iNaturalist, Wikimedia Commons)
        for provider in {img.source for img in species.images}:
            if provider == "iNaturalist":
                url = f"https://www.inaturalist.org/taxa/{species.inat_taxon_id}"
            else:
                url = next(i.source_url for i in species.images if i.source == provider)
            link_source(db, species, get_or_create_source(db, provider, url), "images")
    else:
        report.warnings.append(f"{species.scientific_name}: không có ảnh giấy phép mở")


def load_images(db: Session, client: CachedClient, species: Species, report: LoadReport) -> None:
    save_images(db, species, fetch_photos(client, species.inat_taxon_id), report)


def run(db: Session, client: CachedClient, csv_path: Path, limit: int | None = None) -> LoadReport:
    with csv_path.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))[:limit]
    report = LoadReport()
    for i, row in enumerate(rows, start=1):
        print(f"[{i}/{len(rows)}] {row['scientific_name']}")
        try:
            load_one(db, client, row, report)
        except Exception as exc:  # một loài lỗi không làm hỏng cả lượt chạy
            db.rollback()
            report.warnings.append(f"{row['scientific_name']}: LỖI {exc!r}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    from app.db.session import SessionLocal  # import muộn: chỉ kết nối DB khi thật sự chạy

    client = CachedClient(CACHE_DIR)
    with SessionLocal() as db:
        report = run(db, client, args.csv, args.limit)

    print(f"\nĐã nạp/cập nhật {len(report.loaded)} loài ({client.network_calls} lần gọi mạng).")
    if report.warnings:
        print(f"\n{len(report.warnings)} cảnh báo cần xem:")
        for w in report.warnings:
            print("  -", w)


if __name__ == "__main__":
    main()
