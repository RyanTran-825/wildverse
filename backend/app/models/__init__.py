"""Import mọi model ở đây để Alembic 'thấy' toàn bộ bảng khi sinh migration."""

from app.models.base import Base
from app.models.species import (
    ConservationAssessment,
    DataSource,
    Species,
    SpeciesImage,
    SpeciesName,
    SpeciesSource,
)

__all__ = [
    "Base",
    "ConservationAssessment",
    "DataSource",
    "Species",
    "SpeciesImage",
    "SpeciesName",
    "SpeciesSource",
]
