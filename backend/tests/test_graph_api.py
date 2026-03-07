"""Gráf API végpontok tesztjei.

Integration tesztek: valódi adatbázis session-nel, de izolált tranzakciókban.
"""

import uuid
from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.models.contract import Contract
from app.models.edges import EdgePaysContract
from app.models.institution import Institution, InstitutionType


@pytest.fixture
async def sample_company(db_session: AsyncSession) -> Company:
    """Teszt cég létrehozása."""
    company = Company(
        id=uuid.uuid4(),
        name="Teszt Kft.",
        tax_id="12345678-2-42",
        address="1011 Budapest, Teszt u. 1.",
    )
    db_session.add(company)
    await db_session.flush()
    return company


@pytest.fixture
async def sample_institution(db_session: AsyncSession) -> Institution:
    """Teszt intézmény létrehozása."""
    institution = Institution(
        id=uuid.uuid4(),
        org_id="PIR-001234",
        name="Teszt Minisztérium",
        type=InstitutionType.ministry,
        level=1,
    )
    db_session.add(institution)
    await db_session.flush()
    return institution


@pytest.fixture
async def sample_contract(
    db_session: AsyncSession, sample_company: Company, sample_institution: Institution
) -> Contract:
    """Teszt szerződés létrehozása."""
    contract = Contract(
        id=uuid.uuid4(),
        contract_id="TESZT-2024-001",
        value=50_000_000,
        currency="HUF",
        signed_date=date(2024, 1, 15),
        company_id=sample_company.id,
        institution_id=sample_institution.id,
    )
    db_session.add(contract)
    await db_session.flush()
    return contract


@pytest.fixture
async def sample_edge(
    db_session: AsyncSession,
    sample_company: Company,
    sample_institution: Institution,
    sample_contract: Contract,
) -> EdgePaysContract:
    """Teszt él létrehozása."""
    edge = EdgePaysContract(
        id=uuid.uuid4(),
        institution_id=sample_institution.id,
        company_id=sample_company.id,
        contract_id=sample_contract.id,
        amount=50_000_000,
        cpv="45000000-7",
        source="EKR",
    )
    db_session.add(edge)
    await db_session.flush()
    return edge


class TestHealthCheck:
    """Health check végpont tesztjei."""

    async def test_health_returns_ok(self, client: AsyncClient) -> None:
        """A health check végpont 200-as választ és 'ok' státuszt ad."""
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data


class TestGraphNeighbors:
    """Szomszédsági gráf végpont tesztjei."""

    async def test_neighbors_invalid_node_type(self, client: AsyncClient) -> None:
        """Érvénytelen node_type esetén 400-as hibát ad."""
        node_id = uuid.uuid4()
        response = await client.get(
            f"/api/v1/graph/neighbors/{node_id}?node_type=invalid_type"
        )
        assert response.status_code == 400

    async def test_neighbors_nonexistent_node(self, client: AsyncClient) -> None:
        """Nem létező node esetén 404-es hibát ad."""
        node_id = uuid.uuid4()
        response = await client.get(
            f"/api/v1/graph/neighbors/{node_id}?node_type=company"
        )
        assert response.status_code == 404

    async def test_neighbors_company_with_edges(
        self,
        client: AsyncClient,
        sample_company: Company,
        sample_institution: Institution,
        sample_edge: EdgePaysContract,
    ) -> None:
        """Cég szomszédainak lekérdezése — megrendelő intézményt is visszaadja."""
        response = await client.get(
            f"/api/v1/graph/neighbors/{sample_company.id}?node_type=company&depth=1"
        )
        assert response.status_code == 200
        data = response.json()

        assert "nodes" in data
        assert "edges" in data
        assert data["center_node_id"] == str(sample_company.id)
        assert data["depth"] == 1

        # A középponti cég is benne kell legyen
        node_ids = [n["data"]["id"] for n in data["nodes"]]
        assert str(sample_company.id) in node_ids
        # A megrendelő intézmény szomszéd
        assert str(sample_institution.id) in node_ids

        # Az él megjelenik
        edge_types = [e["data"]["edge_type"] for e in data["edges"]]
        assert "pays_contract" in edge_types

    async def test_neighbors_depth_validation(self, client: AsyncClient) -> None:
        """Érvénytelen mélység esetén 422-es validációs hibát ad."""
        node_id = uuid.uuid4()
        response = await client.get(
            f"/api/v1/graph/neighbors/{node_id}?node_type=company&depth=10"
        )
        assert response.status_code == 422


class TestEntityProfile:
    """Entitás profil végpont tesztjei."""

    async def test_invalid_entity_type(self, client: AsyncClient) -> None:
        """Érvénytelen entitás típus esetén 400-as hibát ad."""
        entity_id = uuid.uuid4()
        response = await client.get(f"/api/v1/entity/unknown_type/{entity_id}")
        assert response.status_code == 400

    async def test_nonexistent_company(self, client: AsyncClient) -> None:
        """Nem létező cég esetén 404-es hibát ad."""
        entity_id = uuid.uuid4()
        response = await client.get(f"/api/v1/entity/company/{entity_id}")
        assert response.status_code == 404

    async def test_company_profile(
        self,
        client: AsyncClient,
        sample_company: Company,
        sample_contract: Contract,
    ) -> None:
        """Létező cég profiljának lekérése — alapadatok és statisztikák."""
        response = await client.get(f"/api/v1/entity/company/{sample_company.id}")
        assert response.status_code == 200
        data = response.json()

        assert data["id"] == str(sample_company.id)
        assert data["name"] == "Teszt Kft."
        assert data["tax_id"] == "12345678-2-42"
        # A szerződés statisztika megjelenik
        assert data["contract_count"] == 1
        assert data["total_contract_value"] == 50_000_000.0

    async def test_institution_profile(
        self,
        client: AsyncClient,
        sample_institution: Institution,
    ) -> None:
        """Létező intézmény profiljának lekérése."""
        response = await client.get(
            f"/api/v1/entity/institution/{sample_institution.id}"
        )
        assert response.status_code == 200
        data = response.json()

        assert data["id"] == str(sample_institution.id)
        assert data["name"] == "Teszt Minisztérium"
        assert data["type"] == "ministry"
