"""vietnamese machine translation

Bản dịch tiếng Việt (bằng Claude) của bài Wikipedia tiếng Anh, cho loài chưa có bài tiếng Việt.
Lưu ở cột riêng để không lẫn với nội dung gốc từ Wikipedia.

Revision ID: e5a1c3f9d207
Revises: d2f7b8e1c945
Create Date: 2026-12-12 21:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e5a1c3f9d207"
down_revision: str | Sequence[str] | None = "d2f7b8e1c945"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("species", sa.Column("article_vi_ai", postgresql.JSONB(), nullable=True))
    op.add_column("species", sa.Column("description_vi_ai", sa.Text(), nullable=True))
    op.add_column("species", sa.Column("translation_model", sa.String(60), nullable=True))
    op.add_column("species", sa.Column("translated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("species", "translated_at")
    op.drop_column("species", "translation_model")
    op.drop_column("species", "description_vi_ai")
    op.drop_column("species", "article_vi_ai")
