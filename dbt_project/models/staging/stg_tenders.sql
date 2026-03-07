-- Tenderek staging modellje
-- Forrás: tenders + funding_sources join
-- Tartalmaz finanszírozási forrás információkat is

{{
    config(
        materialized='view',
        schema='staging',
        description='Tender adatok + finanszírozási forrás join — tisztított nézet'
    )
}}

with tenders as (
    select
        id,
        tender_id,
        cpv,
        estimated_value,
        final_value,
        currency,
        notice_date,
        submission_deadline,
        procedure_type,
        num_bidders,
        data_quality,
        funding_source_id,
        created_at,
        updated_at
    from {{ source('public', 'tenders') }}
),

funding_sources as (
    select
        id,
        source_type,
        source_system,
        program,
        fund,
        payer_org_id,
        cofinancing_ratio
    from {{ source('public', 'funding_sources') }}
),

joined as (
    select
        t.id,
        t.tender_id,
        -- CPV kód és kategória (első 2 jegy = főosztály)
        t.cpv,
        left(t.cpv, 2) as cpv_division,
        t.estimated_value,
        t.final_value,
        t.currency,
        -- Értékek HUF-ban (eurós értékekre ks. kb. 390 HUF/EUR)
        case
            when t.currency = 'EUR' then t.final_value * 390
            when t.currency = 'HUF' then t.final_value
            else t.final_value
        end as final_value_huf,
        -- Értéktúllépés mértéke
        case
            when t.estimated_value > 0 and t.final_value is not null
            then round((t.final_value / t.estimated_value - 1)::numeric * 100, 2)
            else null
        end as value_overrun_pct,
        t.notice_date,
        date_trunc('month', t.notice_date) as notice_month,
        date_part('year', t.notice_date) as notice_year,
        t.submission_deadline,
        -- Beadási időszak hossza (nap)
        case
            when t.submission_deadline is not null and t.notice_date is not null
            then extract(day from t.submission_deadline - t.notice_date)::int
            else null
        end as submission_days,
        t.procedure_type,
        t.num_bidders,
        -- 1 ajánlattevő = potenciálisan verseny nélküli eljárás
        (t.num_bidders = 1) as is_single_bidder,
        t.data_quality,
        -- Finanszírozási forrás adatok
        fs.source_type as funding_source_type,
        fs.program as funding_program,
        fs.fund as funding_fund,
        fs.cofinancing_ratio,
        t.created_at,
        t.updated_at
    from tenders t
    left join funding_sources fs on t.funding_source_id = fs.id
)

select * from joined
