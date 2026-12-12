"""Hình dạng dữ liệu API trả về (tách khỏi model DB để không lộ cột nội bộ)."""

from pydantic import BaseModel, ConfigDict


class ImageOut(BaseModel):
    """Ảnh kèm đủ thông tin để ghi công đúng giấy phép."""

    model_config = ConfigDict(from_attributes=True)

    thumbnail_url: str
    image_url: str
    large_url: str | None
    width: int | None
    height: int | None
    attribution: str
    photographer: str | None
    license: str
    source: str  # iNaturalist | Wikimedia Commons
    source_url: str


class SpeciesSummary(BaseModel):
    """Một dòng trong danh sách loài."""

    model_config = ConfigDict(from_attributes=True)

    slug: str
    scientific_name: str
    common_name_vi: str | None
    common_name_en: str | None
    animal_group: str | None
    kingdom: str | None = None
    # stub: mới có tên (Catalogue of Life) | enriched: đã tìm, nguồn chưa có mô tả | published
    status: str = "published"
    family: str | None
    # Môi trường sống (Catalogue of Life): marine | brackish | freshwater | terrestrial
    environment: list[str] | None = None
    conservation_status: str | None
    is_cv_supported: bool
    gbif_taxon_key: int | None = None
    primary_image: ImageOut | None = None


class SpeciesList(BaseModel):
    items: list[SpeciesSummary]
    total: int
    # Hàng triệu loài: chỉ đếm tới một ngưỡng; total_capped = true nghĩa là "nhiều hơn total"
    total_capped: bool = False
    limit: int
    offset: int


class SpeciesStats(BaseModel):
    total: int
    by_group: dict[str, int]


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


class ArticleSection(BaseModel):
    title: str  # rỗng = phần mở đầu
    level: int  # 2 = mục, 3 = mục con...
    text: str  # các đoạn cách nhau bằng xuống dòng


class SpeciesDetail(SpeciesSummary):
    authorship: str | None = None
    col_id: str | None = None
    taxonomy: Taxonomy
    description_vi: str | None
    description_en: str | None
    wikipedia_url_vi: str | None
    wikipedia_url_en: str | None
    article_vi: list[ArticleSection] | None = None
    article_en: list[ArticleSection] | None = None
    # true: backend đang lấy thêm nội dung chạy nền, trang nên tự làm mới
    article_pending: bool = False
    # Bản dịch máy sang tiếng Việt (Claude) khi thiếu bài tiếng Việt; giao diện ghi rõ là bản dịch
    article_vi_ai: list[ArticleSection] | None = None
    description_vi_ai: str | None = None
    translation_model: str | None = None
    translation_pending: bool = False
    inat_taxon_id: int | None
    wikidata_id: str | None
    names: list[NameOut]
    images: list[ImageOut]
    sources: list[SourceOut]
