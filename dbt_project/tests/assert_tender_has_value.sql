-- dbt teszt: minden tender rendelkezik becsült értékkel
-- A tesztet a dbt test paranccsal futtatja automatikusan.
-- Ha a lekérdezés sorokat ad vissza → a teszt meghiúsul.

-- Feltétel: egyetlen aktív (nem archivált) tender sem rendelkezhet
-- null becsült értékkel ÉS null végső értékkel egyszerre.
-- Ha mindkettő null, az adatminőségi probléma.

select
    id,
    tender_id,
    cpv,
    notice_date,
    procedure_type
from {{ ref('stg_tenders') }}
where
    -- Mindkét értékmező null — ez nem megengedett
    estimated_value is null
    and final_value is null
    -- Csak 2020 utáni tenderekre alkalmazzuk (régebbi adatoknál hiányos lehet)
    and notice_date >= '2020-01-01'
