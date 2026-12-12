"""content version

Đánh dấu nội dung của mỗi loài được lấy theo cách nào. Nâng CONTENT_VERSION (app/etl/enrich.py)
thì các loài có bản cũ được làm mới khi có người xem (vd. bản 2: toàn văn bài + nhiều ảnh).

Revision ID: d2f7b8e1c945
Revises: c4e9a2d7b130
Create Date: 2026-12-12 17:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d2f7b8e1c945"
down_revision: str | Sequence[str] | None = "c4e9a2d7b130"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "species",
        sa.Column("content_version", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("species", "content_version")
