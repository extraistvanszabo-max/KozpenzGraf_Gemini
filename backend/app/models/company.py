"""Cég (Company) adatbázis modell — közbeszerzési nyertesek és alvállalkozók."""

import uuid
from datetime import date, datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Company(Base):
    """Cég node a gráfban.

    Forrás: NAV cégadatbázis, cégbíróság, EKR nyertesek.
    """

    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Adószám — egyedi azonosító
    tax_id: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True, index=True)
    # Cégjegyzékszám
    registration_no: Mapped[str | None] = mapped_column(String(50), nullable=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    address: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    founded_date: Mapped[date | None] = mapped_column(nullable=True)
    # Adatminőségi metaadatok (hiányosságok, ellentmondások, forrás)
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
        return f"<Company id={self.id} name={self.name!r} tax_id={self.tax_id!r}>"
