"""Tender (Tender) adatbázis modell — közbeszerzési eljárások."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Tender(Base):
    """Közbeszerzési eljárás node a gráfban.

    Forrás: EKR (Elektronikus Közbeszerzési Rendszer),
    Közbeszerzési Hatóság hirdetménytára.
    """

    __tablename__ = "tenders"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # EKR rendszerbeli egyedi azonosító
    tender_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    # CPV kód (Common Procurement Vocabulary) — mit adtak közbeszerzésre
    cpv: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    # Becsült érték (ajánlati felhívásban szereplő)
    estimated_value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    # Végleges szerződéses érték
    final_value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    # Pénznem (alapértelmezett: HUF)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="HUF")
    # Hirdetmény dátuma
    notice_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    # Ajánlattételi határidő
    submission_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Eljárás típusa (nyílt, meghívásos, tárgyalásos, stb.)
    procedure_type: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Ajánlattevők száma — versenyintenzitás mutatója
    num_bidders: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Adatminőségi metaadatok
    data_quality: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # Finanszírozási forrás kapcsolat
    funding_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("funding_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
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
        return f"<Tender id={self.id} tender_id={self.tender_id!r} value={self.final_value}>"
