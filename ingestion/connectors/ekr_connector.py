"""EKR (Elektronikus Közbeszerzési Rendszer) API Connector.

Connector a Közbeszerzési Hatóság EKR rendszeréhez.
Hirdetmények és tender adatok letöltése, parszolása.

Megjegyzés: Az EKR API egyelőre nem publikusan dokumentált RESTful API.
A connector struktúra production-ready, de az implementáció mock adatokkal tér vissza.
Valós implementációhoz az EKR rendszer hivatalos API dokumentációja szükséges.
"""

import asyncio
import logging
import random
import uuid
from datetime import date, datetime, timedelta
from typing import Any

import aiohttp
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


# --- Pydantic schemák az EKR adathoz ---


class TenderCreate(BaseModel):
    """Tender létrehozási schema — EKR raw adatból parszolva."""

    tender_id: str
    cpv: str | None = None
    estimated_value: float | None = None
    final_value: float | None = None
    currency: str = "HUF"
    notice_date: datetime | None = None
    submission_deadline: datetime | None = None
    procedure_type: str | None = None
    num_bidders: int | None = None
    # Nyers forrásadat referencia
    source_url: str | None = None
    data_quality: dict[str, Any] = Field(default_factory=dict)


class NoticeListItem(BaseModel):
    """Hirdetménylista elem — keresési találat."""

    tender_id: str
    title: str
    notice_date: datetime
    cpv: str | None = None
    estimated_value: float | None = None
    procedure_type: str | None = None


# --- EKR Connector ---


