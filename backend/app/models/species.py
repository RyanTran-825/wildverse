"""Các bảng về loài.

species                   1 dòng / loài: phân loại học, mô tả, trạng thái
                          (stub = mới có tên từ Catalogue of Life, published = đã có nội dung)
species_names             nhiều tên / loài: tên thường (vi, en) và tên khoa học đồng nghĩa
conservation_assessments  tình trạng bảo tồn, kèm nguồn và thời điểm lấy
data_sources              mỗi URL nguồn đã dùng, kèm giấy phép và cách ghi công
species_sources           trường nào của loài nào lấy từ nguồn nào
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPrimaryKey


class Species(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "species"

    slug: Mapped[str] = mapped_column(String(255), unique=True)
    # Không unique: hai giới khác nhau có thể trùng tên (vd. một chi động vật và một chi thực vật)
    scientific_name: Mapped[str] = mapped_column(String(300), index=True)
    authorship: Mapped[str | None] = mapped_column(String(300))
    rank: Mapped[str] = mapped_column(String(30), default="species", server_default="species")
    # Khóa ngoài tới hệ thống khác: dùng để upsert, chạy pipeline lại không tạo bản trùng.
    # col_id = mã loài trong Catalogue of Life, khóa chính của tầng tên toàn cầu.
    col_id: Mapped[str | None] = mapped_column(String(32), unique=True)
    gbif_taxon_key: Mapped[int | None] = mapped_column(Integer, unique=True)  # mã GBIF kiểu cũ
    inat_taxon_id: Mapped[int | None] = mapped_column(Integer)
    wikidata_id: Mapped[str | None] = mapped_column(String(20))

    # Nhóm hiển thị: Mammals, Birds, ..., Plants, Fungi, Other (xem GROUP_SQL trong load_col.py)
    animal_group: Mapped[str | None] = mapped_column(String(40), index=True)
    kingdom: Mapped[str | None] = mapped_column(String(80))
    phylum: Mapped[str | None] = mapped_column(String(80))
    class_name: Mapped[str | None] = mapped_column(String(80))  # "class" là từ khóa Python
    order_name: Mapped[str | None] = mapped_column(String(80))  # "order" là từ khóa SQL
    family: Mapped[str | None] = mapped_column(String(80))
    genus: Mapped[str | None] = mapped_column(String(80))

    description_en: Mapped[str | None] = mapped_column(Text)
    description_vi: Mapped[str | None] = mapped_column(Text)
    wikipedia_url_en: Mapped[str | None] = mapped_column(String(500))
    wikipedia_url_vi: Mapped[str | None] = mapped_column(String(500))
    # Toàn văn bài Wikipedia tách theo mục: [{"title", "level", "text"}, ...] (CC BY-SA 4.0)
    article_vi: Mapped[list | None] = mapped_column(JSONB)
    article_en: Mapped[list | None] = mapped_column(JSONB)
    article_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Phiên bản cách lấy nội dung (xem CONTENT_VERSION trong app/etl/enrich.py)
    content_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Môi trường sống theo Catalogue of Life: marine | brackish | freshwater | terrestrial
    environment: Mapped[list[str] | None] = mapped_column(ARRAY(String(20)))
    # Bản dịch máy (Claude) từ bài tiếng Anh, khi thiếu bài tiếng Việt. Không ghi đè bài gốc.
    article_vi_ai: Mapped[list | None] = mapped_column(JSONB)
    description_vi_ai: Mapped[str | None] = mapped_column(Text)
    translation_model: Mapped[str | None] = mapped_column(String(60))
    translated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    is_cv_supported: Mapped[bool] = mapped_column(Boolean, default=False)
    # stub (chỉ có tên) | published (đã có mô tả) | draft
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)

    names: Mapped[list["SpeciesName"]] = relationship(
        back_populates="species", cascade="all, delete-orphan", order_by="SpeciesName.language"
    )
    conservation: Mapped[list["ConservationAssessment"]] = relationship(
        back_populates="species", cascade="all, delete-orphan"
    )
    sources: Mapped[list["SpeciesSource"]] = relationship(
        back_populates="species", cascade="all, delete-orphan"
    )
    images: Mapped[list["SpeciesImage"]] = relationship(
        back_populates="species", cascade="all, delete-orphan", order_by="SpeciesImage.position"
    )

    __table_args__ = (
        # Thứ tự mặc định của danh sách: loài đã có nội dung trước, rồi theo tên.
        # Có index này, lấy 24 dòng đầu trong 2,3 triệu loài không phải sắp xếp lại cả bảng.
        Index("ix_species_listing", text("(status <> 'published')"), "scientific_name"),
        # Tìm chính xác theo tên khi từ khóa quá ngắn cho index trigram (vd. "Hổ")
        Index("ix_species_scientific_name_lower", text("lower(scientific_name)")),
        # Lọc theo môi trường sống: environment @> '{marine}'
        Index("ix_species_environment", "environment", postgresql_using="gin"),
        # Index trigram: tìm "tigr" vẫn ra "Panthera tigris" (cần extension pg_trgm)
        Index(
            "ix_species_scientific_name_trgm",
            "scientific_name",
            postgresql_using="gin",
            postgresql_ops={"scientific_name": "gin_trgm_ops"},
        ),
    )


class SpeciesName(UUIDPrimaryKey, Base):
    __tablename__ = "species_names"

    species_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("species.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(300))
    language: Mapped[str] = mapped_column(String(10))  # vi | en | la (tên khoa học)
    is_preferred: Mapped[bool] = mapped_column(Boolean, default=False)
    is_synonym: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(40))  # GBIF | Wikidata | iNaturalist | COL

    species: Mapped[Species] = relationship(back_populates="names")

    __table_args__ = (
        UniqueConstraint("species_id", "name", "language", name="uq_species_names_name"),
        Index("ix_species_names_name_lower", text("lower(name)")),
        Index(
            "ix_species_names_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )


class ConservationAssessment(UUIDPrimaryKey, Base):
    __tablename__ = "conservation_assessments"

    species_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("species.id", ondelete="CASCADE"))
    category: Mapped[str] = mapped_column(String(5))  # LC, NT, VU, EN, CR, ...
    source: Mapped[str] = mapped_column(String(80))
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    species: Mapped[Species] = relationship(back_populates="conservation")

    __table_args__ = (
        UniqueConstraint("species_id", "source", name="uq_conservation_species_source"),
    )


class DataSource(UUIDPrimaryKey, Base):
    __tablename__ = "data_sources"

    provider: Mapped[str] = mapped_column(String(40))  # GBIF | Wikipedia | Wikidata
    url: Mapped[str] = mapped_column(String(500), unique=True)
    license: Mapped[str] = mapped_column(String(80))
    attribution: Mapped[str] = mapped_column(String(300))
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class SpeciesSource(Base):
    __tablename__ = "species_sources"

    species_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("species.id", ondelete="CASCADE"), primary_key=True
    )
    data_source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("data_sources.id", ondelete="CASCADE"), primary_key=True
    )
    field: Mapped[str] = mapped_column(String(40), primary_key=True)  # taxonomy, description_vi...

    species: Mapped[Species] = relationship(back_populates="sources")
    data_source: Mapped[DataSource] = relationship()

    # Không cần khóa UUID riêng: bộ ba (loài, nguồn, trường) đã là khóa chính


class SpeciesImage(UUIDPrimaryKey, Base):
    """Ảnh HIỂN THỊ trên trang bách khoa (ảnh huấn luyện mô hình quản lý riêng ở ai/).

    Không lưu file ảnh: chỉ lưu liên kết tới máy chủ nguồn + tác giả + giấy phép để ghi công.
    """

    __tablename__ = "species_images"

    species_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("species.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(40))  # iNaturalist
    external_id: Mapped[str] = mapped_column(String(80))  # id ảnh ở nguồn
    thumbnail_url: Mapped[str] = mapped_column(String(500))  # ~240px
    image_url: Mapped[str] = mapped_column(String(500))  # ~500px
    large_url: Mapped[str | None] = mapped_column(String(500))  # ~1024px
    source_url: Mapped[str] = mapped_column(String(500))  # trang của ảnh ở nguồn
    attribution: Mapped[str] = mapped_column(String(300))
    photographer: Mapped[str | None] = mapped_column(String(200))
    license: Mapped[str] = mapped_column(String(20))  # cc-by, cc-by-nc, ...
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer, default=0)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)

    species: Mapped[Species] = relationship(back_populates="images")

    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_species_images_source_external_id"),
    )
