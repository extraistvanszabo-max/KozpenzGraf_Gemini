"""Gráf API végpontok — szomszédsági lekérdezések."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas.graph import GraphResponse
from app.services.graph_service import GraphService

router = APIRouter()


@router.get(
    "/neighbors/{node_id}",
    response_model=GraphResponse,
    summary="Szomszédos node-ok lekérdezése",
    description=(
        "Visszaadja a megadott node közvetlen (és opcionálisan mélyebb) szomszédait "
        "és a köztük lévő éleket Cytoscape.js-kompatibilis formátumban."
    ),
)
async def get_neighbors(
    node_id: UUID,
    node_type: str = Query(
        default="company",
        description="Node típusa: company / institution / person / tender / contract",
    ),
    depth: int = Query(
        default=1,
        ge=1,
        le=3,
        description="Keresési mélység (1–3 szint). Magasabb érték lassabb lekérdezést eredményez.",
    ),
    db: AsyncSession = Depends(get_db),
) -> GraphResponse:
    """Szomszédsági gráf lekérdezés.

    Args:
        node_id: A középponti node UUID azonosítója.
        node_type: A node típusa (company/institution/person/tender/contract).
        depth: Keresési mélység (alapértelmezett: 1 szint).
        db: Async adatbázis session.

    Returns:
        GraphResponse: nodes és edges listák Cytoscape.js formátumban.

    Raises:
        HTTPException 404: Ha a node nem található.
        HTTPException 400: Ha az ismeretlen node_type-ot adnak meg.
    """
    valid_types = {"company", "institution", "person", "tender", "contract"}
    if node_type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail=f"Érvénytelen node_type: {node_type!r}. Érvényes értékek: {valid_types}",
        )

    service = GraphService(db)
    result = await service.get_neighbors(
        node_id=node_id, node_type=node_type, depth=depth
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Node nem található: {node_id} (típus: {node_type})",
        )

    return result
