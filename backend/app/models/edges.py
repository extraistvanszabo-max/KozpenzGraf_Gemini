"""Él (Edge) táblák — gráf kapcsolatok intézmények, cégek és személyek között.

A gráf élei három típusban:
- EdgePaysContract: intézmény → cég kifizetés (szerződés alapján)
- EdgeOwns: személy/cég → cég tulajdoni részesedés
- EdgeSubcontracts: cég → cég alvállalkozói kapcsolat
"""

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class EdgePaysContract(Base):
    """Él: Intézmény fizet Cégnek szerződés alapján.

    Forrás: EKR teljesítési adatok, KH szerződéses adatbázis.
    """

    __tablename__ = "edge_pays_contract"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contract_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("contracts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Kifizetett összeg
    amount: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    payment_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    # CPV kód az élen is — szűrhetőség miatt
    cpv: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Adat forrása (pl. "EKR", "KH_publikus")
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)


class EdgeOwns(Base):
    """Él: Személy vagy Cég tulajdonosa egy Cégnek.

    Forrás: Cégbíróság, OPTEN, NAV.
    A tulajdonosi lánc feltérképezéséhez használt él.
    """

    __tablename__ = "edge_owns"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Tulajdonos típusa: "person" vagy "company"
    owner_type: Mapped[str] = mapped_column(String(20), nullable=False)
    # Tulajdonos ID — személy vagy cég UUID-ja (polimorf kapcsolat)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Részesedés mértéke százalékban
    share_pct: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    # Érvényességi időszak
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class EdgeSubcontracts(Base):
    """Él: Fővállalkozó alvállalkozásba adja a munkát.

    Forrás: EKR alvállalkozói nyilatkozatok.
    A tier mezővel nyomozható a láncolódás mélysége.
    """

    __tablename__ = "edge_subcontracts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Fővállalkozó (vagy 1. szintű alvállalkozó, ha tier > 1)
    contractor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Alvállalkozó
    subcontractor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contract_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("contracts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Alvállalkozói lánc szintje (1 = közvetlen alvállalkozó)
    tier: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Becsült részesedés a szerződés értékéből
    estimated_share_pct: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
