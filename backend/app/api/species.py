"""API bách khoa: danh sách loài (có tìm kiếm, lọc, phân trang) và chi tiết một loài."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models import Species, SpeciesName, SpeciesSource
from app.schemas.species import (
    ImageOut,
    NameOut,
    SourceOut,
    SpeciesDetail,
    SpeciesList,
    SpeciesSummary,
    Taxonomy,
)

router = APIRouter(prefix="/api/v1/species", tags=["species"])

DbSession = Annotated[Session, Depends(get_db)]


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
        family=species.family,
        conservation_status=conservation_status(species),
        is_cv_supported=species.is_cv_supported,
        gbif_taxon_key=species.gbif_taxon_key,
        primary_image=ImageOut.model_validate(species.images[0]) if species.images else None,
    )


@router.get("", response_model=SpeciesList)
def list_species(
    db: DbSession,
    q: Annotated[
        str | None, Query(max_length=100, description="Tên khoa học hoặc tên thường")
    ] = None,
    group: Annotated[str | None, Query(description="Birds, Mammals, Reptiles, ...")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SpeciesList:
    stmt = select(Species).where(Species.status == "published")
    if group:
        stmt = stmt.where(Species.animal_group == group)
    if q:
        pattern = f"%{q.strip()}%"
        # ILIKE: không phân biệt hoa thường. Index trigram giúp truy vấn này nhanh.
        name_match = select(SpeciesName.species_id).where(SpeciesName.name.ilike(pattern))
        stmt = stmt.where(or_(Species.scientific_name.ilike(pattern), Species.id.in_(name_match)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.options(
            selectinload(Species.names),
            selectinload(Species.conservation),
            selectinload(Species.images),
        )
        .order_by(Species.animal_group, Species.scientific_name)
        .limit(limit)
        .offset(offset)
    ).all()
    return SpeciesList(items=[to_summary(s) for s in rows], total=total, limit=limit, offset=offset)


@router.get("/{slug}", response_model=SpeciesDetail)
def get_species(slug: str, db: DbSession) -> SpeciesDetail:
    species = db.scalar(
        select(Species)
        .where(Species.slug == slug, Species.status == "published")
        .options(
            selectinload(Species.names),
            selectinload(Species.conservation),
            selectinload(Species.images),
            selectinload(Species.sources).selectinload(SpeciesSource.data_source),
        )
    )
    if species is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy loài")

    summary = to_summary(species)
    return SpeciesDetail(
        **summary.model_dump(),
        taxonomy=Taxonomy.model_validate(species, from_attributes=True),
        description_vi=species.description_vi,
        description_en=species.description_en,
        wikipedia_url_vi=species.wikipedia_url_vi,
        wikipedia_url_en=species.wikipedia_url_en,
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
