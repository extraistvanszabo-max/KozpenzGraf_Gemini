"""ETL: EKR CSV export → PostgreSQL staging adatbázis.

Használat:
    python -m etl.load_ekr path/to/ekr_export.csv
    python -m etl.load_ekr path/to/ekr_export.csv --database-url postgresql+psycopg2://...
"""

import argparse
import hashlib
import json
import logging
import re
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from rapidfuzz import fuzz, process
from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from db.models import Base, Contract, ContractBidder, ContractParty, EkrRaw, Organization

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# =============================================================================
# Magyar oszlopnév → angol belső név — teljes mapping
# =============================================================================

COLUMN_MAP: dict[str, str] = {
    # Eljárás azonosítók
    "EKR/KBE eljárás azonosító": "procedure_id",
    "Eljárásrend": "procedure_order",
    "Eljárás fajtája": "procedure_type",
    "Hirdetmény típus": "notice_type",
    "Hirdetmény közzétételének dátuma": "notice_date",
    "A hirdetmény Közbeszerzési Értesítő iktatószáma": "notice_number_kh",
    "A hirdetmény TED azonosítója": "notice_number_ted",

    # Ajánlatkérő
    "Ajánlatkérő szervezet neve (Eredménytájékoztató közzétételének időpontjában)": "buyer_name",
    "Ajánlatkérő nemzeti azonosítószáma (Eredménytájékoztató közzétételének időpontjában)": "buyer_tax_id",
    "Ajánlatkérő szervezet típusa": "buyer_type",
    "Ajánlatkérő szervezet főtevékenysége": "buyer_main_activity",
    "ETE/ERTE I.1) Ajánlatkérő cím (Eredménytájékoztató közzétételének időpontjában) agg": "buyer_address_raw",

    # Lebonyolító
    "ETE/ERTE I.1) Lebonyolító szervezet neve (Eredménytájékoztató közzétételének időpontjában) agg": "facilitator_name",
    "ETE/ERTE I.1) Lebonyolító nemzeti azonosítószáma (Eredménytájékoztató közzétételének időpontjában) agg": "facilitator_tax_id",

    # Tárgy
    "Eljárás tárgya": "subject",
    "ETE/ERTE II.1) A közbeszerzés fő tárgya/ Szerződés típusa": "contract_type",
    "ETE/ERTE II.1) Közbeszerzés leírása": "description",
    "Fő CPV kód(ok)": "cpv_code",
    "Teljesítés helye NUTS-kód(ok)": "nuts_code",

    # Értékek
    "BT-27 Becsült teljes érték áfa nélkül összértéke": "estimated_total_value",
    "BT-27 Becsült teljes érték áfa nélkül összértéke pénznem": "estimated_total_currency",
    "A szerződés/rész eredetileg becsült összértéke": "original_estimated_value",
    "A szerződés/rész eredetileg becsült összértéke Pénznem": "original_estimated_currency",
    "A beszerzés végleges összértéke": "procurement_total_value",
    "A beszerzés végleges összértéke pénznem": "procurement_total_currency",
    "A szerződés/rész végleges összértéke": "contract_value",
    "A szerződés/rész végleges összértéke pénznem": "contract_currency",
    "Teljesített nettó ellenérték": "fulfilled_value",
    "Teljesített nettó ellenérték pénznem": "fulfilled_currency",

    # Dátumok
    "Szerződés megkötésének dátuma": "contract_date",
    "ETE/ERTE V.) BT-1451 Nyertesről/koncesszió odaítéléséről szóló döntés dátuma": "award_decision_date",
    "ETE/ERTE II.2.7) A szerződés, a keretmegállapodás vagy a dinamikus beszerzési rendszer Kezdés dátuma": "performance_start_date",
    "ETE/ERTE II.2.7) A szerződés, a keretmegállapodás vagy a dinamikus beszerzési rendszer Befejezés dátuma": "performance_end_date",

    # EU finanszírozás
    "A beszerzés európai uniós alapokból finanszírozott projekttel és/vagy programmal kapcsolatos": "eu_funded",
    "BT-722 Uniós alapok programjai": "eu_fund_program",
    "ETE/ERTE BT-5011 Uniós alapok finanszírozási azonosítója agg": "eu_fund_id",

    # Versenyhelyzet
    "Beérkezett ajánlatok száma": "bid_count",
    "ETE/ERTE V.) (BT-759) (BT-760) Beérkezett részvételi jelentkezések száma": "num_participants",
    "ETE/ERTE V.) Elektronikus úton beérkezett ajánlatok vagy pályaművek száma": "num_electronic_bids",
    "BT-759 BT-760 KKV ajánlatok száma": "num_sme_bids",
    "ETE/ERTE V.) (BT-759) (BT-760) Mikrovállalkozásoktól érkezett ajánlatok vagy résztvevő mikrovállalkozások száma": "num_micro_bids",
    "ETE/ERTE V.) (BT-759) (BT-760) Kisvállalkozásoktól érkezett ajánlatok vagy résztvevő kisvállalkozások száma": "num_small_bids",
    "ETE/ERTE V.) (BT-759) (BT-760) Középvállalkozásoktól érkezett ajánlatok vagy résztvevő középvállalkozások száma": "num_medium_bids",

    # Nyertes
    "Nyertes ajánlattevő neve": "winner_name",
    "Nyertes ajánlattevő adószáma (adóazonosító jele)": "winner_tax_id",
    "Nyertes ajánlattevő postai címe": "winner_address",
    "Nyertes ajánlattevő kkv": "winner_is_sme",
    "ETE/ERTE V.) BT-165 A szerződő ajánlattevő/nyertes pályázó/koncesszióra jogosult szervezet mérete agg": "winner_size",
    "A szerződést gazdasági szereplők csoportosulása nyerte el": "won_by_consortium",

    # Alvállalkozók
    "Alvállalkozók igénybevétele a szerződés teljesítéséhez": "has_subcontractors",
    "Alvállalkozó(k) megnevezése, adószáma, címe": "subcontractors_raw",
    "ETE/ERTE V.2) A szerződés alvállalkozók, illetve harmadik személyek bevonásával történő teljesítésének értéke áfa nélkül agg": "subcontract_value_raw",

    # Összes ajánlattevő (multi-value, → contract_bidders tábla)
    "ETE/ERTE V.) Összes beérkezett ajánlat/ajánlattevő neve agg": "all_bidder_names",
    "ETE/ERTE V.) Összes beérkezett ajánlat/ajánlattevő adószáma agg": "all_bidder_tax_ids",
    "BT-720 Összes beérkezett ajánlat megajánlott összeg": "all_bidder_amounts",
    "BT-720 Összes beérkezett ajánlat megajánlott összeg pénznem": "all_bidder_currencies",
    "ETE/ERTE BT-171 Összes beérkezett ajánlat rangsora agg": "all_bidder_ranks",
    "ETE/ERTE V.) Összes beérkezett ajánlat/ajánlattevő cím agg": "all_bidder_addresses",

    # Szerződés státusz
    "Szerződés/rész odaítélésre került": "contract_awarded",
    "ETE/ERTE V.) A szerződés száma": "contract_number",
    "ETE/ERTE V.2) BT-151 A szerződés publikusan elérhető URL címe": "contract_url",
    "Szerződés teljesítve": "contract_fulfilled",

    # Keretmegállapodás / DBR
    "A hirdetmény keretmegállapodás megkötésére irányul": "is_framework",
    "Dinamikus beszerzési rendszer (DBR) került létrehozásra": "is_dbr",
    "ETE/ERTE IV.1) Elektronikus árlejtést alkalmaztak": "electronic_auction",
    "ETE/ERTE IV.1.8) A szerződés a közbeszerzési megállapodás (GPA) hatálya alá tartozik": "gpa_covered",

    # Jogorvoslat
    "Az adott eljárásra nézve történt jogorvoslat?": "has_legal_challenge",
    "V.5.1) BT-712 Előzetes vitarendezést kérelmezők száma": "prior_dispute_count",
}

