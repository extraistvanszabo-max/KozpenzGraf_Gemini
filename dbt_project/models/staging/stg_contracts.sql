-- Szerződések staging modellje
-- Forrás: contracts + companies + institutions join
-- Tartalmaz a megrendelő és nyertes cég azonosítóit és nevét

{{
    config(
        materialized='view',
        schema='staging',
        description='Szerződések + intézmény/cég join — tisztított nézet gráf elemzéshez'
    )
}}

with contracts as (
    select
        id,
        contract_id,
        tender_id,
        value,
        currency,
        signed_date,
        amendments_count,
        latest_amended_value,
        company_id,
        institution_id,
        data_quality,
        created_at,
        updated_at
    from {{ source('public', 'contracts') }}
),

companies as (
    select
        id,
        name as company_name,
        tax_id as company_tax_id
    from {{ source('public', 'companies') }}
),

institutions as (
    select
        id,
        name as institution_name,
        org_id as institution_org_id,
        type as institution_type
    from {{ source('public', 'institutions') }}
),

joined as (
    select
        c.id,
        c.contract_id,
        c.tender_id,
        -- Értékek
        c.value,
        c.currency,
        -- Tényleges érték: ha van módosítás, az módosított értéket vesszük
        coalesce(c.latest_amended_value, c.value) as effective_value,
        -- Módosítások okozta értékváltozás
        case
            when c.latest_amended_value is not null and c.value > 0
            then round(
                (c.latest_amended_value / c.value - 1)::numeric * 100, 2
            )
            else null
        end as amendment_overrun_pct,
        c.signed_date,
        date_part('year', c.signed_date) as signed_year,
        c.amendments_count,
        -- Kockázati jelző: sok módosítás potenciálisan szabálytalan
        (c.amendments_count >= 3) as has_many_amendments,
        -- Cég adatok
        c.company_id,
        co.company_name,
        co.company_tax_id,
        -- Intézmény adatok
        c.institution_id,
        i.institution_name,
        i.institution_org_id,
        i.institution_type,
        c.data_quality,
        c.created_at,
        c.updated_at
    from contracts c
    left join companies co on c.company_id = co.id
    left join institutions i on c.institution_id = i.id
)

select * from joined
