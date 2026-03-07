"""Entitás profil schemák — cég, intézmény, személy részletes adatok."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CompanyProfile(BaseModel):
    """Cég részletes profil adatai."""

    id: UUID
    tax_id: str | None = None
    registration_no: str | None = None
    name: str
    address: str | None = None
    founded_date: date | None = None
    # Összesített statisztikák
    total_contract_value: float | None = Field(
        None, description="Összes szerződéses érték (Ft)"
    )
    contract_count: int = 0
    tender_count: int = 0
    # Top megrendelők (intézmény neve + összeg)
    top_institutions: list[dict] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class InstitutionProfile(BaseModel):
    """Intézmény részletes profil adatai."""

    id: UUID
    org_id: str | None = None
    name: str
    type: str
    level: int | None = None
    # Összesített statisztikák
    total_spent: float | None = Field(None, description="Összes kifizetett összeg (Ft)")
    contract_count: int = 0
    # Top nyertesek (cég neve + összeg)
    top_companies: list[dict] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class PersonProfile(BaseModel):
    """Személy részletes profil adatai."""

    id: UUID
    name: str
    birth_year: int | None = None
    role: str | None = None
    # Tulajdoni kapcsolatok
    owned_companies: list[dict] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class TenderProfile(BaseModel):
    """Tender részletes profil adatai."""

    id: UUID
    tender_id: str
    cpv: str | None = None
    estimated_value: float | None = None
    final_value: float | None = None
    currency: str = "HUF"
    notice_date: datetime | None = None
    submission_deadline: datetime | None = None
    procedure_type: str | None = None
    num_bidders: int | None = None

    model_config = {"from_attributes": True}


class ContractProfile(BaseModel):
    """Szerződés részletes profil adatai."""

    id: UUID
    contract_id: str
    value: float | None = None
    currency: str = "HUF"
    signed_date: date | None = None
    amendments_count: int = 0
    latest_amended_value: float | None = None
    company_id: UUID
    institution_id: UUID

    model_config = {"from_attributes": True}


# Unió típus az entity végponthoz
EntityProfile = CompanyProfile | InstitutionProfile | PersonProfile | TenderProfile | ContractProfile