# Csak a közvetlen contract mezőkre vonatkozó leképezés (nem multi-value)
CONTRACT_FIELDS = {
    "procedure_order", "procedure_type", "notice_type", "notice_date",
    "notice_number_kh", "notice_number_ted", "buyer_main_activity",
    "subject", "contract_type", "description", "cpv_code", "nuts_code",
    "estimated_total_value", "estimated_total_currency",
    "original_estimated_value", "original_estimated_currency",
    "procurement_total_value", "procurement_total_currency",
    "contract_value", "contract_currency",
    "fulfilled_value", "fulfilled_currency",
    "contract_date", "award_decision_date",
    "performance_start_date", "performance_end_date",
    "eu_funded", "eu_fund_program", "eu_fund_id",
    "bid_count", "num_participants", "num_electronic_bids",
    "num_sme_bids", "num_micro_bids", "num_small_bids", "num_medium_bids",
    "winner_address", "winner_is_sme", "winner_size", "won_by_consortium",
    "has_subcontractors", "subcontractors_raw", "subcontract_value_raw",
    "contract_awarded", "contract_number", "contract_url", "contract_fulfilled",
    "is_framework", "is_dbr", "electronic_auction", "gpa_covered",
    "has_legal_challenge", "prior_dispute_count",
}

# =============================================================================
# Segédfüggvények
# =============================================================================

