"""API bách khoa: danh sách loài (tìm kiếm, lọc, phân trang), thống kê và chi tiết một loài.

Bảng species có khoảng 2,3 triệu loài (tầng tên từ Catalogue of Life), nên:
- đếm kết quả chỉ tới COUNT_CAP rồi dừng (đếm hết hàng triệu dòng mỗi request quá chậm);
- sắp xếp theo index ix_species_listing: loài đã có nội dung lên trước, rồi theo tên;
- trang của loài "stub" (mới có tên) kích hoạt làm giàu nội dung chạy nền.
"""

import time
import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import case, func, literal_column, select, union
from sqlalchemy.orm import Session, selectinload

from app.db.session import SessionLocal, get_db
from app.etl import enrich
from app.models import ConservationAssessment, Species, SpeciesName, SpeciesSource
from app.schemas.species import (
    ImageOut,
    NameOut,
    SourceOut,
    SpeciesDetail,
    SpeciesList,
    SpeciesStats,
    SpeciesSummary,
    Taxonomy,
)

router = APIRouter(prefix="/api/v1/species", tags=["species"])

DbSession = Annotated[Session, Depends(get_db)]

VISIBLE = ("published", "enriched", "stub")
COUNT_CAP = 10_000
# Viết đúng như biểu thức trong index ix_species_listing để Postgres dùng được index đó
NOT_PUBLISHED_FIRST = literal_column("species.status <> 'published'")

ENVIRONMENTS = ("marine", "brackish", "freshwater", "terrestrial")
SORTS = ("default", "name", "name_desc", "threat")
# Mức nguy cấp theo IUCN, nặng nhất trước (EW: tuyệt chủng ngoài tự nhiên)
THREAT_ORDER = ["EX", "EW", "CR", "EN", "VU", "NT", "LC", "DD"]


def preferred_name(species: Species, language: str) -> str | None:
    names = [n for n in species.names if n.language == language and not n.is_synonym]
    preferred = [n for n in names if n.is_preferred]
    chosen = (preferred or names or [None])[0]
    return chosen.name if chosen else None


def conservation_status(species: Species) -> str | None:
    return species.conservation[0].category if species.conservation else None


def to_summary(species: Species) -> SpeciesSummary:
    return SpeciesSummary(
        slug=species.slug,
        scientific_name=species.scientific_name,
        common_name_vi=preferred_name(species, "vi"),
        common_name_en=preferred_name(species, "en"),
        animal_group=species.animal_group,
        kingdom=species.kingdom,
        status=species.status,
        family=species.family,
        environment=species.environment,
        conservation_status=conservation_status(species),
        is_cv_supported=species.is_cv_supported,
        gbif_taxon_key=species.gbif_taxon_key,
        primary_image=ImageOut.model_validate(species.images[0]) if species.images else None,
    )


def get_enrichment_runner() -> Callable[[uuid.UUID], None]:
    """Hàm đưa một loài vào hàng làm giàu (trả về ngay). Dependency: test thay bằng bản giả."""
    return lambda species_id: enrich.submit(species_id, SessionLocal)


def get_translation_runner() -> Callable[[uuid.UUID], None]:
    """Hàm đưa một loài vào hàng dịch sang tiếng Việt (trả về ngay). Test thay bằng bản giả."""
    return lambda species_id: enrich.submit_translation(species_id, SessionLocal)


def get_cover_runner() -> Callable[[uuid.UUID], None]:
    """Hàm đưa một loài vào hàng lấy ảnh bìa (trả về ngay). Dependency: test thay bằng bản giả."""
    return lambda species_id: enrich.submit_cover(species_id, SessionLocal)


