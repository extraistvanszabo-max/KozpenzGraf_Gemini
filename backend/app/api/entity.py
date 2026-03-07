"""Entitás profil API végpontok — cég, intézmény, személy részletes adatok."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas.entity import (
    CompanyProfile,
    ContractProfile,
    InstitutionProfile,
    PersonProfile,
    TenderProfile,
)
from app.services.graph_service import GraphService

router = APIRouter()

# Válasz model típusok entitás típusonként
ENTITY_RESPONSE_MODELS = {
    "company": CompanyProfile,
    "institution": InstitutionProfile,
    "person": PersonProfile,
    "tender": TenderProfile,
    "contract": ContractProfile,
}


@router.get(
    "/{entity_type}/{entity_id}",
    summary="Entitás profil lekérdezése",
    description=(
        "Visszaadja az entitás alapadatait és az összes kapcsolódó statisztikát "
        "(szerződések összértéke, tender szám, top partnerek)."
    ),
)
async def get_entity_profile(
    entity_type: str,
    entity_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> CompanyProfile | InstitutionProfile | PersonProfile | TenderProfile | ContractProfile:
    """Entitás részletes profil.

    Args:
        entity_type: Entitás típusa (company/institution/person/tender/contract).
        entity_id: Az entitás UUID azonosítója.
        db: Async adatbázis session.

    Returns:
        Típus-specifikus profil schema.

    Raises:
        HTTPException 404: Ha az entitás nem található.
        HTTPException 400: Ha ismeretlen entitás típust adnak meg.
    """
    if entity_type not in ENTITY_RESPONSE_MODELS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Érvénytelen entity_type: {entity_type!r}. "
                f"Érvényes értékek: {list(ENTITY_RESPONSE_MODELS.keys())}"
            ),
        )

    service = GraphService(db)
    profile = await service.get_entity_profile(
        entity_type=entity_type, entity_id=entity_id
    )

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail=f"Entitás nem található: {entity_id} (típus: {entity_type})",
        )

    return profile
