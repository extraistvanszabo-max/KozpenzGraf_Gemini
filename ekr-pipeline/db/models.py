"""SQLAlchemy ORM models — EKR pipeline staging adatbázis."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, Date, DateTime, Integer, Numeric, String, Text, UniqueConstraint,
    ForeignKey, func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class EkrRaw(Base):
    """Nyers CSV sorok — teljes JSON audit trail, deduplication row_hash alapján."""

    __tablename__ = "ekr_raw"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_file: Mapped[str] = mapped_column(String(500), nullable=False)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    row_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    data: Mapped[dict] = mapped_column(JSONB, nullable=False)


class Organization(Base):
    """Deduplikált szervezetek — ajánlatkérők, nyertesek, alvállalkozók, lebonyolítók."""

    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    tax_id: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True, index=True)
    org_type: Mapped[str | None] = mapped_column(String(200), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_sme: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    size_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    first_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Contract(Base):
    """Megtisztított, parsolt szerződés rekordok — minden kinyerhető mező."""

    __tablename__ = "contracts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # --- Eljárás azonosítók ---
    procedure_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    procedure_order: Mapped[str | None] = mapped_column(String(50), nullable=True)        # Uniós/Nemzeti
    procedure_type: Mapped[str | None] = mapped_column(String(200), nullable=True)        # Eljárás fajtája
    notice_type: Mapped[str | None] = mapped_column(String(300), nullable=True)           # Hirdetmény típus
    notice_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    notice_number_kh: Mapped[str | None] = mapped_column(String(50), nullable=True)       # KH iktatószám
    notice_number_ted: Mapped[str | None] = mapped_column(String(50), nullable=True)      # TED azonosító

    # --- Ajánlatkérő ---
    buyer_main_activity: Mapped[str | None] = mapped_column(String(300), nullable=True)

    # --- Tárgy ---
    subject: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_type: Mapped[str | None] = mapped_column(String(100), nullable=True)         # Árubeszerzés / Szolgáltatás / Építési beruházás
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    cpv_code: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    nuts_code: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)

    # --- Értékek ---
    estimated_total_value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)    # BT-27
    estimated_total_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    original_estimated_value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    original_estimated_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    procurement_total_value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)  # Végleges összérték
    procurement_total_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    contract_value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)           # Szerz./rész végleges
    contract_currency: Mapped[str] = mapped_column(String(3), nullable=False, default="HUF")
    fulfilled_value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)          # Teljesített nettó
    fulfilled_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)

    # --- Dátumok ---
    contract_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    award_decision_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    performance_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    performance_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # --- EU finanszírozás ---
    eu_funded: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    eu_fund_program: Mapped[str | None] = mapped_column(Text, nullable=True)
    eu_fund_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)

    # --- Versenyhelyzet ---
    bid_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    num_participants: Mapped[int | None] = mapped_column(Integer, nullable=True)           # Részvételi jelentkezések
    num_electronic_bids: Mapped[int | None] = mapped_column(Integer, nullable=True)
    num_sme_bids: Mapped[int | None] = mapped_column(Integer, nullable=True)
    num_micro_bids: Mapped[int | None] = mapped_column(Integer, nullable=True)
    num_small_bids: Mapped[int | None] = mapped_column(Integer, nullable=True)
    num_medium_bids: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # --- Nyertes ---
    winner_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    winner_is_sme: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    winner_size: Mapped[str | None] = mapped_column(String(100), nullable=True)
    won_by_consortium: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # --- Alvállalkozók ---
    has_subcontractors: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    subcontractors_raw: Mapped[str | None] = mapped_column(Text, nullable=True)
    subcontract_value_raw: Mapped[str | None] = mapped_column(Text, nullable=True)         # Alvállalkozói teljesítés értéke

    # --- Szerződés státusz ---
    contract_awarded: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    contract_number: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    contract_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_fulfilled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # --- Keretmegállapodás / DBR ---
    is_framework: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_dbr: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    electronic_auction: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    gpa_covered: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # --- Jogorvoslat / kockázat ---
    has_legal_challenge: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    prior_dispute_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # --- Hivatkozás ---
    raw_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ekr_raw.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ContractParty(Base):
    """Junction tábla: szerződés ↔ szervezet, szerepkörrel.
    Szerepkörök: buyer / winner / subcontractor / facilitator
    """

    __tablename__ = "contract_parties"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)

    __table_args__ = (
        UniqueConstraint("contract_id", "org_id", "role", name="uq_contract_party"),
    )


class ContractBidder(Base):
    """Összes ajánlattevő egy eljárásban — versenyhelyzet elemzéséhez."""

    __tablename__ = "contract_bidders"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    offered_amount: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    offered_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    bidder_address: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("contract_id", "org_id", name="uq_contract_bidder"),
    )


class SyncState(Base):
    """Memgraph inkrementális szinkronizáció állapota."""

    __tablename__ = "sync_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    synced_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
