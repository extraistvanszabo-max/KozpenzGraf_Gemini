"""Finanszírozási forrás (FundingSource) adatbázis modell.

A tenderek és szerződések mögötti közpénz-forrást írja le részletesen.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import ARRAY, DateTime, Enum, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SourceType(str, enum.Enum):
    """Finanszírozási forrás típusa.

    Az EU-s és hazai forrásokat egyaránt lefedjük.
    """

    procurement = "procurement"      # Közbeszerzés (hazai)
    grant = "grant"                  # Pályázati támogatás (hazai)
    eu_shared = "eu_shared"          # EU megosztott irányítású (pl. ESZA, ERFA)
    eu_direct = "eu_direct"          # EU közvetlen irányítású (pl. Horizon)
    state_aid = "state_aid"          # Állami támogatás
    cap = "cap"                      # Közös Agrárpolitika (KAP)
    municipal = "municipal"          # Önkormányzati forrás
    foreign = "foreign"              # Külföldi (nem EU) forrás
    general_spend = "general_spend"  # Általános állami kiadás


class FundingSource(Base):
    """Finanszírozási forrás node.

    Részletesen tartja nyilván a közpénz eredetét, az EU-s programokat
    és a társfinanszírozási arányokat.
    """

    __tablename__ = "funding_sources"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type_enum"), nullable=False, index=True
    )
    # Forrásrendszer neve (pl. "EMIR", "EPTK", "FAIR")
    source_system: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # EU program neve (pl. "Kohéziós Alap 2021-2027")
    program: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # EU alap neve (pl. "ERFA", "ESZA+", "KA")
    fund: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Kifizető szervezet azonosítója
    payer_org_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    # Társfinanszírozási arány JSON-ban (pl. {"eu": 0.85, "national": 0.15})
    cofinancing_ratio: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # Adatminőségi jelzők szöveg tömbként
    data_quality_flags: Mapped[list[str] | None] = mapped_column(
        ARRAY(String), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return (
            f"<FundingSource id={self.id} type={self.source_type} program={self.program!r}>"
        )
