"""Initial staging schema

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- ekr_raw ---
    op.create_table(
        "ekr_raw",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_file", sa.String(500), nullable=False),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("row_hash", sa.String(64), nullable=False),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ekr_raw_row_hash", "ekr_raw", ["row_hash"], unique=True)

    # --- organizations ---
    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("tax_id", sa.String(20), nullable=True),
        sa.Column("org_type", sa.String(200), nullable=True),
        sa.Column(
            "first_seen",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_organizations_name", "organizations", ["name"])
    op.create_index("ix_organizations_tax_id", "organizations", ["tax_id"], unique=True)

    # --- contracts ---
    op.create_table(
        "contracts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("procedure_id", sa.String(100), nullable=False),
        sa.Column("subject", sa.Text(), nullable=True),
        sa.Column("cpv_code", sa.String(50), nullable=True),
        sa.Column("contract_value", sa.Numeric(20, 2), nullable=True),
        sa.Column("contract_currency", sa.String(3), nullable=False),
        sa.Column("contract_date", sa.Date(), nullable=True),
        sa.Column("eu_funded", sa.Boolean(), nullable=True),
        sa.Column("has_subcontractors", sa.Boolean(), nullable=True),
        sa.Column("bid_count", sa.Integer(), nullable=True),
        sa.Column("subcontractors_raw", sa.Text(), nullable=True),
        sa.Column("raw_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["raw_id"], ["ekr_raw.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_contracts_procedure_id", "contracts", ["procedure_id"], unique=True)
    op.create_index("ix_contracts_contract_date", "contracts", ["contract_date"])
    op.create_index("ix_contracts_cpv_code", "contracts", ["cpv_code"])
    op.create_index("ix_contracts_raw_id", "contracts", ["raw_id"])

    # --- contract_parties ---
    op.create_table(
        "contract_parties",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contract_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("contract_id", "org_id", "role", name="uq_contract_party"),
    )
    op.create_index("ix_contract_parties_contract_id", "contract_parties", ["contract_id"])
    op.create_index("ix_contract_parties_org_id", "contract_parties", ["org_id"])

    # --- sync_state ---
    op.create_table(
        "sync_state",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.String(100), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("synced_count", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entity_type", name="uq_sync_state_entity_type"),
    )


def downgrade() -> None:
    op.drop_table("sync_state")
    op.drop_table("contract_parties")
    op.drop_table("contracts")
    op.drop_table("organizations")
    op.drop_table("ekr_raw")