@router.get("", response_model=SpeciesList)
def list_species(
    db: DbSession,
    background: BackgroundTasks,
    cover_runner: Annotated[Callable[[uuid.UUID], None], Depends(get_cover_runner)],
    q: Annotated[
        str | None, Query(max_length=100, description="Tên khoa học hoặc tên thường")
    ] = None,
    group: Annotated[str | None, Query(description="Mammals, Birds, Plants, Fungi, ...")] = None,
    kingdom: Annotated[str | None, Query(description="Animalia, Plantae, Fungi, ...")] = None,
    env: Annotated[
        str | None,
        Query(pattern="^(marine|brackish|freshwater|terrestrial)$", description="Môi trường sống"),
    ] = None,
    sort: Annotated[
        str,
        Query(
            pattern="^(default|name|name_desc|threat)$",
            description="default: loài có nội dung trước · name / name_desc: theo tên · "
            "threat: nguy cấp nhất trước (chỉ loài đã có đánh giá IUCN)",
        ),
    ] = "default",
    slugs: Annotated[
        str | None,
        Query(max_length=1000, description="Chỉ lấy các loài này: slug cách nhau bởi dấu phẩy"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> SpeciesList:
    stmt = select(Species).where(Species.status.in_(VISIBLE))
    if group:
        stmt = stmt.where(Species.animal_group == group)
    if kingdom:
        stmt = stmt.where(Species.kingdom == kingdom)
    if slugs:
        # Danh sách chọn sẵn (vd. 6 loài trên cây ở trang chủ), không phụ thuộc thứ tự mặc định
        wanted = [s.strip() for s in slugs.split(",") if s.strip()][:100]
        stmt = stmt.where(Species.slug.in_(wanted))

    if env:
        stmt = stmt.where(Species.environment.contains([env]))  # dùng index GIN

    # Thường sắp xếp theo đúng biểu thức trong index (ix_species_listing, index tên): Postgres đi
    # theo thứ tự index, gặp đủ 24 dòng khớp là dừng. Nhưng môi trường kèm thêm một bộ lọc khác
    # có thể rất hiếm (vd. thú + trên cạn: ~130 loài trong 2,3 triệu): đi theo index nghĩa là quét
    # gần hết bảng (5-6 giây). Khi đó dùng biểu thức không trùng index (COLLATE "C": cùng thứ tự
    # với tên Latin) để Postgres lọc trước bằng index rồi mới sắp xếp vài trăm dòng còn lại.
    # Lọc riêng môi trường thì không: hàng trăm nghìn dòng khớp, đi theo index nhanh hơn.
    rare = bool(env and (group or kingdom or (q or "").strip()))
    name = Species.scientific_name.collate("C") if rare else Species.scientific_name
    first = literal_column("(species.status <> 'published')::int") if rare else NOT_PUBLISHED_FIRST
    order_by = {
        "default": [first, name],
        "name": [name],
        "name_desc": [name.desc()],
        "threat": [name],
    }[sort]
    if sort == "threat":
        # Mức nguy cấp nặng nhất của mỗi loài (một loài có thể có đánh giá từ nhiều nguồn)
        rank = case(
            {code: i for i, code in enumerate(THREAT_ORDER)},
            value=ConservationAssessment.category,
            else_=len(THREAT_ORDER),
        )
        threat = (
            select(ConservationAssessment.species_id, func.min(rank).label("threat_rank"))
            .group_by(ConservationAssessment.species_id)
            .subquery()
        )
        stmt = stmt.join(threat, threat.c.species_id == Species.id)
        order_by.insert(0, threat.c.threat_rank)
    query = (q or "").strip()
    if query:
        if len(query) < 3:
            # Index trigram cần ít nhất 3 ký tự; từ khóa ngắn ("Hổ") thì tìm tên khớp chính xác
            lowered = query.lower()
            matching_ids = union(
                select(Species.id).where(func.lower(Species.scientific_name) == lowered),
                select(SpeciesName.species_id).where(func.lower(SpeciesName.name) == lowered),
            )
        else:
            pattern = f"%{query}%"
            # Tìm trong tên khoa học và tên thường; index trigram giúp ILIKE '%...%' chạy nhanh
            matching_ids = union(
                select(Species.id).where(Species.scientific_name.ilike(pattern)),
                select(SpeciesName.species_id).where(SpeciesName.name.ilike(pattern)),
            )
        stmt = stmt.where(Species.id.in_(matching_ids))
        # Tên khớp chính xác lên đầu ("Panthera tigris" trước "Panthera tigris altaica")
        order_by.insert(0, (func.lower(Species.scientific_name) == query.lower()).desc())

    counted = (
        db.scalar(
            select(func.count()).select_from(
                stmt.with_only_columns(Species.id).limit(COUNT_CAP + 1).subquery()
            )
        )
        or 0
    )
    rows = db.scalars(
        stmt.options(
            selectinload(Species.names),
            selectinload(Species.conservation),
            selectinload(Species.images),
        )
        .order_by(*order_by)
        .limit(limit)
        .offset(offset)
    ).all()
    # Loài "chỉ có tên" trên trang này chưa có ảnh: lấy ảnh bìa chạy nền (một lệnh gọi mỗi loài),
    # trang danh sách tự làm mới để ảnh hiện ra. Nội dung đầy đủ lấy khi có người mở trang loài.
    for species in rows:
        if not species.images and enrich.schedule_cover(species.id):
            background.add_task(cover_runner, species.id)

    return SpeciesList(
        items=[to_summary(s) for s in rows],
        total=min(counted, COUNT_CAP),
        total_capped=counted > COUNT_CAP,
        limit=limit,
        offset=offset,
    )


_stats_cache: tuple[float, SpeciesStats] | None = None
STATS_TTL_S = 3600


@router.get("/stats", response_model=SpeciesStats)
def species_stats(db: DbSession) -> SpeciesStats:
    """Tổng số loài và số loài theo nhóm (đếm hàng triệu dòng mất ~1 giây nên cache 1 giờ)."""
    global _stats_cache
    if _stats_cache and time.monotonic() - _stats_cache[0] < STATS_TTL_S:
        return _stats_cache[1]
    rows = db.execute(
        select(Species.animal_group, func.count())
        .where(Species.status.in_(VISIBLE))
        .group_by(Species.animal_group)
    ).all()
    by_group: dict[str, int] = {}
    for group, n in rows:
        by_group[group or "Other"] = by_group.get(group or "Other", 0) + n
    stats = SpeciesStats(total=sum(by_group.values()), by_group=by_group)
    _stats_cache = (time.monotonic(), stats)
    return stats


@router.get("/{slug}", response_model=SpeciesDetail)
def get_species(
    slug: str,
    db: DbSession,
    background: BackgroundTasks,
    runner: Annotated[Callable[[uuid.UUID], None], Depends(get_enrichment_runner)],
    translator: Annotated[Callable[[uuid.UUID], None], Depends(get_translation_runner)],
    lang: Annotated[
        str | None, Query(pattern="^(vi|en)$", description="Ngôn ngữ trang đang xem")
    ] = None,
) -> SpeciesDetail:
    species = db.scalar(
        select(Species)
        .where(Species.slug == slug, Species.status.in_(VISIBLE))
        .options(
            selectinload(Species.names),
            selectinload(Species.conservation),
            selectinload(Species.images),
            selectinload(Species.sources).selectinload(SpeciesSource.data_source),
        )
    )
    if species is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy loài")

    # Loài chỉ có tên (hoặc chưa có toàn văn Wikipedia): lấy nội dung sau khi đã trả response
    pending = enrich.needs_work(species)
    if pending and lang == "vi":
        enrich.request_translation_after_enrichment(species.id)  # dịch ngay khi lấy xong nội dung
    if pending and enrich.schedule(species.id):
        background.add_task(runner, species.id)
    # Trang tiếng Việt mà loài thiếu bài tiếng Việt: dịch bài tiếng Anh (sau khi đã có bài đó)
    if (
        lang == "vi"
        and not pending
        and enrich.needs_translation(species)
        and enrich.schedule_translation(species.id)
    ):
        background.add_task(translator, species.id)

    summary = to_summary(species)
    return SpeciesDetail(
        **summary.model_dump(),
        authorship=species.authorship,
        col_id=species.col_id,
        taxonomy=Taxonomy.model_validate(species, from_attributes=True),
        description_vi=species.description_vi,
        description_en=species.description_en,
        wikipedia_url_vi=species.wikipedia_url_vi,
        wikipedia_url_en=species.wikipedia_url_en,
        article_vi=species.article_vi,
        article_en=species.article_en,
        article_pending=pending,
        article_vi_ai=species.article_vi_ai,
        description_vi_ai=species.description_vi_ai,
        translation_model=species.translation_model,
        translation_pending=enrich.translation_pending(species.id),
        inat_taxon_id=species.inat_taxon_id,
        wikidata_id=species.wikidata_id,
        names=[NameOut.model_validate(n) for n in species.names],
        images=[ImageOut.model_validate(i) for i in species.images],
        sources=[
            SourceOut(
                field=s.field,
                provider=s.data_source.provider,
                url=s.data_source.url,
                license=s.data_source.license,
                attribution=s.data_source.attribution,
            )
            for s in sorted(species.sources, key=lambda s: s.field)
        ],
    )
