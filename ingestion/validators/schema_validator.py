"""Sémaellenőrzés és adatminőségi jelzők.

Az ingestion pipeline második lépése: a raw EKR adatokat validálja,
adatminőségi jelzőket rendel hozzájuk, és kiszűri az érvénytelen rekordokat.
"""

import logging
import re
from typing import Any

from connectors.ekr_connector import TenderCreate

logger = logging.getLogger(__name__)

# CPV kód formátum: 8 számjegy + ellenőrző jegy (pl. 45000000-7)
CPV_PATTERN = re.compile(r"^\d{8}-\d$")

# Magyar adószám formátum: XXXXXXXX-Y-ZZ
TAX_ID_PATTERN = re.compile(r"^\d{8}-\d-\d{2}$")


class ValidationResult:
    """Validációs eredmény egy rekordhoz."""

    def __init__(self, record: TenderCreate) -> None:
        self.record = record
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.quality_flags: dict[str, Any] = {}

    @property
    def is_valid(self) -> bool:
        """Érvényes-e a rekord (nincs kritikus hiba)."""
        return len(self.errors) == 0

    @property
    def quality_score(self) -> float:
        """Adatminőségi pontszám 0.0–1.0 között.

        1.0 = teljesen teljes és konzisztens adat.
        """
        if not self.is_valid:
            return 0.0
        # Pontszám levonása figyelmeztetések alapján
        deductions = len(self.warnings) * 0.1
        return max(0.0, 1.0 - deductions)


class SchemaValidator:
    """EKR adatok sémaellenőrzése és adatminőség értékelése.

    Az MVP-0 fázisban a következő ellenőrzéseket végzi:
    - Kötelező mezők megléte
    - CPV kód formátum validálás
    - Értékek ésszerűség ellenőrzése (pl. negatív értékek szűrése)
    - Dátumok konzisztencia ellenőrzése
    """

    # Minimum elfogadható szerződéses érték (Ft) — ennél kisebb értéket kiszűrjük
    MIN_CONTRACT_VALUE: float = 1_000.0
    # Maximum reális értékhatár (Ft) — 500 milliárd felett ellenőrzendő
    SUSPICIOUS_VALUE_THRESHOLD: float = 500_000_000_000.0

    def validate_tender(self, tender: TenderCreate) -> ValidationResult:
        """Egyedi tender rekord validálása.

        Args:
            tender: A validálandó TenderCreate schema.

        Returns:
            ValidationResult: Részletes validációs eredmény.
        """
        result = ValidationResult(tender)

        # --- Kötelező mezők ---
        if not tender.tender_id or not tender.tender_id.strip():
            result.errors.append("Hiányzó kötelező mező: tender_id")

        # --- CPV kód ---
        if tender.cpv:
            if not CPV_PATTERN.match(tender.cpv):
                result.warnings.append(
                    f"Érvénytelen CPV kód formátum: {tender.cpv!r}"
                )
                result.quality_flags["invalid_cpv_format"] = tender.cpv
        else:
            result.warnings.append("Hiányzó CPV kód")
            result.quality_flags["missing_cpv"] = True

        # --- Értékek ---
        if tender.estimated_value is not None:
            if tender.estimated_value < self.MIN_CONTRACT_VALUE:
                result.warnings.append(
                    f"Túl alacsony becsült érték: {tender.estimated_value:,.0f} Ft"
                )
                result.quality_flags["suspiciously_low_value"] = tender.estimated_value
            elif tender.estimated_value > self.SUSPICIOUS_VALUE_THRESHOLD:
                result.warnings.append(
                    f"Gyanúsan magas becsült érték: {tender.estimated_value:,.0f} Ft"
                )
                result.quality_flags["suspiciously_high_value"] = tender.estimated_value
        else:
            result.warnings.append("Hiányzó becsült érték")
            result.quality_flags["missing_estimated_value"] = True

        # --- Dátumok konzisztenciája ---
        if tender.notice_date and tender.submission_deadline:
            if tender.submission_deadline <= tender.notice_date:
                result.errors.append(
                    "Az ajánlattételi határidő a hirdetmény dátuma előtt vagy azzal egyidőben van"
                )
                result.quality_flags["invalid_deadline"] = True

        # --- Végső érték vs becsült érték ---
        if tender.final_value and tender.estimated_value:
            ratio = tender.final_value / tender.estimated_value
            if ratio > 2.0:
                result.warnings.append(
                    f"A végső érték ({tender.final_value:,.0f} Ft) több mint kétszerese "
                    f"a becsült értéknek ({tender.estimated_value:,.0f} Ft)"
                )
                result.quality_flags["high_value_overrun"] = ratio

        # Adatminőségi jelzők beírása a rekordba
        result.record.data_quality.update(result.quality_flags)
        result.record.data_quality["quality_score"] = result.quality_score

        return result

    def validate_batch(
        self, tenders: list[TenderCreate]
    ) -> tuple[list[TenderCreate], list[ValidationResult]]:
        """Rekordok kötegelt validálása.

        Args:
            tenders: Validálandó tender lista.

        Returns:
            Tuple: (érvényes rekordok, összes validációs eredmény).
        """
        results: list[ValidationResult] = []
        valid_records: list[TenderCreate] = []

        for tender in tenders:
            result = self.validate_tender(tender)
            results.append(result)
            if result.is_valid:
                valid_records.append(result.record)
            else:
                logger.warning(
                    "Érvénytelen rekord kiszűrve: %s — hibák: %s",
                    tender.tender_id,
                    result.errors,
                )

        logger.info(
            "Validáció eredménye: %d/%d érvényes rekord",
            len(valid_records),
            len(tenders),
        )
        return valid_records, results
