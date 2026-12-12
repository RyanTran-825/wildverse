"""species environment

Môi trường sống theo Catalogue of Life (biển, nước lợ, nước ngọt, trên cạn), để lọc danh sách.
Nạp dữ liệu: python -m app.etl.load_col --environment-only

Revision ID: f7b2d4a8c311
Revises: e5a1c3f9d207
Create Date: 2026-12-12 22:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f7b2d4a8c311"
down_revision: str | Sequence[str] | None = "e5a1c3f9d207"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "species", sa.Column("environment", postgresql.ARRAY(sa.String(20)), nullable=True)
    )
    op.create_index("ix_species_environment", "species", ["environment"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_index("ix_species_environment", table_name="species")
    op.drop_column("species", "environment")
