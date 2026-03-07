"""Szerződés (Contract) adatbázis modell — megkötött közbeszerzési szerződések."""

import uuid
from datetime import date, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Contract(Base):
    """Szerződés node a gráfban.

    Összeköti az intézményt (megrendelő) és a céget (nyertes ajánlattevő).
    Opcionálisan tender-hez is kapcsolódhat.
    """

    __tablename__ = "contracts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # EKR/KH rendszerbeli szerződésszám
    contract_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    # Kapcsolódó tender (nullable — nem minden szerződés jön közbeszerzésből)
    tender_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # Szerződéses összeg
    value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="HUF")
    # Aláírás dátuma
    signed_date: Mapped[date | None] = mapped_column(nullable=True, index=True)
    # Módosítók száma — kockázati mutató (sok módosítás gyanús)
    amendments_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Legutolsó módosítás utáni érték
    latest_amended_value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    # Nyertes cég
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Megrendelő intézmény
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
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
        return (
            f"<Contract id={self.id} contract_id={self.contract_id!r} value={self.value}>"
        )
