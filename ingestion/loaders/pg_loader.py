"""PostgreSQL betöltő — validált rekordok upsert-je az adatbázisba.

Idempotens betöltési logika: meglévő rekordokat frissít (upsert),
új rekordokat létrehoz. A tender_id az egyedi kulcs.
"""

import logging
import uuid
from typing import Any

import asyncpg
from connectors.ekr_connector import TenderCreate

logger = logging.getLogger(__name__)


class PostgreSQLLoader:
    """Validált EKR adatok PostgreSQL-be töltése.

    Idempotens upsert műveletet végez asyncpg-vel.
    Kötegelt betöltést (batch insert) alkalmaz a teljesítmény optimalizáláshoz.
    """

    def __init__(self, database_url: str, batch_size: int = 100) -> None:
        """Loader inicializálása.

        Args:
            database_url: asyncpg kapcsolati string
                          (pl. postgresql://user:pass@host:5432/dbname).
            batch_size: Kötegelt betöltés mérete.
        """
        # asyncpg nem fogadja el az 'asyncpg+postgresql://' prefixet
        self.database_url = database_url.replace(
            "postgresql+asyncpg://", "postgresql://"
        )
        self.batch_size = batch_size
        self._pool: asyncpg.Pool | None = None

    async def __aenter__(self) -> "PostgreSQLLoader":
        """Connection pool létrehozása."""
        self._pool = await asyncpg.create_pool(
            self.database_url,
            min_size=2,
            max_size=10,
        )
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Connection pool lezárása."""
        if self._pool:
            await self._pool.close()

    async def load_tenders(self, tenders: list[TenderCreate]) -> dict[str, int]:
        """Tenderek betöltése — idempotens upsert.

        Args:
            tenders: Betöltendő tender lista.

        Returns:
            Statisztikák: {'inserted': N, 'updated': N, 'errors': N}
        """
        if not self._pool:
            raise RuntimeError("A loader nincs inicializálva (használd context manager-ként)")

        stats = {"inserted": 0, "updated": 0, "errors": 0}

        # Kötegelt feldolgozás
        for i in range(0, len(tenders), self.batch_size):
            batch = tenders[i : i + self.batch_size]
            batch_stats = await self._upsert_tender_batch(batch)
            stats["inserted"] += batch_stats["inserted"]
            stats["updated"] += batch_stats["updated"]
            stats["errors"] += batch_stats["errors"]

        logger.info(
            "Betöltés kész: %d új, %d frissített, %d hiba",
            stats["inserted"],
            stats["updated"],
            stats["errors"],
        )
        return stats

    async def _upsert_tender_batch(
        self, batch: list[TenderCreate]
    ) -> dict[str, int]:
        """Egyetlen köteg upsert-je tranzakcióban.

        Az ON CONFLICT (tender_id) DO UPDATE logika biztosítja az idempotenciát.
        """
        stats = {"inserted": 0, "updated": 0, "errors": 0}

        # Upsert SQL — tender_id egyedi kulcson konfliktus esetén frissít
        upsert_sql = """
            INSERT INTO tenders (
                id, tender_id, cpv, estimated_value, final_value,
                currency, notice_date, submission_deadline,
                procedure_type, num_bidders, data_quality
            ) VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb
            )
            ON CONFLICT (tender_id) DO UPDATE SET
                cpv = EXCLUDED.cpv,
                estimated_value = EXCLUDED.estimated_value,
                final_value = EXCLUDED.final_value,
                currency = EXCLUDED.currency,
                notice_date = EXCLUDED.notice_date,
                submission_deadline = EXCLUDED.submission_deadline,
                procedure_type = EXCLUDED.procedure_type,
                num_bidders = EXCLUDED.num_bidders,
                data_quality = EXCLUDED.data_quality,
                updated_at = now()
            RETURNING (xmax = 0) AS inserted
        """

        import json

        async with self._pool.acquire() as conn:
            async with conn.transaction():
                for tender in batch:
                    try:
                        row = await conn.fetchrow(
                            upsert_sql,
                            uuid.uuid4(),
                            tender.tender_id,
                            tender.cpv,
                            tender.estimated_value,
                            tender.final_value,
                            tender.currency,
                            tender.notice_date,
                            tender.submission_deadline,
                            tender.procedure_type,
                            tender.num_bidders,
                            json.dumps(tender.data_quality),
                        )
                        if row and row["inserted"]:
                            stats["inserted"] += 1
                        else:
                            stats["updated"] += 1
                    except Exception as e:
                        logger.error(
                            "Hiba a tender betöltésekor: %s — %s",
                            tender.tender_id,
                            str(e),
                        )
                        stats["errors"] += 1

        return stats
