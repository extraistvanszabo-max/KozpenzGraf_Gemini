"""Gráf API response schemák — Pydantic v2.

A frontend Cytoscape.js komponens által elvárt formátumhoz igazított
node és él struktúrák.
"""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class GraphNodeData(BaseModel):
    """Gráf node adattartalma — Cytoscape.js elements.data formátum."""

    id: str
    label: str
    node_type: str = Field(description="Entitás típusa: company/person/institution/tender/contract")
    # Pénzügyi súly — node méretezéshez (Ft)
    total_value: float | None = None
    # Kockázati pontszám (0.0–1.0) — szín meghatározásához
    risk_score: float | None = None
    # Típus-specifikus metaadatok
    meta: dict[str, Any] = Field(default_factory=dict)


class GraphNode(BaseModel):
    """Cytoscape.js-kompatibilis gráf node."""

    data: GraphNodeData
    group: str = "nodes"


class GraphEdgeData(BaseModel):
    """Gráf él adattartalma."""

    id: str
    source: str
    target: str
    edge_type: str = Field(
        description="Él típusa: pays_contract/owns/subcontracts"
    )
    # Pénzáramlás összege — él vastagsághoz
    amount: float | None = None
    label: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    """Cytoscape.js-kompatibilis gráf él."""

    data: GraphEdgeData
    group: str = "edges"


class GraphResponse(BaseModel):
    """Szomszédsági gráf lekérdezés válasz.

    A /api/v1/graph/neighbors/{node_id} végpont adja vissza.
    """

    nodes: list[GraphNode]
    edges: list[GraphEdge]
    # Lekérdezés metaadatok
    total_nodes: int
    total_edges: int
    center_node_id: str
    depth: int