def compute_hash(row_data: dict) -> str:
    serialized = json.dumps(row_data, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(serialized.encode()).hexdigest()


def is_null(val) -> bool:
    return val is None or (isinstance(val, float) and pd.isna(val)) or str(val).strip() in ("", "nan")


def clean_tax_id(raw) -> Optional[str]:
    if is_null(raw):
        return None
    match = re.search(r"\d{8,11}", str(raw))
    return match.group(0) if match else None


def parse_date(raw) -> Optional[date]:
    if is_null(raw):
        return None
    s = str(raw).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%Y.%m.%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_bool(raw) -> Optional[bool]:
    if is_null(raw):
        return None
    s = str(raw).strip().lower()
    if s in ("igen", "yes", "true", "1", "van"):
        return True
    if s in ("nem", "no", "false", "0", "nincs adat", "nincs"):
        return False
    return None


def parse_numeric(raw) -> Optional[float]:
    if is_null(raw):
        return None
    s = str(raw).strip().replace("\xa0", "").replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def parse_int(raw) -> Optional[int]:
    val = parse_numeric(raw)
    return int(val) if val is not None else None


def split_pipe(raw) -> list[str]:
    if is_null(raw):
        return []
    return [s.strip() for s in str(raw).split("|") if s.strip()]


def str_or_none(raw) -> Optional[str]:
    if is_null(raw):
        return None
    s = str(raw).strip()
    return s if s else None


# =============================================================================
# Szervezet cache
# =============================================================================

class OrgCache:
    FUZZY_THRESHOLD = 92

    def __init__(self, session: Session):
        self._session = session
        self._by_tax: dict[str, uuid.UUID] = {}
        self._by_name: dict[str, uuid.UUID] = {}
        self._reload()

    def _reload(self):
        orgs = self._session.execute(select(Organization)).scalars().all()
        self._by_tax.clear()
        self._by_name.clear()
        for org in orgs:
            if org.tax_id:
                self._by_tax[org.tax_id] = org.id
            self._by_name[org.name] = org.id

    def get_or_create(
        self,
        name: str,
        tax_id: Optional[str] = None,
        org_type: Optional[str] = None,
        address: Optional[str] = None,
        is_sme: Optional[bool] = None,
        size_category: Optional[str] = None,
    ) -> uuid.UUID:
        # 1. Pontos adószám
        if tax_id and tax_id in self._by_tax:
            org_id = self._by_tax[tax_id]
            self._enrich(org_id, address, is_sme, size_category)
            return org_id

        # 2. Fuzzy névazonosítás
        if self._by_name:
            result = process.extractOne(
                name,
                list(self._by_name.keys()),
                scorer=fuzz.token_sort_ratio,
                score_cutoff=self.FUZZY_THRESHOLD,
            )
            if result:
                matched_name = result[0]
                existing_id = self._by_name[matched_name]
                if tax_id:
                    org = self._session.get(Organization, existing_id)
                    if org and not org.tax_id:
                        org.tax_id = tax_id
                        self._by_tax[tax_id] = existing_id
                self._enrich(existing_id, address, is_sme, size_category)
                return existing_id

        # 3. Új szervezet
        org_id = uuid.uuid4()
        now = datetime.utcnow()
        org = Organization(
            id=org_id,
            name=name,
            tax_id=tax_id[:20] if tax_id else tax_id,
            org_type=org_type,
            address=address,
            is_sme=is_sme,
            size_category=size_category[:50] if size_category else size_category,
            first_seen=now,
            last_seen=now,
        )
        self._session.add(org)
        self._by_name[name] = org_id
        if tax_id:
            self._by_tax[tax_id] = org_id
        return org_id

    def _enrich(
        self,
        org_id: uuid.UUID,
        address: Optional[str],
        is_sme: Optional[bool],
        size_category: Optional[str],
    ):
        """Meglévő szervezet kiegészítése ha van új adat."""
        if not any([address, is_sme is not None, size_category]):
            return
        org = self._session.get(Organization, org_id)
        if not org:
            return
        if address and not org.address:
            org.address = address
        if is_sme is not None and org.is_sme is None:
            org.is_sme = is_sme
        if size_category and not org.size_category:
            org.size_category = size_category[:50]
        org.last_seen = datetime.utcnow()


# =============================================================================
# CSV betöltés
# =============================================================================

def load_csv(path: Path) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "utf-8", "latin-1", "cp1250"):
        try:
            df = pd.read_csv(path, encoding=encoding, low_memory=False, dtype=str)
            log.info(f"CSV betöltve: {len(df)} sor, encoding={encoding}")
            return df
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Nem sikerült dekódolni: {path}")


