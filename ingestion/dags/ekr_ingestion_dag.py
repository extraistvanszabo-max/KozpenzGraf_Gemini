"""Airflow DAG: EKR adatok napi betöltése.

Pipeline lépések:
1. extract — Hirdetmények letöltése az EKR rendszerből
2. validate — Sémaellenőrzés és adatminőségi jelzők
3. load — Validált adatok PostgreSQL-be töltése

TaskFlow API (@task dekorátor) alapú implementáció.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from airflow.decorators import dag, task
from airflow.models import Variable

logger = logging.getLogger(__name__)

# DAG alapértelmezett argumentumok
DEFAULT_ARGS = {
    "owner": "kozpenzgraf-team",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
}


@dag(
    dag_id="ekr_ingestion_dag",
    description="EKR közbeszerzési hirdetmények napi betöltése",
    default_args=DEFAULT_ARGS,
    schedule="0 3 * * *",  # Minden nap hajnali 3-kor fut
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["ingestion", "ekr", "kozpenzgraf"],
    doc_md="""
## EKR Ingestion DAG

### Leírás
Napi rendszerességgel letölti az előző nap közzétett közbeszerzési hirdetményeket
az EKR (Elektronikus Közbeszerzési Rendszer) rendszerből.

### Pipeline lépések
1. **extract**: EKR API-ból hirdetmények letöltése (mock implementáció)
2. **validate**: Sémaellenőrzés, adatminőségi jelzők hozzárendelése
3. **load**: Validált adatok PostgreSQL upsert-je

### Konfiguráció
Az Airflow Variables-ben kell beállítani:
- `ekr_base_url`: EKR API alap URL
- `ekr_api_key`: API kulcs (opcionális)
- `database_url`: PostgreSQL kapcsolati string
    """,
)
def ekr_ingestion_dag() -> None:
    """EKR napi ingestion pipeline."""

    @task(task_id="extract")
    def extract(**context: dict) -> list[dict]:
        """EKR hirdetmények letöltése az előző napra.

        Az Airflow execution_date alapján határozza meg a letöltési időszakot.
        Az aktuális futáshoz az előző nap hirdetményeit tölti le.

        Returns:
            Raw hirdetmény adatok listája (JSON-szerializálható dict-ek).
        """
        import asyncio

        from connectors.ekr_connector import EKRConnector

        # Letöltési időszak: tegnap
        execution_date = context["ds"]  # YYYY-MM-DD string
        target_date = date.fromisoformat(execution_date) - timedelta(days=1)

        logger.info("EKR extract: %s", target_date.isoformat())

        # Airflow Variables-ből konfiguráció
        base_url = Variable.get("ekr_base_url", default_var="https://ekr.gov.hu/portal/api")
        api_key = Variable.get("ekr_api_key", default_var="")

        async def _fetch() -> list[dict]:
            async with EKRConnector(base_url=base_url, api_key=api_key) as connector:
                notices = await connector.fetch_notices(
                    date_from=target_date, date_to=target_date
                )
                # Részletek letöltése minden hirdetményhez
                raw_records = []
                for notice in notices:
                    detail = await connector.fetch_tender_detail(notice.tender_id)
                    raw_records.append(detail)
                return raw_records

        raw_records = asyncio.run(_fetch())
        logger.info("Extract kész: %d rekord", len(raw_records))
        return raw_records

    @task(task_id="validate")
    def validate(raw_records: list[dict]) -> list[dict]:
        """Raw adatok validálása — sémaellenőrzés + adatminőségi jelzők.

        Args:
            raw_records: Az extract task által visszaadott nyers adatok.

        Returns:
            Validált és tisztított rekordok listája.
        """
        from connectors.ekr_connector import EKRConnector, TenderCreate
        from validators.schema_validator import SchemaValidator

        connector = EKRConnector(base_url="")
        validator = SchemaValidator()

        # Raw dict → TenderCreate schema konverzió
        tenders: list[TenderCreate] = []
        for raw in raw_records:
            try:
                tender = connector.parse_notice(raw)
                tenders.append(tender)
            except Exception as e:
                logger.warning("Parszolási hiba: %s — %s", raw.get("tender_id"), str(e))

        # Validálás
        valid_tenders, validation_results = validator.validate_batch(tenders)

        # Statisztikák logolása
        invalid_count = len(tenders) - len(valid_tenders)
        if invalid_count > 0:
            logger.warning(
                "%d rekord érvénytelen — kiszűrve a betöltésből", invalid_count
            )

        # JSON-szerializálható formátum visszaadása
        return [t.model_dump(mode="json") for t in valid_tenders]

    @task(task_id="load")
    def load(validated_records: list[dict]) -> dict:
        """Validált rekordok betöltése PostgreSQL-be.

        Args:
            validated_records: A validate task által visszaadott rekordok.

        Returns:
            Betöltési statisztikák.
        """
        import asyncio

        from connectors.ekr_connector import TenderCreate
        from loaders.pg_loader import PostgreSQLLoader

        database_url = Variable.get(
            "database_url",
            default_var="postgresql+asyncpg://kozpenzgraf:changeme_local@localhost:5432/kozpenzgraf",
        )

        # Dict → TenderCreate visszakonverzió
        tenders = [TenderCreate(**record) for record in validated_records]

        async def _load() -> dict:
            async with PostgreSQLLoader(database_url=database_url) as loader:
                return await loader.load_tenders(tenders)

        stats = asyncio.run(_load())
        logger.info("Load kész: %s", stats)
        return stats

    # Pipeline összekötése: extract → validate → load
    raw = extract()
    validated = validate(raw)
    load(validated)


# DAG példányosítása
ekr_dag = ekr_ingestion_dag()
