"""Intézmény (Institution) adatbázis modell — közpénzt kibocsátó szervezetek."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class InstitutionType(str, enum.Enum):
    """Intézmény típusa — a hierarchiában elfoglalt helye."""

    ministry = "ministry"          # Minisztérium
    agency = "agency"              # Ügynökség / hivatal
    soe = "soe"                    # Állami vállalat (state-owned enterprise)
    municipality = "municipality"  # Önkormányzat


class Institution(Base):
    """Közintézmény node a gráfban.

    Forrás: PIR (Pártatlan Intézményi Regiszter), KSH, önkormányzati adatbázis.
    """

    __tablename__ = "institutions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # PIR azonosító vagy egyéb hivatalos szervezeti azonosító
    org_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    type: Mapped[InstitutionType] = mapped_column(
        Enum(InstitutionType, name="institution_type_enum"), nullable=False
    )
    # Hierarchia szint (1 = legmagasabb, pl. minisztérium)
    level: Mapped[int | None] = mapped_column(nullable=True)
    # Adatminőségi metaadatok
    data_quality: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<Institution id={self.id} name={self.name!r} type={self.type}>"