# =============================================================================
# Sor feldolgozás
# =============================================================================

def process_row(
    mapped: dict,
    raw_id: uuid.UUID,
    session: Session,
    org_cache: OrgCache,
) -> tuple[Optional[Contract], list]:
    procedure_id = str(mapped.get("procedure_id") or "").strip()
    if not procedure_id:
        return None, []

    existing = session.execute(
        select(Contract).where(Contract.procedure_id == procedure_id)
    ).scalar_one_or_none()
    if existing:
        return None, []

    contract = Contract(
        id=uuid.uuid4(),
        procedure_id=procedure_id,
        raw_id=raw_id,
        # Azonosítók
        procedure_order=str_or_none(mapped.get("procedure_order")),
        procedure_type=str_or_none(mapped.get("procedure_type")),
        notice_type=str_or_none(mapped.get("notice_type")),
        notice_date=parse_date(mapped.get("notice_date")),
        notice_number_kh=str_or_none(mapped.get("notice_number_kh")),
        notice_number_ted=str_or_none(mapped.get("notice_number_ted")),
        # Ajánlatkérő
        buyer_main_activity=str_or_none(mapped.get("buyer_main_activity")),
        # Tárgy
        subject=str_or_none(mapped.get("subject")),
        contract_type=str_or_none(mapped.get("contract_type")),
        description=str_or_none(mapped.get("description")),
        cpv_code=str_or_none(mapped.get("cpv_code")),
        nuts_code=str_or_none(mapped.get("nuts_code")),
        # Értékek
        estimated_total_value=parse_numeric(mapped.get("estimated_total_value")),
        estimated_total_currency=str_or_none(mapped.get("estimated_total_currency")),
        original_estimated_value=parse_numeric(mapped.get("original_estimated_value")),
        original_estimated_currency=str_or_none(mapped.get("original_estimated_currency")),
        procurement_total_value=parse_numeric(mapped.get("procurement_total_value")),
        procurement_total_currency=str_or_none(mapped.get("procurement_total_currency")),
        contract_value=parse_numeric(mapped.get("contract_value")),
        contract_currency=str_or_none(mapped.get("contract_currency")) or "HUF",
        fulfilled_value=parse_numeric(mapped.get("fulfilled_value")),
        fulfilled_currency=str_or_none(mapped.get("fulfilled_currency")),
        # Dátumok
        contract_date=parse_date(mapped.get("contract_date")),
        award_decision_date=parse_date(mapped.get("award_decision_date")),
        performance_start_date=parse_date(mapped.get("performance_start_date")),
        performance_end_date=parse_date(mapped.get("performance_end_date")),
        # EU
        eu_funded=parse_bool(mapped.get("eu_funded")),
        eu_fund_program=str_or_none(mapped.get("eu_fund_program")),
        eu_fund_id=str_or_none(mapped.get("eu_fund_id")),
        # Verseny
        bid_count=parse_int(mapped.get("bid_count")),
        num_participants=parse_int(mapped.get("num_participants")),
        num_electronic_bids=parse_int(mapped.get("num_electronic_bids")),
        num_sme_bids=parse_int(mapped.get("num_sme_bids")),
        num_micro_bids=parse_int(mapped.get("num_micro_bids")),
        num_small_bids=parse_int(mapped.get("num_small_bids")),
        num_medium_bids=parse_int(mapped.get("num_medium_bids")),
        # Nyertes
        winner_address=str_or_none(mapped.get("winner_address")),
        winner_is_sme=parse_bool(mapped.get("winner_is_sme")),
        winner_size=(s[:100] if (s := str_or_none(mapped.get("winner_size"))) else s),
        won_by_consortium=parse_bool(mapped.get("won_by_consortium")),
        # Alvállalkozók
        has_subcontractors=parse_bool(mapped.get("has_subcontractors")),
        subcontractors_raw=str_or_none(mapped.get("subcontractors_raw")),
        subcontract_value_raw=str_or_none(mapped.get("subcontract_value_raw")),
        # Státusz
        contract_awarded=parse_bool(mapped.get("contract_awarded")),
        contract_number=(cn[:100] if (cn := str_or_none(mapped.get("contract_number"))) else cn),
        contract_url=str_or_none(mapped.get("contract_url")),
        contract_fulfilled=parse_bool(mapped.get("contract_fulfilled")),
        # Keretmeg. / DBR
        is_framework=parse_bool(mapped.get("is_framework")),
        is_dbr=parse_bool(mapped.get("is_dbr")),
        electronic_auction=parse_bool(mapped.get("electronic_auction")),
        gpa_covered=parse_bool(mapped.get("gpa_covered")),
        # Jogorvoslat
        has_legal_challenge=parse_bool(mapped.get("has_legal_challenge")),
        prior_dispute_count=parse_int(mapped.get("prior_dispute_count")),
    )

    inserts = []  # (stmt,) tuples to execute after flush

    # --- Ajánlatkérők ---
    buyer_names = split_pipe(mapped.get("buyer_name"))
    buyer_tax_ids = split_pipe(mapped.get("buyer_tax_id"))
    buyer_types = split_pipe(mapped.get("buyer_type"))

    for i, buyer_name in enumerate(buyer_names):
        tax_id = clean_tax_id(buyer_tax_ids[i] if i < len(buyer_tax_ids) else None)
        org_type = buyer_types[i] if i < len(buyer_types) else None
        org_id = org_cache.get_or_create(buyer_name, tax_id, org_type)
        inserts.append(("party", dict(
            id=uuid.uuid4(), contract_id=contract.id, org_id=org_id, role="buyer"
        )))

    # --- Nyertesek ---
    winner_names = split_pipe(mapped.get("winner_name"))
    winner_tax_ids = split_pipe(mapped.get("winner_tax_id"))
    winner_size = (s[:50] if (s := str_or_none(mapped.get("winner_size"))) else s)
    winner_is_sme = parse_bool(mapped.get("winner_is_sme"))
    winner_address = str_or_none(mapped.get("winner_address"))

    for i, winner_name in enumerate(winner_names):
        tax_id = clean_tax_id(winner_tax_ids[i] if i < len(winner_tax_ids) else None)
        org_id = org_cache.get_or_create(
            winner_name, tax_id,
            is_sme=winner_is_sme,
            size_category=winner_size,
            address=winner_address,
        )
        inserts.append(("party", dict(
            id=uuid.uuid4(), contract_id=contract.id, org_id=org_id, role="winner"
        )))

    # --- Lebonyolítók ---
    facilitator_names = split_pipe(mapped.get("facilitator_name"))
    facilitator_tax_ids = split_pipe(mapped.get("facilitator_tax_id"))

    for i, fac_name in enumerate(facilitator_names):
        tax_id = clean_tax_id(facilitator_tax_ids[i] if i < len(facilitator_tax_ids) else None)
        org_id = org_cache.get_or_create(fac_name, tax_id)
        inserts.append(("party", dict(
            id=uuid.uuid4(), contract_id=contract.id, org_id=org_id, role="facilitator"
        )))

    # --- Összes ajánlattevő → contract_bidders ---
    all_names = split_pipe(mapped.get("all_bidder_names"))
    all_tax_ids = split_pipe(mapped.get("all_bidder_tax_ids"))
    all_amounts = split_pipe(mapped.get("all_bidder_amounts"))
    all_currencies = split_pipe(mapped.get("all_bidder_currencies"))
    all_ranks = split_pipe(mapped.get("all_bidder_ranks"))
    all_addresses = split_pipe(mapped.get("all_bidder_addresses"))

    for i, bidder_name in enumerate(all_names):
        tax_id = clean_tax_id(all_tax_ids[i] if i < len(all_tax_ids) else None)
        address = all_addresses[i] if i < len(all_addresses) else None
        org_id = org_cache.get_or_create(bidder_name, tax_id, address=address or None)
        rank_raw = all_ranks[i] if i < len(all_ranks) else None
        amount_raw = all_amounts[i] if i < len(all_amounts) else None
        currency_raw = all_currencies[i] if i < len(all_currencies) else None
        inserts.append(("bidder", dict(
            id=uuid.uuid4(),
            contract_id=contract.id,
            org_id=org_id,
            rank=parse_int(rank_raw),
            offered_amount=parse_numeric(amount_raw),
            offered_currency=str_or_none(currency_raw),
            bidder_address=str_or_none(address),
        )))

    return contract, inserts


