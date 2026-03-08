"""PostgreSQL staging → Memgraph inkrementális szinkronizáció.

Használat:
    python -m graph.sync_to_memgraph
    python -m graph.sync_to_memgraph --full
"""

import argparse
import logging
import os
import uuid
from collections import defaultdict
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
from neo4j import GraphDatabase
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from db.models import Contract, ContractBidder, ContractParty, Organization, SyncState

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ─── SyncState ───────────────────────────────────────────────────────────────

def get_last_sync(session: Session, entity_type: str) -> Optional[datetime]:
    state = session.execute(
        select(SyncState).where(SyncState.entity_type == entity_type)
    ).scalar_one_or_none()
    return state.last_synced_at if state else None


def set_last_sync(session: Session, entity_type: str, count: int) -> None:
    state = session.execute(
        select(SyncState).where(SyncState.entity_type == entity_type)
    ).scalar_one_or_none()
    now = datetime.utcnow()
    if state:
        state.last_synced_at = now
        state.synced_count += count
    else:
        session.add(SyncState(entity_type=entity_type, last_synced_at=now, synced_count=count))
    session.commit()


# ─── Sync: Organization nodes ────────────────────────────────────────────────

def sync_organizations(pg: Session, mg, since: Optional[datetime]) -> int:
    query = select(Organization)
    if since:
        query = query.where(Organization.last_seen >= since)
    orgs = pg.execute(query).scalars().all()
    log.info(f"Szervezetek: {len(orgs)} db")

    for org in orgs:
        mg.run(
            """
            MERGE (o:Organization {id: $id})
            SET o.name          = $name,
                o.tax_id        = $tax_id,
                o.type          = $type,
                o.address       = $address,
                o.is_sme        = $is_sme,
                o.size_category = $size_category
            """,
            id=str(org.id),
            name=org.name,
            tax_id=org.tax_id or "",
            type=org.org_type or "",
            address=org.address or "",
            is_sme=org.is_sme,
            size_category=org.size_category or "",
        )
    return len(orgs)


# ─── Sync: Contract nodes ────────────────────────────────────────────────────

def sync_contracts(pg: Session, mg, since: Optional[datetime]) -> int:
    query = select(Contract)
    if since:
        query = query.where(Contract.created_at >= since)
    contracts = pg.execute(query).scalars().all()
    log.info(f"Szerződések: {len(contracts)} db")

    for c in contracts:
        mg.run(
            """
            MERGE (c:Contract {id: $id})
            SET c.procedure_id    = $procedure_id,
                c.subject         = $subject,
                c.contract_type   = $contract_type,
                c.cpv_code        = $cpv_code,
                c.nuts_code       = $nuts_code,
                c.value           = $value,
                c.currency        = $currency,
                c.date            = $date,
                c.notice_date     = $notice_date,
                c.eu_funded       = $eu_funded,
                c.eu_fund_id      = $eu_fund_id,
                c.eu_fund_program = $eu_fund_program,
                c.bid_count       = $bid_count,
                c.is_framework    = $is_framework,
                c.is_dbr          = $is_dbr,
                c.contract_awarded = $contract_awarded,
                c.has_legal_challenge = $has_legal_challenge,
                c.contract_url    = $contract_url
            """,
            id=str(c.id),
            procedure_id=c.procedure_id,
            subject=c.subject or "",
            contract_type=c.contract_type or "",
            cpv_code=c.cpv_code or "",
            nuts_code=c.nuts_code or "",
            value=float(c.contract_value) if c.contract_value is not None else 0.0,
            currency=c.contract_currency,
            date=c.contract_date.isoformat() if c.contract_date else "",
            notice_date=c.notice_date.isoformat() if c.notice_date else "",
            eu_funded=bool(c.eu_funded),
            eu_fund_id=c.eu_fund_id or "",
            eu_fund_program=c.eu_fund_program or "",
            bid_count=c.bid_count or 0,
            is_framework=bool(c.is_framework),
            is_dbr=bool(c.is_dbr),
            contract_awarded=bool(c.contract_awarded),
            has_legal_challenge=bool(c.has_legal_challenge),
            contract_url=c.contract_url or "",
        )
    return len(contracts)


# ─── Sync: Relationships ─────────────────────────────────────────────────────

