"""SQLAlchemy modelek — közpénz entitások adatbázis reprezentációja.

Az összes modelt importálni kell, hogy az Alembic megtalálja a metadata-ban.
"""

from app.db import Base
from app.models.company import Company
from app.models.contract import Contract
from app.models.edges import EdgeOwns, EdgePaysContract, EdgeSubcontracts
from app.models.funding_source import FundingSource
from app.models.institution import Institution
from app.models.person import Person
from app.models.tender import Tender

__all__ = [
    "Base",
    "Company",
    "Person",
    "Institution",
    "FundingSource",
    "Tender",
    "Contract",
    "EdgePaysContract",
    "EdgeOwns",
    "EdgeSubcontracts",
]
