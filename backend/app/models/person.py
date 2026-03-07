"""Személy (Person) adatbázis modell — tulajdonosok és cégvezetők."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Person(Base):
    """Természetes személy node a gráfban.

    Forrás: cégbírósági adatok, tulajdonosi nyilvántartások.
    Születési év csak — teljes dátum adatvédelmi okokból nem tárolt.
    """

    __tablename__ = "persons"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    # Születési év — teljes dátum helyett, adatvédelmi szempontból
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Szerep: tulajdonos, ügyvezető, igazgatósági tag, stb.
    role: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Adatminőségi metaadatok
    data_quality: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<Person id={self.id} name={self.name!r}>"
