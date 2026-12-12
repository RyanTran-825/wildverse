"""species listing index

Index cho thứ tự mặc định của danh sách loài (loài đã có nội dung trước, rồi theo tên).

Revision ID: b81d5c0e6f2a
Revises: a7c3e1f2b9d4
Create Date: 2026-12-12 17:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b81d5c0e6f2a"
down_revision: str | Sequence[str] | None = "a7c3e1f2b9d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_species_listing",
        "species",
        [sa.text("(status <> 'published')"), "scientific_name"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_species_listing", table_name="species")