class EKRConnector:
    """Connector a Közbeszerzési Hatóság EKR rendszeréhez.

    Az osztály aszinkron HTTP kéréseket kezel rate limiting-gel
    és automatikus újrapróbálkozással (exponenciális backoff).

    Használat:
        async with EKRConnector(base_url="...", api_key="...") as connector:
            notices = await connector.fetch_notices(date_from, date_to)
    """

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        rate_limit: float = 1.0,
        timeout: int = 30,
    ) -> None:
        """EKR connector inicializálása.

        Args:
            base_url: Az EKR API alap URL-je.
            api_key: API hitelesítési kulcs.
            rate_limit: Kérések közötti minimális szünet másodpercben.
            timeout: HTTP kérés timeout másodpercben.
        """
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.rate_limit = rate_limit
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self._session: aiohttp.ClientSession | None = None
        self._last_request_time: float = 0.0

    async def __aenter__(self) -> "EKRConnector":
        """Context manager belépés — HTTP session létrehozása."""
        headers: dict[str, str] = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        self._session = aiohttp.ClientSession(headers=headers, timeout=self.timeout)
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Context manager kilépés — HTTP session lezárása."""
        if self._session:
            await self._session.close()

    async def _rate_limit_wait(self) -> None:
        """Rate limiting — kérések közötti minimális várakozás."""
        import time
        elapsed = time.monotonic() - self._last_request_time
        if elapsed < self.rate_limit:
            await asyncio.sleep(self.rate_limit - elapsed)
        self._last_request_time = time.monotonic()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def _get(self, endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Alap GET kérés rate limitinggel és retry logikával.

        Args:
            endpoint: API végpont (base_url-hez relatív).
            params: Query paraméterek.

        Returns:
            JSON válasz dict-ként.

        Raises:
            aiohttp.ClientError: HTTP hiba esetén.
        """
        await self._rate_limit_wait()
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        logger.debug("EKR API kérés: GET %s params=%s", url, params)

        # TODO: Valós EKR API implementáció — egyelőre mock válasz
        # async with self._session.get(url, params=params) as response:
        #     response.raise_for_status()
        #     return await response.json()

        # Mock válasz visszatérési érték
        return {}

    async def fetch_notices(
        self, date_from: date, date_to: date
    ) -> list[NoticeListItem]:
        """Hirdetmények letöltése időszak alapján.

        Az EKR rendszer hirdetménytárából listázza az adott időszakban
        megjelent közbeszerzési hirdetményeket.

        Args:
            date_from: Időszak kezdete (inkluzív).
            date_to: Időszak vége (inkluzív).

        Returns:
            Hirdetmény lista — NoticeListItem objektumok.

        Note:
            Jelenleg mock adatokkal tér vissza. A valós implementáció
            az EKR API paginált végpontját hívja.
        """
        logger.info(
            "EKR hirdetmények letöltése: %s – %s",
            date_from.isoformat(),
            date_to.isoformat(),
        )

        # TODO: Valós EKR API hívás implementálása
        # A következő végpont feltételezett struktúra:
        # GET /notices?dateFrom={date_from}&dateTo={date_to}&page={page}&pageSize=100

        # Mock adatok generálása fejlesztési/tesztelési célra
        return self._generate_mock_notices(date_from, date_to)

    async def fetch_tender_detail(self, tender_id: str) -> dict[str, Any]:
        """Egyedi tender részletei.

        Letölti egy konkrét közbeszerzési eljárás összes részletét,
        beleértve az ajánlattevőket, bírálati szempontokat és eredményt.

        Args:
            tender_id: Az EKR rendszerbeli tender azonosító.

        Returns:
            Raw tender adatok dict-ként.

        Note:
            Jelenleg mock adatokkal tér vissza.
        """
        logger.info("EKR tender részlet letöltése: %s", tender_id)

        # TODO: Valós EKR API hívás
        # GET /tenders/{tender_id}

        return self._generate_mock_tender_detail(tender_id)

    def parse_notice(self, raw: dict[str, Any]) -> TenderCreate:
        """Raw EKR hirdetmény adat → TenderCreate schema.

        Elvégzi a szükséges adattisztítást és típuskonverziót.

        Args:
            raw: Nyers EKR API válasz egy hirdetményhez.

        Returns:
            Validált TenderCreate schema.
        """
        # Adatminőségi jelzők összegyűjtése
        quality_flags: dict[str, Any] = {}

        # Becsült érték ellenőrzése
        estimated_value = raw.get("estimated_value")
        if not estimated_value:
            quality_flags["missing_estimated_value"] = True

        # CPV kód ellenőrzése
        cpv = raw.get("cpv_code")
        if not cpv:
            quality_flags["missing_cpv"] = True

        return TenderCreate(
            tender_id=raw["tender_id"],
            cpv=cpv,
            estimated_value=estimated_value,
            final_value=raw.get("final_value"),
            currency=raw.get("currency", "HUF"),
            notice_date=self._parse_datetime(raw.get("notice_date")),
            submission_deadline=self._parse_datetime(raw.get("submission_deadline")),
            procedure_type=raw.get("procedure_type"),
            num_bidders=raw.get("num_bidders"),
            source_url=raw.get("source_url"),
            data_quality=quality_flags,
        )

    def _parse_datetime(self, value: str | None) -> datetime | None:
        """ISO datetime string parszolása."""
        if not value:
            return None
        try:
            return datetime.fromisoformat(value)
        except (ValueError, TypeError):
            logger.warning("Érvénytelen dátum formátum: %r", value)
            return None

    # --- Mock adatgenerátorok (fejlesztési és tesztelési célra) ---

    def _generate_mock_notices(
        self, date_from: date, date_to: date
    ) -> list[NoticeListItem]:
        """Mock hirdetmény lista generálása fejlesztési célra.

        Valószerű CPV kódokat és értékeket generál a tesztelhetőség érdekében.
        """
        cpv_codes = [
            "45000000-7",  # Építési munkák
            "72000000-5",  # IT szolgáltatások
            "79000000-4",  # Üzleti szolgáltatások
            "33000000-0",  # Egészségügyi eszközök
            "60000000-8",  # Szállítási szolgáltatások
        ]
        procedure_types = [
            "Nyílt eljárás",
            "Meghívásos eljárás",
            "Tárgyalásos eljárás (előzetes közzététellel)",
            "Hirdetmény nélküli tárgyalásos eljárás",
        ]

        mock_notices: list[NoticeListItem] = []
        days_range = (date_to - date_from).days + 1

        # Napi 2-5 hirdetmény generálása
        for day_offset in range(days_range):
            notice_date = date_from + timedelta(days=day_offset)
            num_notices = random.randint(2, 5)

            for i in range(num_notices):
                tender_id = f"EKR{notice_date.strftime('%Y%m%d')}{i:04d}"
                mock_notices.append(
                    NoticeListItem(
                        tender_id=tender_id,
                        title=f"Mock közbeszerzési eljárás {tender_id}",
                        notice_date=datetime.combine(notice_date, datetime.min.time()),
                        cpv=random.choice(cpv_codes),
                        estimated_value=random.uniform(1_000_000, 500_000_000),
                        procedure_type=random.choice(procedure_types),
                    )
                )

        logger.info(
            "Mock: %d hirdetmény generálva (%s – %s)",
            len(mock_notices),
            date_from,
            date_to,
        )
        return mock_notices

    def _generate_mock_tender_detail(self, tender_id: str) -> dict[str, Any]:
        """Mock tender részlet generálása fejlesztési célra."""
        base_value = random.uniform(1_000_000, 500_000_000)
        return {
            "tender_id": tender_id,
            "title": f"Mock tender: {tender_id}",
            "cpv_code": "45000000-7",
            "estimated_value": base_value,
            "final_value": base_value * random.uniform(0.85, 1.15),
            "currency": "HUF",
            "notice_date": datetime.now().isoformat(),
            "submission_deadline": (datetime.now() + timedelta(days=30)).isoformat(),
            "procedure_type": "Nyílt eljárás",
            "num_bidders": random.randint(1, 8),
            "winner_tax_id": f"{random.randint(10000000, 99999999)}-{random.randint(1, 5)}-{random.randint(10, 99)}",
            "winner_name": f"Mock Nyertes Kft. {random.randint(1, 999)}",
            "source_url": f"https://ekr.gov.hu/portal/hirdetmenyek/{tender_id}",
        }
