"""
EKR Pipeline — FastAPI bridge

Serves the KözpénzGráf frontend API format from ekr-pipeline PostgreSQL data.
Endpoints:
  GET /api/v1/health
  GET /api/v1/entity/search?q=...
  GET /api/v1/graph/neighbors/{node_id}?node_type=...&depth=1
  GET /api/v1/entity/{entity_type}/{entity_id}
"""

import os
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, text

# ---------------------------------------------------------------------------
# DB setup
# ---------------------------------------------------------------------------

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://ekr:changeme_local@localhost:5433/ekr_pipeline",
).replace("postgresql+asyncpg", "postgresql+psycopg2")

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5)

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="KözpénzGráf EKR API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _node_type_for_org(name: str, org_type: str | None) -> str:
    """Heuristic: map org name/type to NodeType."""
    name_u = (name or "").upper()
    keywords = ("ÖNKORMÁNYZAT", "MINISZTÉRIUM", "HIVATAL", "ÁLLAM", "KÓRHÁZ",
                "RENDŐR", "KÖRZET", "INTÉZET", "INTÉZMÉNY", "EGYETEM",
                "FŐISKOLA", "ISKOLA", "ÓVODA")
    if any(k in name_u for k in keywords):
        return "institution"
    if org_type and "önkormányzat" in org_type.lower():
        return "institution"
    return "company"


def _risk_score(legal_challenge: bool | None, bid_count: int | None) -> float:
    """Simple risk heuristic (0.0–1.0)."""
    score = 0.0
    if legal_challenge:
        score += 0.45
    if bid_count is not None and bid_count <= 1:
        score += 0.35
    elif bid_count is not None and bid_count == 2:
        score += 0.15
    return min(1.0, score)


def _make_node(node_id: str, label: str, node_type: str, total_value: float | None,
               risk: float | None, meta: dict) -> dict:
    return {
        "data": {
            "id": node_id,
            "label": label,
            "node_type": node_type,
            "total_value": total_value,
            "risk_score": risk,
            "meta": meta,
        },
        "group": "nodes",
    }


def _make_edge(edge_id: str, source: str, target: str, edge_type: str,
               amount: float | None, label: str | None, meta: dict) -> dict:
    return {
        "data": {
            "id": edge_id,
            "source": source,
            "target": target,
            "edge_type": edge_type,
            "amount": amount,
            "label": label,
            "meta": meta,
        },
        "group": "edges",
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/api/v1/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "version": "0.1.0"}


@app.get("/api/v1/entity/search")
def search_entities(q: str = Query(..., min_length=2)):
    """Search organizations by name. Returns list suitable for SearchBar."""
    sql = text("""
        SELECT id, name, tax_id, org_type
        FROM organizations
        WHERE name ILIKE :pattern
        ORDER BY name
        LIMIT 20
    """)
    with engine.connect() as conn:
        rows = conn.execute(sql, {"pattern": f"%{q}%"}).fetchall()

    results = []
    for row in rows:
        node_type = _node_type_for_org(row.name, row.org_type)
        results.append({
            "id": str(row.id),
            "name": row.name,
            "type": node_type,
            "subtitle": row.tax_id or "",
        })
    return {"results": results}


