"""wikipedia articles and short-name search indexes

- article_vi / article_en: toàn văn bài Wikipedia tách theo mục (thay cho đoạn tóm tắt 1-2 câu)
- article_fetched_at: thời điểm lấy bài; NULL = chưa lấy, sẽ lấy khi trang loài được mở
- index lower(tên): tìm nhanh từ khóa ngắn (< 3 ký tự) mà index trigram không hỗ trợ

Revision ID: c4e9a2d7b130
Revises: b81d5c0e6f2a
Create Date: 2026-12-12 17:10:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c4e9a2d7b130"
down_revision: str | Sequence[str] | None = "b81d5c0e6f2a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("species", sa.Column("article_vi", postgresql.JSONB(), nullable=True))
    op.add_column("species", sa.Column("article_en", postgresql.JSONB(), nullable=True))
    op.add_column(
        "species", sa.Column("article_fetched_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index(
        "ix_species_scientific_name_lower", "species", [sa.text("lower(scientific_name)")]
    )
    op.create_index("ix_species_names_name_lower", "species_names", [sa.text("lower(name)")])


def downgrade() -> None:
    op.drop_index("ix_species_names_name_lower", table_name="species_names")
    op.drop_index("ix_species_scientific_name_lower", table_name="species")
    op.drop_column("species", "article_fetched_at")
    op.drop_column("species", "article_en")
    op.drop_column("species", "article_vi")
