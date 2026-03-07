"""Gráf service réteg — szomszédsági lekérdezések és entitás profilok üzleti logikája.

Az összes adatbázis-lekérdezés explicit JOIN-okat használ,
lazy loading nincs — async-safe működés biztosítása.
"""

from uuid import UUID

from sqlalchemy import func, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.models.contract import Contract
from app.models.edges import EdgeOwns, EdgePaysContract, EdgeSubcontracts
from app.models.institution import Institution
from app.models.person import Person
from app.models.tender import Tender
from app.schemas.entity import (
    CompanyProfile,
    ContractProfile,
    InstitutionProfile,
    PersonProfile,
    TenderProfile,
)
from app.schemas.graph import (
    GraphEdge,
    GraphEdgeData,
    GraphNode,
    GraphNodeData,
    GraphResponse,
)


class GraphService:
    """Gráf lekérdezések és entitás profilok service-je.

    Minden metódus async és explicit JOIN-t használ a lazy loading elkerülésére.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_neighbors(
        self,
        node_id: UUID,
        node_type: str,
        depth: int = 1,
    ) -> GraphResponse | None:
        """Szomszédos node-ok és élek lekérdezése adott mélységig.

        Args:
            node_id: A középponti node UUID azonosítója.
            node_type: A középponti node típusa.
            depth: Keresési mélység (1–3).

        Returns:
            GraphResponse Cytoscape.js-kompatibilis formátumban, vagy None ha nem létezik.
        """
        # Középponti node lekérése és validálása
        center_node = await self._fetch_node(node_id=node_id, node_type=node_type)
        if center_node is None:
            return None

        nodes: list[GraphNode] = [center_node]
        edges: list[GraphEdge] = []
        visited_node_ids: set[str] = {str(node_id)}

        # BFS iteráció a megadott mélységig
        current_frontier: list[tuple[UUID, str]] = [(node_id, node_type)]

        for _level in range(depth):
            next_frontier: list[tuple[UUID, str]] = []

            for frontier_id, frontier_type in current_frontier:
                new_nodes, new_edges = await self._fetch_direct_neighbors(
                    node_id=frontier_id, node_type=frontier_type
                )

                # Csak az új (még nem látott) node-okat adjuk hozzá
                for node in new_nodes:
                    if node.data.id not in visited_node_ids:
                        nodes.append(node)
                        visited_node_ids.add(node.data.id)
                        next_frontier.append(
                            (UUID(node.data.id), node.data.node_type)
                        )

                # Ismétlődő éleket kiszűrjük
                existing_edge_ids = {e.data.id for e in edges}
                for edge in new_edges:
                    if edge.data.id not in existing_edge_ids:
                        edges.append(edge)

            current_frontier = next_frontier
            if not current_frontier:
                break

        return GraphResponse(
            nodes=nodes,
            edges=edges,
            total_nodes=len(nodes),
            total_edges=len(edges),
            center_node_id=str(node_id),
            depth=depth,
        )

    async def _fetch_node(self, node_id: UUID, node_type: str) -> GraphNode | None:
        """Egyetlen node lekérése típus alapján."""
        if node_type == "company":
            result = await self.db.execute(
                select(Company).where(Company.id == node_id)
            )
            company = result.scalar_one_or_none()
            if company is None:
                return None
            return GraphNode(
                data=GraphNodeData(
                    id=str(company.id),
                    label=company.name,
                    node_type="company",
                    meta={"tax_id": company.tax_id, "address": company.address},
                )
            )

        elif node_type == "institution":
            result = await self.db.execute(
                select(Institution).where(Institution.id == node_id)
            )
            institution = result.scalar_one_or_none()
            if institution is None:
                return None
            return GraphNode(
                data=GraphNodeData(
                    id=str(institution.id),
                    label=institution.name,
                    node_type="institution",
                    meta={"org_id": institution.org_id, "type": institution.type.value},
                )
            )

        elif node_type == "person":
            result = await self.db.execute(
                select(Person).where(Person.id == node_id)
            )
            person = result.scalar_one_or_none()
            if person is None:
                return None
            return GraphNode(
                data=GraphNodeData(
                    id=str(person.id),
                    label=person.name,
                    node_type="person",
                    meta={"birth_year": person.birth_year, "role": person.role},
                )
            )

        return None

    async def _fetch_direct_neighbors(
        self, node_id: UUID, node_type: str
    ) -> tuple[list[GraphNode], list[GraphEdge]]:
        """Közvetlen szomszédok lekérése az összes él típuson keresztül.

        Returns:
            Tuple: (nodes, edges) listák.
        """
        nodes: list[GraphNode] = []
        edges: list[GraphEdge] = []

        if node_type == "company":
            # EdgePaysContract: intézmény → cég (fordítva: a cég oldaláról)
            pays_result = await self.db.execute(
                select(EdgePaysContract, Institution, Contract)
                .join(Institution, EdgePaysContract.institution_id == Institution.id)
                .join(Contract, EdgePaysContract.contract_id == Contract.id)
                .where(EdgePaysContract.company_id == node_id)
            )
            for edge_row, institution, contract in pays_result.all():
                inst_node = GraphNode(
                    data=GraphNodeData(
                        id=str(institution.id),
                        label=institution.name,
                        node_type="institution",
                        meta={"org_id": institution.org_id},
                    )
                )
                nodes.append(inst_node)
                edges.append(
                    GraphEdge(
                        data=GraphEdgeData(
                            id=str(edge_row.id),
                            source=str(institution.id),
                            target=str(node_id),
                            edge_type="pays_contract",
                            amount=float(edge_row.amount) if edge_row.amount else None,
                            label=f"{edge_row.amount:,.0f} Ft" if edge_row.amount else None,
                            meta={"contract_id": str(contract.id), "cpv": edge_row.cpv},
                        )
                    )
                )

            # EdgeOwns: ki a cég tulajdonosa
            owns_result = await self.db.execute(
                select(EdgeOwns).where(EdgeOwns.company_id == node_id)
            )
            for owns_edge in owns_result.scalars().all():
                if owns_edge.owner_type == "person":
                    person_result = await self.db.execute(
                        select(Person).where(Person.id == owns_edge.owner_id)
                    )
                    person = person_result.scalar_one_or_none()
                    if person:
                        nodes.append(
                            GraphNode(
                                data=GraphNodeData(
                                    id=str(person.id),
                                    label=person.name,
                                    node_type="person",
                                    meta={"birth_year": person.birth_year},
                                )
                            )
                        )
                        edges.append(
                            GraphEdge(
                                data=GraphEdgeData(
                                    id=str(owns_edge.id),
                                    source=str(person.id),
                                    target=str(node_id),
                                    edge_type="owns",
                                    meta={"share_pct": float(owns_edge.share_pct) if owns_edge.share_pct else None},
                                )
                            )
                        )

        elif node_type == "institution":
            # EdgePaysContract: intézmény → cégek
            pays_result = await self.db.execute(
                select(EdgePaysContract, Company)
                .join(Company, EdgePaysContract.company_id == Company.id)
                .where(EdgePaysContract.institution_id == node_id)
            )
            for edge_row, company in pays_result.all():
                nodes.append(
                    GraphNode(
                        data=GraphNodeData(
                            id=str(company.id),
                            label=company.name,
                            node_type="company",
                            meta={"tax_id": company.tax_id},
                        )
                    )
                )
                edges.append(
                    GraphEdge(
                        data=GraphEdgeData(
                            id=str(edge_row.id),
                            source=str(node_id),
                            target=str(company.id),
                            edge_type="pays_contract",
                            amount=float(edge_row.amount) if edge_row.amount else None,
                            meta={"cpv": edge_row.cpv},
                        )
                    )
                )

        return nodes, edges

    async def get_entity_profile(
        self,
        entity_type: str,
        entity_id: UUID,
    ) -> CompanyProfile | InstitutionProfile | PersonProfile | TenderProfile | ContractProfile | None:
        """Entitás profil lekérése típus alapján, aggregált statisztikákkal.

        Args:
            entity_type: Az entitás típusa.
            entity_id: Az entitás UUID azonosítója.

        Returns:
            Típus-specifikus profil schema, vagy None ha nem található.
        """
        if entity_type == "company":
            return await self._get_company_profile(entity_id)
        elif entity_type == "institution":
            return await self._get_institution_profile(entity_id)
        elif entity_type == "person":
            return await self._get_person_profile(entity_id)
        elif entity_type == "tender":
            return await self._get_tender_profile(entity_id)
        elif entity_type == "contract":
            return await self._get_contract_profile(entity_id)
        return None

    async def _get_company_profile(self, company_id: UUID) -> CompanyProfile | None:
        """Cég profil lekérése aggregált statisztikákkal."""
        result = await self.db.execute(
            select(Company).where(Company.id == company_id)
        )
        company = result.scalar_one_or_none()
        if company is None:
            return None

        # Aggregált szerződéses értékek
        contracts_result = await self.db.execute(
            select(
                func.count(Contract.id).label("contract_count"),
                func.sum(Contract.value).label("total_value"),
            ).where(Contract.company_id == company_id)
        )
        stats = contracts_result.one()

        # Top 5 megrendelő intézmény
        top_institutions_result = await self.db.execute(
            select(
                Institution.name,
                func.sum(Contract.value).label("total"),
            )
            .join(Contract, Contract.institution_id == Institution.id)
            .where(Contract.company_id == company_id)
            .group_by(Institution.id, Institution.name)
            .order_by(func.sum(Contract.value).desc())
            .limit(5)
        )
        top_institutions = [
            {"name": row.name, "total_value": float(row.total) if row.total else 0}
            for row in top_institutions_result.all()
        ]

        return CompanyProfile(
            id=company.id,
            tax_id=company.tax_id,
            registration_no=company.registration_no,
            name=company.name,
            address=company.address,
            founded_date=company.founded_date,
            total_contract_value=float(stats.total_value) if stats.total_value else None,
            contract_count=stats.contract_count or 0,
            top_institutions=top_institutions,
        )

    async def _get_institution_profile(self, institution_id: UUID) -> InstitutionProfile | None:
        """Intézmény profil lekérése aggregált statisztikákkal."""
        result = await self.db.execute(
            select(Institution).where(Institution.id == institution_id)
        )
        institution = result.scalar_one_or_none()
        if institution is None:
            return None

        # Aggregált kiadások
        stats_result = await self.db.execute(
            select(
                func.count(Contract.id).label("contract_count"),
                func.sum(Contract.value).label("total_spent"),
            ).where(Contract.institution_id == institution_id)
        )
        stats = stats_result.one()

        # Top 5 nyertes cég
        top_companies_result = await self.db.execute(
            select(
                Company.name,
                func.sum(Contract.value).label("total"),
            )
            .join(Contract, Contract.company_id == Company.id)
            .where(Contract.institution_id == institution_id)
            .group_by(Company.id, Company.name)
            .order_by(func.sum(Contract.value).desc())
            .limit(5)
        )
        top_companies = [
            {"name": row.name, "total_value": float(row.total) if row.total else 0}
            for row in top_companies_result.all()
        ]

        return InstitutionProfile(
            id=institution.id,
            org_id=institution.org_id,
            name=institution.name,
            type=institution.type.value,
            level=institution.level,
            total_spent=float(stats.total_spent) if stats.total_spent else None,
            contract_count=stats.contract_count or 0,
            top_companies=top_companies,
        )

    async def _get_person_profile(self, person_id: UUID) -> PersonProfile | None:
        """Személy profil lekérése tulajdoni kapcsolatokkal."""
        result = await self.db.execute(
            select(Person).where(Person.id == person_id)
        )
        person = result.scalar_one_or_none()
        if person is None:
            return None

        # Tulajdoni kapcsolatok
        owned_result = await self.db.execute(
            select(Company.name, Company.id, EdgeOwns.share_pct)
            .join(EdgeOwns, EdgeOwns.company_id == Company.id)
            .where(EdgeOwns.owner_id == person_id, EdgeOwns.owner_type == "person")
        )
        owned_companies = [
            {
                "company_id": str(row.id),
                "company_name": row.name,
                "share_pct": float(row.share_pct) if row.share_pct else None,
            }
            for row in owned_result.all()
        ]

        return PersonProfile(
            id=person.id,
            name=person.name,
            birth_year=person.birth_year,
            role=person.role,
            owned_companies=owned_companies,
        )

    async def _get_tender_profile(self, tender_id: UUID) -> TenderProfile | None:
        """Tender profil lekérése."""
        result = await self.db.execute(
            select(Tender).where(Tender.id == tender_id)
        )
        tender = result.scalar_one_or_none()
        if tender is None:
            return None
        return TenderProfile.model_validate(tender)

    async def _get_contract_profile(self, contract_id: UUID) -> ContractProfile | None:
        """Szerződés profil lekérése."""
        result = await self.db.execute(
            select(Contract).where(Contract.id == contract_id)
        )
        contract = result.scalar_one_or_none()
        if contract is None:
            return None
        return ContractProfile.model_validate(contract)