# =============================================================================
# Main
# =============================================================================

def main() -> None:
    import os

    parser = argparse.ArgumentParser(description="EKR CSV → PostgreSQL ETL")
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args()

    db_url = args.database_url or os.environ.get("DATABASE_URL")
    if not db_url:
        raise RuntimeError("DATABASE_URL nincs beállítva")

    engine = create_engine(db_url)
    df = load_csv(args.csv_path)

    rename_map = {k: v for k, v in COLUMN_MAP.items() if k in df.columns}
    missing = [k for k in COLUMN_MAP if k not in df.columns]
    if missing:
        log.warning(f"Hiányzó oszlopok ({len(missing)} db): {missing[:5]}...")
    df = df.rename(columns=rename_map)

    stats = {"processed": 0, "inserted": 0, "skipped_dup": 0, "errors": 0}
    source_file = args.csv_path.name

    with Session(engine) as session:
        org_cache = OrgCache(session)

        for idx, row in df.iterrows():
            stats["processed"] += 1
            try:
                with session.begin_nested():
                    row_dict = {k: (v if pd.notna(v) else None) for k, v in row.to_dict().items()}
                    row_hash = compute_hash(row_dict)

                    if session.execute(
                        select(EkrRaw).where(EkrRaw.row_hash == row_hash)
                    ).scalar_one_or_none():
                        stats["skipped_dup"] += 1
                        continue

                    raw = EkrRaw(
                        id=uuid.uuid4(),
                        source_file=source_file,
                        row_hash=row_hash,
                        data=row_dict,
                    )
                    session.add(raw)
                    session.flush()

                    mapped = {v: row_dict.get(v) for v in COLUMN_MAP.values()}
                    contract, inserts = process_row(mapped, raw.id, session, org_cache)

                    if contract:
                        session.add(contract)
                        session.flush()

                        for kind, vals in inserts:
                            if kind == "party":
                                session.execute(
                                    pg_insert(ContractParty).values(**vals)
                                    .on_conflict_do_nothing(constraint="uq_contract_party")
                                )
                            elif kind == "bidder":
                                session.execute(
                                    pg_insert(ContractBidder).values(**vals)
                                    .on_conflict_do_nothing(constraint="uq_contract_bidder")
                                )

                        stats["inserted"] += 1

            except Exception as e:
                log.warning(f"Sor {idx} hiba: {e}")
                stats["errors"] += 1
                org_cache._reload()

            if stats["processed"] % 500 == 0:
                session.commit()
                log.info(f"Haladás: {stats}")

        session.commit()

    log.info(
        f"Kész — feldolgozva: {stats['processed']}, "
        f"beillesztve: {stats['inserted']}, "
        f"duplikált: {stats['skipped_dup']}, "
        f"hiba: {stats['errors']}"
    )


if __name__ == "__main__":
    main()
