"""Làm giàu nội dung cho một loài khi có người mở trang (hoặc khi loài hiện trong kết quả tìm).

Nguồn: GBIF (mã loài, IUCN, tên thường), iNaturalist (ảnh đại diện + ảnh từ các quan sát),
Wikidata (tên tiếng Việt, liên kết Wikipedia), Wikipedia (tóm tắt + toàn văn bài theo mục).

Cho nhanh:
- Hai chuỗi gọi mạng chạy SONG SONG: (GBIF -> Wikidata -> Wikipedia vi/en) và
  (iNaturalist -> ảnh). Wikipedia tiếng Việt và tiếng Anh cũng gọi song song.
  CachedClient giãn cách theo từng máy chủ nên gọi song song vẫn lịch sự với nguồn.
- Tối đa 3 loài được làm cùng lúc (thread pool); hàng đợi có giới hạn để không dồn ứ.
- Ghi vào database chỉ ở luồng chính của tác vụ (Session của SQLAlchemy không dùng chung
  giữa các luồng được).

content_version: mỗi lần nâng cấp cách lấy nội dung (vd. thêm toàn văn, thêm ảnh), tăng
CONTENT_VERSION; loài có bản cũ sẽ được làm mới khi có người xem.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.etl.http import CachedClient
from app.etl.load_species import (
    CACHE_DIR,
    LICENSES,
    LoadReport,
    add_name,
    fetch_photos,
    get_or_create_source,
    link_source,
    save_images,
)
from app.etl.sources import (
    GbifTaxon,
    InatPhoto,
    WikidataEntity,
    WikipediaSummary,
    clean_vi_name,
    commons_photo,
    gbif_match,
    gbif_vernacular_names,
    inat_observation_photos,
    inat_taxon_lookup,
    inat_taxon_match,
    looks_scientific,
    phylopic_silhouette,
    title_from_url,
    vi_name_from_extract,
    wikidata_image,
    wikidata_lookup,
    wikipedia_article,
    wikipedia_summary,
)
from app.etl.translate import (
    ModelCaller,
    default_caller,
    translate_article,
    translation_enabled,
)
from app.models import ConservationAssessment, Species

log = logging.getLogger(__name__)

LICENSES.setdefault("Catalogue of Life", ("CC BY 4.0", "Catalogue of Life contributors"))

# 1: tóm tắt Wikipedia + 6 ảnh · 2: toàn văn bài theo mục + tới 24 ảnh từ các quan sát
# 3: ảnh dự phòng (quan sát iNaturalist khi ảnh đại diện giữ bản quyền, Wikimedia Commons)
CONTENT_VERSION = 3
FULL_TEXT_VERSION = 2  # bản cũ hơn thì phải lấy lại cả bài; bản 2 chỉ cần lấy lại nếu thiếu ảnh

# Tên giới mà GBIF hiểu; giới khác (vd. virus theo cách xếp mới của COL) thì khớp không lọc giới
GBIF_KINGDOMS = {"Animalia", "Plantae", "Fungi", "Chromista", "Protozoa", "Bacteria", "Archaea"}
LANGS = ("vi", "en")


@dataclass
class Fetched:
    """Mọi thứ lấy được từ mạng cho một loài, trước khi ghi vào database."""

    taxon: GbifTaxon | None = None
    vernacular: list[tuple[str, str]] = field(default_factory=list)
    entity: WikidataEntity | None = None
    summaries: dict[str, WikipediaSummary] = field(default_factory=dict)
    articles: dict[str, list[dict] | None] = field(default_factory=dict)
    inat_id: int | None = None
    photos: list[InatPhoto] = field(default_factory=list)

    @property
    def gbif_key(self) -> int | None:
        t = self.taxon
        return t.key if t and t.match_type == "EXACT" and not t.is_synonym else None


def _wikipedia(client: CachedClient, titles: dict[str, str], name: str, out: Fetched) -> None:
    """Tóm tắt + toàn văn của từng ngôn ngữ, hai ngôn ngữ chạy song song."""

    def one(lang: str) -> tuple[str, WikipediaSummary | None, list[dict] | None]:
        summary = wikipedia_summary(client, lang, titles.get(lang) or name)
        article = wikipedia_article(client, lang, title_from_url(summary.url)) if summary else None
        return lang, summary, article

    with ThreadPoolExecutor(len(LANGS)) as pool:
        for lang, summary, article in pool.map(one, LANGS):
            if summary:
                out.summaries[lang] = summary
            out.articles[lang] = article


FEW_PHOTOS = 3  # ít hơn số này thì bổ sung ảnh chính của loài trên Wikimedia Commons


def commons_fallback(
    client: CachedClient, name: str, entity: WikidataEntity | None = None
) -> InatPhoto | None:
    """Ảnh chính của loài trên Wikimedia Commons (thuộc tính P18 của Wikidata).

    Dùng khi iNaturalist không có ảnh giấy phép mở: thường là loài hiếm hoặc đã tuyệt chủng,
    ảnh trên Commons nhiều khi là tranh minh họa cổ thuộc phạm vi công cộng.
    """
    entity = entity or wikidata_lookup(client, None, name)
    filename = wikidata_image(client, entity.qid) if entity else None
    return commons_photo(client, filename) if filename else None


def _add_commons(client: CachedClient, name: str, got: Fetched) -> None:
    if len(got.photos) >= FEW_PHOTOS:
        return
    photo = commons_fallback(client, name, got.entity)
    if photo and all(p.source_url != photo.source_url for p in got.photos):
        got.photos.append(photo)


def _gbif_kingdom(kingdom: str | None) -> str | None:
    return kingdom if kingdom in GBIF_KINGDOMS else None


def silhouette_fallback(
    client: CachedClient, species: Species, taxon: GbifTaxon | None = None
) -> InatPhoto | None:
    """Không có ảnh chụp nào: hình bóng minh họa từ PhyloPic (của loài, hoặc chi/họ gần nhất).

    GBIF chưa biết mọi loài (nhất là loài mới mô tả): khi tên loài chỉ khớp tới bậc quá chung,
    thử lần lượt tên chi, họ, bộ, lớp lấy từ Catalogue of Life.
    """
    kingdom = _gbif_kingdom(species.kingdom)
    if taxon is None:
        taxon = gbif_match(client, species.scientific_name, kingdom)
    higher = (species.genus, species.family, species.order_name, species.class_name)
    candidates = iter([name for name in higher if name])
    while not (taxon and taxon.lineage):  # lineage rỗng: chỉ khớp tới giới/ngành, quá chung
        name = next(candidates, None)
        if name is None:
            return None
        taxon = gbif_match(client, name, kingdom)
    return phylopic_silhouette(client, taxon.lineage, str(species.id))


def _add_silhouette(client: CachedClient, species: Species, got: Fetched) -> None:
    if got.photos:
        return
    photo = silhouette_fallback(client, species, got.taxon)
    if photo:
        got.photos.append(photo)


def fetch_all(client: CachedClient, name: str, kingdom: str | None, inat_id: int | None) -> Fetched:
    out = Fetched()

    def gbif_and_wiki() -> None:
        out.taxon = gbif_match(client, name, _gbif_kingdom(kingdom))
        key = out.gbif_key
        with ThreadPoolExecutor(2) as pool:
            vernacular = pool.submit(gbif_vernacular_names, client, key) if key else None
            entity = pool.submit(wikidata_lookup, client, key, name)
            out.entity = entity.result()
            out.vernacular = vernacular.result() if vernacular else []
        _wikipedia(client, out.entity.wiki_titles if out.entity else {}, name, out)

    def inat() -> None:
        out.inat_id = inat_id or inat_taxon_lookup(client, name)
        out.photos = fetch_photos(client, out.inat_id)

    with ThreadPoolExecutor(2) as pool:
        for task in [pool.submit(gbif_and_wiki), pool.submit(inat)]:
            task.result()  # lỗi ở luồng con được ném lại ở đây
    _add_commons(client, name, out)
    return out


def enrich_species(db: Session, client: CachedClient, species: Species) -> LoadReport:
    """Loài chỉ có tên -> đủ nội dung. Đọc mạng song song, ghi DB ở luồng hiện tại."""
    report = LoadReport()
    name = species.scientific_name
    got = fetch_all(client, name, species.kingdom, species.inat_taxon_id)
    _add_silhouette(client, species, got)

    def has_preferred_vi() -> bool:
        return any(n.language == "vi" and n.is_preferred for n in species.names)

    if species.col_id:
        col_source = get_or_create_source(
            db, "Catalogue of Life", f"https://www.catalogueoflife.org/data/taxon/{species.col_id}"
        )
        link_source(db, species, col_source, "taxonomy")

    # GBIF: chỉ nhận khớp chính xác (khớp gần đúng dễ gán nhầm sang loài khác)
    if got.gbif_key:
        taken = db.scalar(
            select(Species.id).where(
                Species.gbif_taxon_key == got.gbif_key, Species.id != species.id
            )
        )
        if species.gbif_taxon_key is None and not taken:
            species.gbif_taxon_key = got.gbif_key
        gbif_source = get_or_create_source(
            db, "GBIF", f"https://www.gbif.org/species/{got.gbif_key}"
        )
        if got.taxon and got.taxon.iucn_code and not species.conservation:
            species.conservation.append(
                ConservationAssessment(category=got.taxon.iucn_code, source="IUCN via GBIF")
            )
            link_source(db, species, gbif_source, "conservation")
        for vname, lang in got.vernacular:
            if lang == "vi":
                if looks_scientific(vname):
                    continue
                vname = clean_vi_name(vname)
            add_name(species, vname, lang, "GBIF")

    if got.entity is not None:
        species.wikidata_id = got.entity.qid
        label_vi = got.entity.labels.get("vi")
        if label_vi and not looks_scientific(label_vi) and not has_preferred_vi():
            wd_source = get_or_create_source(
                db, "Wikidata", f"https://www.wikidata.org/wiki/{got.entity.qid}"
            )
            add_name(species, clean_vi_name(label_vi), "vi", "Wikidata", preferred=True)
            link_source(db, species, wd_source, "common_name_vi")

    for lang in LANGS:
        summary = got.summaries.get(lang)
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
    _apply_articles(species, got)

    species.inat_taxon_id = got.inat_id
    save_images(db, species, got.photos, report)

    species.status = (
        "published" if (species.description_vi or species.description_en) else "enriched"
    )
    species.content_version = CONTENT_VERSION
    db.commit()
    return report


def _apply_articles(species: Species, got: Fetched) -> None:
    for lang in LANGS:
        setattr(species, f"article_{lang}", got.articles.get(lang))
    species.article_fetched_at = datetime.now(UTC)


def refresh_content(db: Session, client: CachedClient, species: Species) -> None:
    """Loài đã có nội dung theo cách lấy cũ: chỉ lấy lại toàn văn bài và bộ ảnh."""
    urls = {lang: getattr(species, f"wikipedia_url_{lang}") for lang in LANGS}
    name, inat_id = species.scientific_name, species.inat_taxon_id
    got = Fetched()

    def articles() -> None:
        def one(lang: str) -> tuple[str, list[dict] | None]:
            url = urls[lang]
            return lang, wikipedia_article(client, lang, title_from_url(url)) if url else None

        with ThreadPoolExecutor(len(LANGS)) as pool:
            got.articles.update(pool.map(one, LANGS))

    def photos() -> None:
        got.inat_id = inat_id or inat_taxon_lookup(client, name)
        got.photos = fetch_photos(client, got.inat_id)

    with ThreadPoolExecutor(2) as pool:
        for task in [pool.submit(articles), pool.submit(photos)]:
            task.result()
    _add_commons(client, name, got)
    _add_silhouette(client, species, got)

    _apply_articles(species, got)
    species.inat_taxon_id = got.inat_id
    save_images(db, species, got.photos, LoadReport())
    species.content_version = CONTENT_VERSION
    db.commit()


def needs_work(species: Species) -> bool:
    """Loài chỉ có tên, hoặc có nội dung lấy theo cách cũ (thiếu toàn văn, hoặc không có ảnh)."""
    if species.status == "stub":
        return True
    if species.status not in ("published", "enriched"):
        return False
    version = species.content_version or 0
    return version < FULL_TEXT_VERSION or (version < CONTENT_VERSION and not species.images)


# ---------------------------------------------------------------- chạy nền

MAX_WORKERS = 4  # số loài làm cùng lúc
MAX_PENDING = 40  # hàng đợi đầy thì bỏ qua yêu cầu mới (người xem mở lại trang sẽ xếp lại)
RETRY_AFTER_S = 600  # lỗi (mạng, API) thì 10 phút sau mới thử lại loài đó

_executor = ThreadPoolExecutor(MAX_WORKERS, thread_name_prefix="enrich")
_state_lock = threading.Lock()
_pending: set[uuid.UUID] = set()
_failed_at: dict[uuid.UUID, float] = {}
_client: CachedClient | None = None


def default_client() -> CachedClient:
    global _client
    if _client is None:
        _client = CachedClient(CACHE_DIR, min_interval=0.3)
    return _client


def schedule(species_id: uuid.UUID) -> bool:
    """Đánh dấu loài cần làm. False nếu đang làm, hàng đợi đầy, hoặc vừa lỗi."""
    with _state_lock:
        if species_id in _pending or len(_pending) >= MAX_PENDING:
            return False
        if time.monotonic() - _failed_at.get(species_id, -RETRY_AFTER_S) < RETRY_AFTER_S:
            return False
        _pending.add(species_id)
        return True


def submit(species_id: uuid.UUID, session_factory: Callable[[], Session]) -> None:
    """Đưa vào thread pool rồi trả về ngay (không giữ request hay tác vụ nền khác)."""
    _executor.submit(run_enrichment, species_id, session_factory)


# ---------------------------------------------------------------- ảnh bìa cho trang danh sách
#
# Làm giàu đầy đủ một loài mất vài giây đến vài chục giây (bài Wikipedia, 24 ảnh...). Thẻ trong
# trang danh sách chỉ cần một ảnh bìa: lấy riêng bằng MỘT lệnh gọi iNaturalist, nhanh hơn nhiều.
# Loài vẫn là "stub"; nội dung đầy đủ được lấy khi có người mở trang của nó.

COVER_WORKERS = 3
_cover_executor = ThreadPoolExecutor(COVER_WORKERS, thread_name_prefix="cover")
_cover_tried: set[uuid.UUID] = set()  # đã thử (kể cả không có ảnh): không thử lại trong phiên chạy


def add_cover(db: Session, client: CachedClient, species: Species) -> bool:
    """Gắn một ảnh bìa cho loài chưa có ảnh. True nếu có ảnh mới.

    Thử lần lượt, dừng ở nguồn đầu tiên có ảnh giấy phép mở:
    ảnh đại diện iNaturalist -> ảnh từ một quan sát iNaturalist -> ảnh chính trên Wikimedia Commons
    -> hình bóng minh họa PhyloPic (của loài hoặc chi/họ gần nhất).
    (Ảnh đại diện trên iNaturalist hay là ảnh giữ bản quyền dù loài có hàng nghìn ảnh mở khác.)
    """
    if species.images:
        return False
    name = species.scientific_name
    inat_id, photo = inat_taxon_match(client, name)
    if inat_id and not species.inat_taxon_id:
        species.inat_taxon_id = inat_id
    if not photo and inat_id:
        # Thứ tự mặc định: nhanh hơn nhiều so với xếp theo bình chọn, đủ tốt cho một ảnh bìa
        found = inat_observation_photos(client, inat_id, limit=1, order_by="id")
        photo = found[0] if found else None
    if not photo:
        photo = commons_fallback(client, name)
    if not photo:
        photo = silhouette_fallback(client, species)
    if photo:
        save_images(db, species, [photo], LoadReport())
    db.commit()
    return bool(species.images)


def schedule_cover(species_id: uuid.UUID) -> bool:
    """Như schedule(), nhưng mỗi loài chỉ thử lấy ảnh bìa một lần."""
    with _state_lock:
        if species_id in _cover_tried:
            return False
        if len(_cover_tried) > 100_000:  # giữ bộ nhớ có giới hạn
            _cover_tried.clear()
    if not schedule(species_id):
        return False
    with _state_lock:
        _cover_tried.add(species_id)
    return True


def submit_cover(species_id: uuid.UUID, session_factory: Callable[[], Session]) -> None:
    _cover_executor.submit(run_cover, species_id, session_factory)


def run_cover(
    species_id: uuid.UUID,
    session_factory: Callable[[], Session],
    client_factory: Callable[[], CachedClient] = default_client,
) -> None:
    try:
        with session_factory() as db:
            species = db.get(Species, species_id)
            if species is not None and not species.images:
                add_cover(db, client_factory(), species)
    except Exception:
        log.exception("Lấy ảnh bìa loài %s thất bại", species_id)
    finally:
        with _state_lock:
            _pending.discard(species_id)


def run_enrichment(
    species_id: uuid.UUID,
    session_factory: Callable[[], Session],
    client_factory: Callable[[], CachedClient] = default_client,
) -> None:
    try:
        with session_factory() as db:
            species = db.get(Species, species_id)
            if species is not None and needs_work(species):
                started = time.monotonic()
                if species.status == "stub":
                    enrich_species(db, client_factory(), species)
                else:
                    refresh_content(db, client_factory(), species)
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
            translate_next = species_id in _translate_after_enrich
            _translate_after_enrich.discard(species_id)
    if translate_next:
        _start_translation_if_needed(species_id, session_factory)


def _start_translation_if_needed(
    species_id: uuid.UUID, session_factory: Callable[[], Session]
) -> None:
    with session_factory() as db:
        species = db.get(Species, species_id)
        wanted = species is not None and needs_translation(species)
    if wanted and schedule_translation(species_id):
        submit_translation(species_id, session_factory)


# ---------------------------------------------------------------- dịch sang tiếng Việt (AI)
#
# Loài chưa có bài tiếng Việt (hoặc bài tiếng Việt quá ngắn so với bản tiếng Anh): dịch bài tiếng
# Anh bằng AI (Gemini hoặc Claude, xem app/etl/translate.py), chạy nền khi có người mở trang
# tiếng Việt của loài. Kết quả lưu ở cột riêng.

TRANSLATE_WORKERS = 2
MIN_EN_CHARS = 200  # bài tiếng Anh quá ngắn thì không đáng gọi mô hình
_translate_executor = ThreadPoolExecutor(TRANSLATE_WORKERS, thread_name_prefix="translate")
_translating: set[uuid.UUID] = set()
_translate_failed_at: dict[uuid.UUID, float] = {}
_translate_budget: dict[str, int] = {}  # ngày (YYYY-MM-DD) -> số bài đã dịch
# Loài được mở ở trang tiếng Việt khi còn đang lấy nội dung: dịch ngay khi lấy xong,
# không đợi trang hỏi lại
_translate_after_enrich: set[uuid.UUID] = set()


def request_translation_after_enrichment(species_id: uuid.UUID) -> None:
    if translation_enabled():
        with _state_lock:
            _translate_after_enrich.add(species_id)


def _content_length(article: list | None, description: str | None) -> int:
    if article:
        return sum(len(s.get("title", "")) + len(s.get("text", "")) for s in article)
    return len(description or "")


def needs_translation(species: Species) -> bool:
    """Có bài tiếng Anh đủ dài, chưa có bản dịch, và nội dung tiếng Việt thiếu hoặc quá ngắn."""
    # translated_at chỉ có khi dịch XONG; đang có bản dịch một phần (phần đầu) thì vẫn cần dịch
    if not translation_enabled() or species.translated_at:
        return False
    en = _content_length(species.article_en, species.description_en)
    vi = _content_length(species.article_vi, species.description_vi)
    return en >= MIN_EN_CHARS and vi * 3 < en


def translation_pending(species_id: uuid.UUID) -> bool:
    with _state_lock:
        return species_id in _translating


def schedule_translation(species_id: uuid.UUID) -> bool:
    """False nếu đang dịch, vừa lỗi, hoặc đã hết hạn mức dịch trong ngày."""
    today = datetime.now(UTC).date().isoformat()
    limit = get_settings().translate_daily_limit
    with _state_lock:
        if species_id in _translating:
            return False
        if time.monotonic() - _translate_failed_at.get(species_id, -RETRY_AFTER_S) < RETRY_AFTER_S:
            return False
        if _translate_budget.get(today, 0) >= limit:
            return False
        if today not in _translate_budget:
            _translate_budget.clear()  # sang ngày mới: đếm lại
        _translate_budget[today] = _translate_budget.get(today, 0) + 1
        _translating.add(species_id)
        return True


def submit_translation(species_id: uuid.UUID, session_factory: Callable[[], Session]) -> None:
    _translate_executor.submit(run_translation, species_id, session_factory)


def run_translation(
    species_id: uuid.UUID,
    session_factory: Callable[[], Session],
    caller: tuple[ModelCaller, str] | None = None,
) -> None:
    try:
        with session_factory() as db:
            species = db.get(Species, species_id)
            if species is None or not needs_translation(species):
                return
            call, model = caller or default_caller()
            started = time.monotonic()

            def show_first_part(description: str | None, sections: list[dict]) -> None:
                species.article_vi_ai = sections  # chưa đặt translated_at: vẫn đang dịch
                species.description_vi_ai = description
                species.translation_model = model
                db.commit()
                log.info("Đã có phần đầu bản dịch %s", species.scientific_name)

            result = translate_article(
                call,
                model,
                species.scientific_name,
                [n.name for n in species.names if n.language == "vi"],
                species.description_en,
                species.article_en,
                on_first=show_first_part,
            )
            species.article_vi_ai = result.sections
            species.description_vi_ai = result.description
            species.translation_model = result.model
            species.translated_at = datetime.now(UTC)
            db.commit()
            log.info(
                "Dịch %s sang tiếng Việt bằng %s (%.1fs)",
                species.scientific_name,
                model,
                time.monotonic() - started,
            )
    except Exception:
        log.exception("Dịch loài %s thất bại", species_id)
        with _state_lock:
            _translate_failed_at[species_id] = time.monotonic()
    finally:
        with _state_lock:
            _translating.discard(species_id)