def sync_relationships(pg: Session, mg, since: Optional[datetime]) -> int:
    query = select(ContractParty)
    if since:
        query = (
            query.join(Contract, ContractParty.contract_id == Contract.id)
            .where(Contract.created_at >= since)
        )
    parties = pg.execute(query).scalars().all()
    log.info(f"Kapcsolatok (parties): {len(parties)} db")

    by_contract: dict[uuid.UUID, dict[str, list[uuid.UUID]]] = defaultdict(
        lambda: {"buyer": [], "winner": [], "subcontractor": [], "facilitator": []}
    )
    for party in parties:
        by_contract[party.contract_id][party.role].append(party.org_id)

    for contract_id, roles in by_contract.items():
        cid = str(contract_id)
        contract = pg.get(Contract, contract_id)
        value = float(contract.contract_value) if contract and contract.contract_value else 0.0
        date_str = contract.contract_date.isoformat() if contract and contract.contract_date else ""

        # (org)-[:PARTY_TO {role}]->(contract)
        for role, org_ids in roles.items():
            for org_id in org_ids:
                mg.run(
                    """
                    MATCH (o:Organization {id: $org_id}), (c:Contract {id: $cid})
                    MERGE (o)-[:PARTY_TO {role: $role}]->(c)
                    """,
                    org_id=str(org_id), cid=cid, role=role,
                )

        # (buyer)-[:AWARDED]->(winner)
        for buyer_id in roles["buyer"]:
            for winner_id in roles["winner"]:
                mg.run(
                    """
                    MATCH (b:Organization {id: $buyer_id}), (w:Organization {id: $winner_id})
                    MERGE (b)-[r:AWARDED {contract_id: $cid}]->(w)
                    SET r.value = $value, r.date = $date
                    """,
                    buyer_id=str(buyer_id), winner_id=str(winner_id),
                    cid=cid, value=value, date=date_str,
                )

        # (winner)-[:SUBCONTRACTED_TO]->(subcontractor)
        for winner_id in roles["winner"]:
            for sub_id in roles["subcontractor"]:
                mg.run(
                    """
                    MATCH (w:Organization {id: $winner_id}), (s:Organization {id: $sub_id})
                    MERGE (w)-[:SUBCONTRACTED_TO {contract_id: $cid}]->(s)
                    """,
                    winner_id=str(winner_id), sub_id=str(sub_id), cid=cid,
                )

        # (facilitator)-[:FACILITATED]->(contract)
        for fac_id in roles["facilitator"]:
            mg.run(
                """
                MATCH (f:Organization {id: $fac_id}), (c:Contract {id: $cid})
                MERGE (f)-[:FACILITATED]->(c)
                """,
                fac_id=str(fac_id), cid=cid,
            )

    return len(parties)


# ─── Sync: Bidders ───────────────────────────────────────────────────────────

def sync_bidders(pg: Session, mg, since: Optional[datetime]) -> int:
    query = select(ContractBidder)
    if since:
        query = (
            query.join(Contract, ContractBidder.contract_id == Contract.id)
            .where(Contract.created_at >= since)
        )
    bidders = pg.execute(query).scalars().all()
    log.info(f"Ajánlattevők: {len(bidders)} db")

    for b in bidders:
        mg.run(
            """
            MATCH (o:Organization {id: $org_id}), (c:Contract {id: $contract_id})
            MERGE (o)-[r:BID_ON {contract_id: $contract_id}]->(c)
            SET r.rank           = $rank,
                r.offered_amount = $amount,
                r.currency       = $currency
            """,
            org_id=str(b.org_id),
            contract_id=str(b.contract_id),
            rank=b.rank or 0,
            amount=float(b.offered_amount) if b.offered_amount is not None else 0.0,
            currency=b.offered_currency or "",
        )
    return len(bidders)


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="PostgreSQL → Memgraph szinkronizáció")
    parser.add_argument("--full", action="store_true", help="Teljes újraszinkronizálás")
    args = parser.parse_args()

    db_url = os.environ.get("DATABASE_URL")
    mg_uri = os.environ.get("MEMGRAPH_URI", "bolt://localhost:7687")
    mg_user = os.environ.get("MEMGRAPH_USER", "")
    mg_password = os.environ.get("MEMGRAPH_PASSWORD", "")

    if not db_url:
        raise RuntimeError("DATABASE_URL nincs beállítva")

    engine = create_engine(db_url)
    auth = (mg_user, mg_password) if mg_user else None
    driver = GraphDatabase.driver(mg_uri, auth=auth)

    log.info(f"Szinkronizáció {'(teljes)' if args.full else '(inkrementális)'}")

    with Session(engine) as pg:
        since = None if args.full else get_last_sync(pg, "contracts")

        with driver.session() as mg:
            org_count = sync_organizations(pg, mg, since)
            contract_count = sync_contracts(pg, mg, since)
            rel_count = sync_relationships(pg, mg, since)
            bidder_count = sync_bidders(pg, mg, since)

        set_last_sync(pg, "organizations", org_count)
        set_last_sync(pg, "contracts", contract_count)

    driver.close()
    log.info(
        f"Kész — szervezetek: {org_count}, szerződések: {contract_count}, "
        f"kapcsolatok: {rel_count}, ajánlattevők: {bidder_count}"
    )


if __name__ == "__main__":
    main()