@app.get("/api/v1/graph/neighbors/{node_id}")
def graph_neighbors(
    node_id: str,
    node_type: str = Query(default="company"),
    depth: int = Query(default=1, ge=1, le=2),
):
    """
    Build ego graph for a given organization node.
    depth=1 → center org + its contracts + edges
    depth=2 → also include other orgs on those contracts
    """
    try:
        org_uuid = uuid.UUID(node_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid node_id UUID")

    with engine.connect() as conn:
        # --- Center org ---
        org_row = conn.execute(
            text("SELECT id, name, tax_id, org_type FROM organizations WHERE id = :id"),
            {"id": str(org_uuid)},
        ).fetchone()
        if not org_row:
            raise HTTPException(status_code=404, detail="Organization not found")

        center_node_type = _node_type_for_org(org_row.name, org_row.org_type)

        # Total value for center org (sum of won contracts)
        val_row = conn.execute(text("""
            SELECT COALESCE(SUM(c.contract_value), 0) AS total
            FROM contracts c
            JOIN contract_parties cp ON cp.contract_id = c.id
            WHERE cp.org_id = :org_id AND cp.role = 'winner'
        """), {"org_id": str(org_uuid)}).fetchone()
        center_total = float(val_row.total) if val_row and val_row.total else None

        # Risk: avg across contracts
        risk_row = conn.execute(text("""
            SELECT
                BOOL_OR(c.has_legal_challenge) AS any_legal,
                MIN(c.bid_count) AS min_bids
            FROM contracts c
            JOIN contract_parties cp ON cp.contract_id = c.id
            WHERE cp.org_id = :org_id
        """), {"org_id": str(org_uuid)}).fetchone()
        center_risk = _risk_score(
            risk_row.any_legal if risk_row else None,
            risk_row.min_bids if risk_row else None,
        )

        # --- All contracts for this org ---
        contracts_rows = conn.execute(text("""
            SELECT
                c.id, c.procedure_id, c.subject, c.contract_value, c.contract_currency,
                c.cpv_code, c.notice_date, c.has_legal_challenge, c.bid_count,
                c.eu_funded, c.buyer_main_activity,
                cp.role
            FROM contracts c
            JOIN contract_parties cp ON cp.contract_id = c.id
            WHERE cp.org_id = :org_id
            ORDER BY c.notice_date DESC
            LIMIT 50
        """), {"org_id": str(org_uuid)}).fetchall()

        contract_ids = [str(r.id) for r in contracts_rows]

        # --- For depth=2: other orgs on those contracts ---
        other_orgs: dict[str, Any] = {}
        other_parties: list[Any] = []
        if depth >= 2 and contract_ids:
            other_parties_rows = conn.execute(text("""
                SELECT cp.contract_id, cp.org_id, cp.role, o.name, o.tax_id, o.org_type,
                       COALESCE(SUM(c.contract_value) FILTER (WHERE cp2.role = 'winner'), 0) AS total_val
                FROM contract_parties cp
                JOIN organizations o ON o.id = cp.org_id
                JOIN contracts c ON c.id = cp.contract_id
                LEFT JOIN contract_parties cp2 ON cp2.org_id = cp.org_id
                WHERE cp.contract_id::text = ANY(:cids) AND cp.org_id::text != :org_id
                GROUP BY cp.contract_id, cp.org_id, cp.role, o.name, o.tax_id, o.org_type
            """), {"cids": contract_ids, "org_id": str(org_uuid)}).fetchall()

            for r in other_parties_rows:
                oid = str(r.org_id)
                if oid not in other_orgs:
                    other_orgs[oid] = {
                        "id": oid, "name": r.name, "tax_id": r.tax_id,
                        "org_type": r.org_type, "total_val": float(r.total_val or 0)
                    }
                other_parties.append(r)

    # ---------------------------------------------------------------------------
    # Build graph
    # ---------------------------------------------------------------------------
    nodes: list[dict] = []
    edges: list[dict] = []
    seen_nodes: set[str] = set()

    # Center org node
    center_node_id = str(org_uuid)
    nodes.append(_make_node(
        center_node_id, org_row.name, center_node_type,
        center_total, center_risk,
        {"tax_id": org_row.tax_id, "org_type": org_row.org_type},
    ))
    seen_nodes.add(center_node_id)

    # Contract nodes + edges to center org
    for cr in contracts_rows:
        cid = str(cr.id)
        if cid not in seen_nodes:
            contract_risk = _risk_score(cr.has_legal_challenge, cr.bid_count)
            contract_val = float(cr.contract_value) if cr.contract_value else None
            nodes.append(_make_node(
                cid,
                (cr.subject or cr.procedure_id or cid)[:80],
                "contract",
                contract_val,
                contract_risk,
                {
                    "procedure_id": cr.procedure_id,
                    "cpv_code": cr.cpv_code,
                    "notice_date": str(cr.notice_date) if cr.notice_date else None,
                    "eu_funded": cr.eu_funded,
                    "bid_count": cr.bid_count,
                },
            ))
            seen_nodes.add(cid)

        # Edge direction: buyer pays → contract; contract → winner receives
        role = cr.role
        if role == "buyer":
            edge_type = "pays_contract"
            source, target = center_node_id, cid
            label = "vásárló"
        elif role == "winner":
            edge_type = "pays_contract"
            source, target = cid, center_node_id
            label = "nyertes"
        elif role == "subcontractor":
            edge_type = "subcontracts"
            source, target = cid, center_node_id
            label = "alvállalkozó"
        else:
            edge_type = "pays_contract"
            source, target = cid, center_node_id
            label = role

        edge_id = f"{source}-{target}-{role}"
        edges.append(_make_edge(
            edge_id, source, target, edge_type,
            float(cr.contract_value) if cr.contract_value else None,
            label, {},
        ))

    # Depth-2 other org nodes + edges to contracts
    if depth >= 2:
        for r in other_parties:
            oid = str(r.org_id)
            cid = str(r.contract_id)
            if oid not in seen_nodes:
                org_info = other_orgs[oid]
                otype = _node_type_for_org(org_info["name"], org_info["org_type"])
                total_v = org_info["total_val"] if org_info["total_val"] > 0 else None
                nodes.append(_make_node(
                    oid, org_info["name"], otype, total_v, None,
                    {"tax_id": org_info["tax_id"]},
                ))
                seen_nodes.add(oid)

            role = r.role
            if role == "buyer":
                edge_type, source, target, label = "pays_contract", oid, cid, "vásárló"
            elif role == "winner":
                edge_type, source, target, label = "pays_contract", cid, oid, "nyertes"
            elif role == "subcontractor":
                edge_type, source, target, label = "subcontracts", cid, oid, "alvállalkozó"
            else:
                edge_type, source, target, label = "pays_contract", cid, oid, role

            eid = f"{source}-{target}-{role}-d2"
            edges.append(_make_edge(eid, source, target, edge_type, None, label, {}))

    return {
        "nodes": nodes,
        "edges": edges,
        "total_nodes": len(nodes),
        "total_edges": len(edges),
        "center_node_id": center_node_id,
        "depth": depth,
    }


@app.get("/api/v1/entity/{entity_type}/{entity_id}")
def get_entity_profile(entity_type: str, entity_id: str):
    """Entity profile endpoint — returns org or contract details."""
    try:
        eid = uuid.UUID(entity_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid entity_id UUID")

    with engine.connect() as conn:
        if entity_type in ("company", "institution"):
            row = conn.execute(
                text("SELECT id, name, tax_id, org_type, address, is_sme, size_category FROM organizations WHERE id = :id"),
                {"id": str(eid)},
            ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Organization not found")

            contracts = conn.execute(text("""
                SELECT c.id, c.subject, c.contract_value, c.contract_currency,
                       c.notice_date, c.cpv_code, cp.role
                FROM contracts c
                JOIN contract_parties cp ON cp.contract_id = c.id
                WHERE cp.org_id = :org_id
                ORDER BY c.notice_date DESC NULLS LAST
                LIMIT 10
            """), {"org_id": str(eid)}).fetchall()

            total_won = conn.execute(text("""
                SELECT COALESCE(SUM(c.contract_value), 0) AS total
                FROM contracts c JOIN contract_parties cp ON cp.contract_id = c.id
                WHERE cp.org_id = :org_id AND cp.role = 'winner'
            """), {"org_id": str(eid)}).fetchone()

            return {
                "id": str(row.id),
                "name": row.name,
                "tax_id": row.tax_id,
                "address": row.address,
                "is_sme": row.is_sme,
                "size_category": row.size_category,
                "total_contract_value": float(total_won.total) if total_won else 0,
                "contract_count": len(contracts),
                "tender_count": len(contracts),
                "top_institutions": [],
                "recent_contracts": [
                    {
                        "id": str(c.id),
                        "subject": c.subject,
                        "value": float(c.contract_value) if c.contract_value else None,
                        "currency": c.contract_currency,
                        "date": str(c.notice_date) if c.notice_date else None,
                        "cpv": c.cpv_code,
                        "role": c.role,
                    }
                    for c in contracts
                ],
            }

        elif entity_type == "contract":
            row = conn.execute(text("""
                SELECT id, procedure_id, subject, contract_value, contract_currency,
                       cpv_code, notice_date, bid_count, eu_funded, eu_fund_program,
                       has_legal_challenge, performance_start_date, performance_end_date,
                       contract_fulfilled, fulfilled_value
                FROM contracts WHERE id = :id
            """), {"id": str(eid)}).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Contract not found")

            parties = conn.execute(text("""
                SELECT o.name, cp.role FROM contract_parties cp
                JOIN organizations o ON o.id = cp.org_id
                WHERE cp.contract_id = :cid
            """), {"cid": str(eid)}).fetchall()

            return {
                "id": str(row.id),
                "tender_id": row.procedure_id,
                "subject": row.subject,
                "final_value": float(row.contract_value) if row.contract_value else None,
                "currency": row.contract_currency or "HUF",
                "notice_date": str(row.notice_date) if row.notice_date else None,
                "cpv": row.cpv_code,
                "num_bidders": row.bid_count,
                "eu_funded": row.eu_funded,
                "eu_fund_program": row.eu_fund_program,
                "has_legal_challenge": row.has_legal_challenge,
                "performance_start": str(row.performance_start_date) if row.performance_start_date else None,
                "performance_end": str(row.performance_end_date) if row.performance_end_date else None,
                "fulfilled": row.contract_fulfilled,
                "fulfilled_value": float(row.fulfilled_value) if row.fulfilled_value else None,
                "parties": [{"name": p.name, "role": p.role} for p in parties],
            }

        else:
            raise HTTPException(status_code=404, detail=f"Unknown entity type: {entity_type}")
