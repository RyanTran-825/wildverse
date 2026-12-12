"""Làm giàu nội dung cho một loài "stub" (mới có tên từ Catalogue of Life) khi có người mở trang.

Thứ tự lấy dữ liệu giống pipeline 38 loài (load_species.py), nhưng không cần file CSV:
  1. GBIF: mã loài, hạng IUCN, tên thường vi/en
  2. iNaturalist: tìm mã loài theo tên khoa học, lấy ảnh có giấy phép mở
  3. Wikidata: tên tiếng Việt chuẩn + liên kết Wikipedia
  4. Wikipedia: đoạn mô tả tóm tắt (vi, en)

Kết quả: status = 'published' nếu có mô tả, 'enriched' nếu đã thử mà nguồn chưa có gì
(để không gọi lại API mỗi lần có người xem).

Chạy nền: API gọi schedule() rồi run_enrichment() trong BackgroundTasks. Mỗi lúc chỉ làm một
loài (khóa _worker_lock) để không dồn dập gọi API của các nguồn.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.etl.http import CachedClient
from app.etl.load_species import (
    CACHE_DIR,
    LICENSES,
    LoadReport,
    add_name,
    get_or_create_source,
    link_source,
    load_images,
)
from app.etl.sources import (
    clean_vi_name,
    gbif_match,
    gbif_vernacular_names,
    inat_taxon_lookup,
    looks_scientific,
    vi_name_from_extract,
    wikidata_lookup,
    wikipedia_summary,
)
from app.models import ConservationAssessment, Species

log = logging.getLogger(__name__)

LICENSES.setdefault("Catalogue of Life", ("CC BY 4.0", "Catalogue of Life contributors"))

# Tên giới mà GBIF hiểu; giới khác (vd. virus theo cách xếp mới của COL) thì khớp không lọc giới
GBIF_KINGDOMS = {"Animalia", "Plantae", "Fungi", "Chromista", "Protozoa", "Bacteria", "Archaea"}


def enrich_species(db: Session, client: CachedClient, species: Species) -> LoadReport:
    report = LoadReport()
    name = species.scientific_name

    def has_preferred_vi() -> bool:
        return any(n.language == "vi" and n.is_preferred for n in species.names)

    if species.col_id:
        col_source = get_or_create_source(
            db, "Catalogue of Life", f"https://www.catalogueoflife.org/data/taxon/{species.col_id}"
        )
        link_source(db, species, col_source, "taxonomy")

    # 1. GBIF. Chỉ nhận khớp chính xác: khớp gần đúng dễ gán nhầm sang loài khác
    kingdom = species.kingdom if species.kingdom in GBIF_KINGDOMS else None
    taxon = gbif_match(client, name, kingdom)
    gbif_key: int | None = None
    if taxon and taxon.match_type == "EXACT" and not taxon.is_synonym:
        gbif_key = taxon.key
        taken = db.scalar(
            select(Species.id).where(Species.gbif_taxon_key == gbif_key, Species.id != species.id)
        )
        if species.gbif_taxon_key is None and not taken:
            species.gbif_taxon_key = gbif_key
        gbif_source = get_or_create_source(db, "GBIF", f"https://www.gbif.org/species/{gbif_key}")
        if taxon.iucn_code and not species.conservation:
            species.conservation.append(
                ConservationAssessment(category=taxon.iucn_code, source="IUCN via GBIF")
            )
            link_source(db, species, gbif_source, "conservation")
        for vname, lang in gbif_vernacular_names(client, gbif_key):
            if lang == "vi":
                if looks_scientific(vname):
                    continue
                vname = clean_vi_name(vname)
            add_name(species, vname, lang, "GBIF")

    # 2. iNaturalist: mã loài (để lấy ảnh)
    if species.inat_taxon_id is None:
        species.inat_taxon_id = inat_taxon_lookup(client, name)

    # 3. Wikidata
    entity = wikidata_lookup(client, gbif_key, name)
    wiki_titles: dict[str, str] = {}
    if entity is not None:
        species.wikidata_id = entity.qid
        wiki_titles = entity.wiki_titles
        label_vi = entity.labels.get("vi")
        if label_vi and not looks_scientific(label_vi) and not has_preferred_vi():
            wd_source = get_or_create_source(
                db, "Wikidata", f"https://www.wikidata.org/wiki/{entity.qid}"
            )
            add_name(species, clean_vi_name(label_vi), "vi", "Wikidata", preferred=True)
            link_source(db, species, wd_source, "common_name_vi")

    # 4. Wikipedia
    for lang in ("vi", "en"):
        summary = wikipedia_summary(client, lang, wiki_titles.get(lang) or name)
        if summary is None:
            continue
        setattr(species, f"description_{lang}", summary.extract)
        setattr(species, f"wikipedia_url_{lang}", summary.url)
        wp_source = get_or_create_source(db, "Wikipedia", summary.url)
        link_source(db, species, wp_source, f"description_{lang}")
        if lang == "vi" and not has_preferred_vi():
            guessed = vi_name_from_extract(summary.extract, name)
            if guessed:
                add_name(species, clean_vi_name(guessed), "vi", "Wikipedia", preferred=True)
                link_source(db, species, wp_source, "common_name_vi")

    load_images(db, client, species, report)

    species.status = (
        "published" if (species.description_vi or species.description_en) else "enriched"
    )
    db.commit()
    return report


# ---------------------------------------------------------------- chạy nền

_worker_lock = threading.Lock()  # mỗi lúc làm một loài
_state_lock = threading.Lock()
_pending: set[uuid.UUID] = set()
_failed_at: dict[uuid.UUID, float] = {}
RETRY_AFTER_S = 600  # lỗi (mạng, API) thì 10 phút sau mới thử lại loài đó
_client: CachedClient | None = None


def default_client() -> CachedClient:
    global _client
    if _client is None:
        _client = CachedClient(CACHE_DIR, min_interval=0.5)
    return _client


def schedule(species_id: uuid.UUID) -> bool:
    """Đánh dấu loài cần làm giàu. False nếu đang làm, hoặc vừa lỗi chưa đến lúc thử lại."""
    with _state_lock:
        if species_id in _pending:
            return False
        if time.monotonic() - _failed_at.get(species_id, -RETRY_AFTER_S) < RETRY_AFTER_S:
            return False
        _pending.add(species_id)
        return True


def run_enrichment(
    species_id: uuid.UUID,
    session_factory: Callable[[], Session],
    client_factory: Callable[[], CachedClient] = default_client,
) -> None:
    try:
        with _worker_lock, session_factory() as db:
            species = db.get(Species, species_id)
            if species is not None and species.status == "stub":
                started = time.monotonic()
                enrich_species(db, client_factory(), species)
                log.info(
                    "Làm giàu %s -> %s (%.1fs)",
                    species.scientific_name,
                    species.status,
                    time.monotonic() - started,
                )
    except Exception:
        log.exception("Làm giàu loài %s thất bại", species_id)
        with _state_lock:
            _failed_at[species_id] = time.monotonic()
    finally:
        with _state_lock:
            _pending.discard(species_id)
