"""Initial schema — KözpénzGráf alap adatbázis struktúra.

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00.000000

Létrehozza az összes alap táblát és indexet a KözpénzGráf adatmodellhez.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# Revision azonosítók
revision: str = "0001"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    """Sémák létrehozása."""

    # --- Enum típusok ---
    institution_type_enum = postgresql.ENUM(
        "ministry", "agency", "soe", "municipality",
        name="institution_type_enum",
        create_type=True,
    )
    institution_type_enum.create(op.get_bind(), checkfirst=True)

    source_type_enum = postgresql.ENUM(
        "procurement", "grant", "eu_shared", "eu_direct",
        "state_aid", "cap", "municipal", "foreign", "general_spend",
        name="source_type_enum",
        create_type=True,
    )
    source_type_enum.create(op.get_bind(), checkfirst=True)

    # --- companies tábla ---
    op.create_table(
        "companies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tax_id", sa.String(20), nullable=True),
        sa.Column("registration_no", sa.String(50), nullable=True),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("address", sa.String(1000), nullable=True),
        sa.Column("founded_date", sa.Date(), nullable=True),
        sa.Column("data_quality", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tax_id"),
    )
    op.create_index("ix_companies_tax_id", "companies", ["tax_id"])
    op.create_index("ix_companies_name", "companies", ["name"])

    # --- persons tábla ---
    op.create_table(
        "persons",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("birth_year", sa.Integer(), nullable=True),
        sa.Column("role", sa.String(200), nullable=True),
        sa.Column("data_quality", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_persons_name", "persons", ["name"])

    # --- institutions tábla ---
    op.create_table(
        "institutions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", sa.String(100), nullable=True),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column(
            "type",
            sa.Enum(
                "ministry", "agency", "soe", "municipality",
                name="institution_type_enum",
                create_constraint=False,
            ),
            nullable=False,
        ),
        sa.Column("level", sa.Integer(), nullable=True),
        sa.Column("data_quality", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id"),
    )
    op.create_index("ix_institutions_org_id", "institutions", ["org_id"])
    op.create_index("ix_institutions_name", "institutions", ["name"])

    # --- funding_sources tábla ---
    op.create_table(
        "funding_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "source_type",
            sa.Enum(
                "procurement", "grant", "eu_shared", "eu_direct",
                "state_aid", "cap", "municipal", "foreign", "general_spend",
                name="source_type_enum",
                create_constraint=False,
            ),
            nullable=False,
        ),
        sa.Column("source_system", sa.String(200), nullable=True),
        sa.Column("program", sa.String(500), nullable=True),
        sa.Column("fund", sa.String(200), nullable=True),
        sa.Column("payer_org_id", sa.String(100), nullable=True),
        sa.Column("cofinancing_ratio", postgresql.JSONB(), nullable=True),
        sa.Column("data_quality_flags", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_funding_sources_source_type", "funding_sources", ["source_type"])
    op.create_index("ix_funding_sources_payer_org_id", "funding_sources", ["payer_org_id"])

    # --- tenders tábla ---
    op.create_table(
        "tenders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tender_id", sa.String(100), nullable=False),
        sa.Column("cpv", sa.String(20), nullable=True),
        sa.Column("estimated_value", sa.Numeric(20, 2), nullable=True),
        sa.Column("final_value", sa.Numeric(20, 2), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="HUF"),
        sa.Column("notice_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submission_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("procedure_type", sa.String(200), nullable=True),
        sa.Column("num_bidders", sa.Integer(), nullable=True),
        sa.Column("data_quality", postgresql.JSONB(), nullable=True),
        sa.Column(
            "funding_source_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["funding_source_id"], ["funding_sources.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tender_id"),
    )
    op.create_index("ix_tenders_tender_id", "tenders", ["tender_id"])
    op.create_index("ix_tenders_cpv", "tenders", ["cpv"])
    op.create_index("ix_tenders_notice_date", "tenders", ["notice_date"])
    op.create_index("ix_tenders_funding_source_id", "tenders", ["funding_source_id"])

    # --- contracts tábla ---
    op.create_table(
        "contracts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contract_id", sa.String(100), nullable=False),
        sa.Column("tender_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("value", sa.Numeric(20, 2), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="HUF"),
        sa.Column("signed_date", sa.Date(), nullable=True),
        sa.Column("amendments_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latest_amended_value", sa.Numeric(20, 2), nullable=True),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("data_quality", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("contract_id"),
    )
    op.create_index("ix_contracts_contract_id", "contracts", ["contract_id"])
    op.create_index("ix_contracts_tender_id", "contracts", ["tender_id"])
    op.create_index("ix_contracts_company_id", "contracts", ["company_id"])
    op.create_index("ix_contracts_institution_id", "contracts", ["institution_id"])
    op.create_index("ix_contracts_signed_date", "contracts", ["signed_date"])

    # --- edge_pays_contract tábla ---
    op.create_table(
        "edge_pays_contract",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contract_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount", sa.Numeric(20, 2), nullable=True),
        sa.Column("payment_date", sa.Date(), nullable=True),
        sa.Column("cpv", sa.String(20), nullable=True),
        sa.Column("source", sa.String(100), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_edge_pays_institution_id", "edge_pays_contract", ["institution_id"])
    op.create_index("ix_edge_pays_company_id", "edge_pays_contract", ["company_id"])
    op.create_index("ix_edge_pays_contract_id", "edge_pays_contract", ["contract_id"])
    op.create_index("ix_edge_pays_payment_date", "edge_pays_contract", ["payment_date"])

    # --- edge_owns tábla ---
    op.create_table(
        "edge_owns",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_type", sa.String(20), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("share_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_edge_owns_owner_id", "edge_owns", ["owner_id"])
    op.create_index("ix_edge_owns_company_id", "edge_owns", ["company_id"])

    # --- edge_subcontracts tábla ---
    op.create_table(
        "edge_subcontracts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contractor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subcontractor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contract_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tier", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("estimated_share_pct", sa.Numeric(5, 2), nullable=True),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["contractor_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subcontractor_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_edge_sub_contractor_id", "edge_subcontracts", ["contractor_id"])
    op.create_index("ix_edge_sub_subcontractor_id", "edge_subcontracts", ["subcontractor_id"])
    op.create_index("ix_edge_sub_contract_id", "edge_subcontracts", ["contract_id"])


def downgrade() -> None:
    """Sémák törlése (fordított sorrendben, FK-k miatt)."""
    op.drop_table("edge_subcontracts")
    op.drop_table("edge_owns")
    op.drop_table("edge_pays_contract")
    op.drop_table("contracts")
    op.drop_table("tenders")
    op.drop_table("funding_sources")
    op.drop_table("institutions")
    op.drop_table("persons")
    op.drop_table("companies")

    # Enum típusok törlése
    op.execute("DROP TYPE IF EXISTS institution_type_enum")
    op.execute("DROP TYPE IF EXISTS source_type_enum")
