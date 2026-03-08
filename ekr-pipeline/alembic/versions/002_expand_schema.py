"""Expand schema: add all EKR fields + contract_bidders table

Revision ID: 002
Revises: 001
Create Date: 2024-01-02 00:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- organizations: új mezők ---
    op.add_column("organizations", sa.Column("address", sa.Text(), nullable=True))
    op.add_column("organizations", sa.Column("is_sme", sa.Boolean(), nullable=True))
    op.add_column("organizations", sa.Column("size_category", sa.String(50), nullable=True))

    # --- contracts: eljárás azonosítók ---
    op.add_column("contracts", sa.Column("procedure_order", sa.String(50), nullable=True))
    op.add_column("contracts", sa.Column("procedure_type", sa.String(200), nullable=True))
    op.add_column("contracts", sa.Column("notice_type", sa.String(300), nullable=True))
    op.add_column("contracts", sa.Column("notice_date", sa.Date(), nullable=True))
    op.add_column("contracts", sa.Column("notice_number_kh", sa.String(50), nullable=True))
    op.add_column("contracts", sa.Column("notice_number_ted", sa.String(50), nullable=True))
    op.create_index("ix_contracts_notice_date", "contracts", ["notice_date"])

    # --- contracts: ajánlatkérő ---
    op.add_column("contracts", sa.Column("buyer_main_activity", sa.String(300), nullable=True))

    # --- contracts: tárgy ---
    op.add_column("contracts", sa.Column("contract_type", sa.String(100), nullable=True))
    op.add_column("contracts", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("contracts", sa.Column("nuts_code", sa.String(20), nullable=True))
    op.create_index("ix_contracts_nuts_code", "contracts", ["nuts_code"])

    # --- contracts: értékek ---
    op.add_column("contracts", sa.Column("estimated_total_value", sa.Numeric(20, 2), nullable=True))
    op.add_column("contracts", sa.Column("estimated_total_currency", sa.String(3), nullable=True))
    op.add_column("contracts", sa.Column("original_estimated_value", sa.Numeric(20, 2), nullable=True))
    op.add_column("contracts", sa.Column("original_estimated_currency", sa.String(3), nullable=True))
    op.add_column("contracts", sa.Column("procurement_total_value", sa.Numeric(20, 2), nullable=True))
    op.add_column("contracts", sa.Column("procurement_total_currency", sa.String(3), nullable=True))
    op.add_column("contracts", sa.Column("fulfilled_value", sa.Numeric(20, 2), nullable=True))
    op.add_column("contracts", sa.Column("fulfilled_currency", sa.String(3), nullable=True))

    # --- contracts: dátumok ---
    op.add_column("contracts", sa.Column("award_decision_date", sa.Date(), nullable=True))
    op.add_column("contracts", sa.Column("performance_start_date", sa.Date(), nullable=True))
    op.add_column("contracts", sa.Column("performance_end_date", sa.Date(), nullable=True))

    # --- contracts: EU finanszírozás ---
    op.add_column("contracts", sa.Column("eu_fund_program", sa.Text(), nullable=True))
    op.add_column("contracts", sa.Column("eu_fund_id", sa.String(200), nullable=True))
    op.create_index("ix_contracts_eu_fund_id", "contracts", ["eu_fund_id"])

    # --- contracts: versenyhelyzet ---
    op.add_column("contracts", sa.Column("num_participants", sa.Integer(), nullable=True))
    op.add_column("contracts", sa.Column("num_electronic_bids", sa.Integer(), nullable=True))
    op.add_column("contracts", sa.Column("num_sme_bids", sa.Integer(), nullable=True))
    op.add_column("contracts", sa.Column("num_micro_bids", sa.Integer(), nullable=True))
    op.add_column("contracts", sa.Column("num_small_bids", sa.Integer(), nullable=True))
    op.add_column("contracts", sa.Column("num_medium_bids", sa.Integer(), nullable=True))

    # --- contracts: nyertes ---
    op.add_column("contracts", sa.Column("winner_address", sa.Text(), nullable=True))
    op.add_column("contracts", sa.Column("winner_is_sme", sa.Boolean(), nullable=True))
    op.add_column("contracts", sa.Column("winner_size", sa.String(100), nullable=True))
    op.add_column("contracts", sa.Column("won_by_consortium", sa.Boolean(), nullable=True))

    # --- contracts: alvállalkozók ---
    op.add_column("contracts", sa.Column("subcontract_value_raw", sa.Text(), nullable=True))

    # --- contracts: státusz ---
    op.add_column("contracts", sa.Column("contract_awarded", sa.Boolean(), nullable=True))
    op.add_column("contracts", sa.Column("contract_number", sa.String(100), nullable=True))
    op.add_column("contracts", sa.Column("contract_url", sa.Text(), nullable=True))
    op.add_column("contracts", sa.Column("contract_fulfilled", sa.Boolean(), nullable=True))
    op.create_index("ix_contracts_contract_number", "contracts", ["contract_number"])

    # --- contracts: keretmeg. / DBR ---
    op.add_column("contracts", sa.Column("is_framework", sa.Boolean(), nullable=True))
    op.add_column("contracts", sa.Column("is_dbr", sa.Boolean(), nullable=True))
    op.add_column("contracts", sa.Column("electronic_auction", sa.Boolean(), nullable=True))
    op.add_column("contracts", sa.Column("gpa_covered", sa.Boolean(), nullable=True))

    # --- contracts: jogorvoslat ---
    op.add_column("contracts", sa.Column("has_legal_challenge", sa.Boolean(), nullable=True))
    op.add_column("contracts", sa.Column("prior_dispute_count", sa.Integer(), nullable=True))

    # --- contract_bidders (új tábla) ---
    op.create_table(
        "contract_bidders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contract_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=True),
        sa.Column("offered_amount", sa.Numeric(20, 2), nullable=True),
        sa.Column("offered_currency", sa.String(3), nullable=True),
        sa.Column("bidder_address", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("contract_id", "org_id", name="uq_contract_bidder"),
    )
    op.create_index("ix_contract_bidders_contract_id", "contract_bidders", ["contract_id"])
    op.create_index("ix_contract_bidders_org_id", "contract_bidders", ["org_id"])


def downgrade() -> None:
    op.drop_table("contract_bidders")

    for col in [
        "prior_dispute_count", "has_legal_challenge",
        "gpa_covered", "electronic_auction", "is_dbr", "is_framework",
        "contract_fulfilled", "contract_url", "contract_number", "contract_awarded",
        "subcontract_value_raw",
        "won_by_consortium", "winner_size", "winner_is_sme", "winner_address",
        "num_medium_bids", "num_small_bids", "num_micro_bids",
        "num_sme_bids", "num_electronic_bids", "num_participants",
        "eu_fund_id", "eu_fund_program",
        "fulfilled_currency", "fulfilled_value",
        "procurement_total_currency", "procurement_total_value",
        "original_estimated_currency", "original_estimated_value",
        "estimated_total_currency", "estimated_total_value",
        "nuts_code", "description", "contract_type",
        "buyer_main_activity",
        "notice_number_ted", "notice_number_kh", "notice_date",
        "notice_type", "procedure_type", "procedure_order",
        "award_decision_date", "performance_start_date", "performance_end_date",
    ]:
        op.drop_column("contracts", col)

    for col in ["size_category", "is_sme", "address"]:
        op.drop_column("organizations", col)
