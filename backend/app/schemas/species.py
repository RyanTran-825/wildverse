"""Hình dạng dữ liệu API trả về (tách khỏi model DB để không lộ cột nội bộ)."""

from pydantic import BaseModel, ConfigDict


class SpeciesSummary(BaseModel):
    """Một dòng trong danh sách loài."""

    model_config = ConfigDict(from_attributes=True)

    slug: str
    scientific_name: str
    common_name_vi: str | None
    common_name_en: str | None
    animal_group: str
    family: str | None
    conservation_status: str | None
    is_cv_supported: bool


class SpeciesList(BaseModel):
    items: list[SpeciesSummary]
    total: int
    limit: int
    offset: int


class NameOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    language: str
    is_preferred: bool
    is_synonym: bool
    source: str


class SourceOut(BaseModel):
    field: str
    provider: str
    url: str
    license: str
    attribution: str


class Taxonomy(BaseModel):
    kingdom: str | None
    phylum: str | None
    class_name: str | None
    order_name: str | None
    family: str | None
    genus: str | None


class SpeciesDetail(SpeciesSummary):
    taxonomy: Taxonomy
    description_vi: str | None
    description_en: str | None
    wikipedia_url_vi: str | None
    wikipedia_url_en: str | None
    gbif_taxon_key: int | None
    inat_taxon_id: int | None
    wikidata_id: str | None
    names: list[NameOut]
    sources: list[SourceOut]
