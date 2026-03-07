-- Cég profil mart modell — cégenkénti aggregált statisztikák
-- Forrás: stg_contracts + stg_tenders + edge_owns
-- A gráf node méretek és kockázati jelzők számításához

{{
    config(
        materialized='table',
        schema='marts',
        description=(
            'Cégenkénti aggregált profil — '
            'összes szerződésérték, tender szám, top intézmények, kockázati jelzők'
        ),
        indexes=[
            {'columns': ['company_id'], 'type': 'btree', 'unique': True},
            {'columns': ['total_contract_value'], 'type': 'btree'},
        ]
    )
}}

with contracts as (
    select * from {{ ref('stg_contracts') }}
),

-- Cégenkénti szerződéses statisztikák
company_contract_stats as (
    select
        company_id,
        count(*) as contract_count,
        sum(effective_value) as total_contract_value,
        avg(effective_value) as avg_contract_value,
        max(effective_value) as max_contract_value,
        -- Kockázati mutatók
        sum(amendments_count) as total_amendments,
        count(*) filter (where has_many_amendments) as contracts_with_many_amendments,
        count(*) filter (where amendment_overrun_pct > 50) as contracts_high_overrun,
        -- Diverzifikáció: hány különböző megrendelőtől kap pénzt
        count(distinct institution_id) as unique_institution_count,
        -- Időbeli jellemzők
        min(signed_date) as first_contract_date,
        max(signed_date) as last_contract_date
    from contracts
    group by company_id
),

-- Top 3 megrendelő intézmény cégenkénti bontásban
top_institutions as (
    select
        company_id,
        json_agg(
            json_build_object(
                'institution_id', institution_id,
                'institution_name', institution_name,
                'total_value', total_value,
                'contract_count', cnt
            )
            order by total_value desc
        ) filter (where rank <= 3) as top_institutions_json
    from (
        select
            company_id,
            institution_id,
            institution_name,
            sum(effective_value) as total_value,
            count(*) as cnt,
            rank() over (
                partition by company_id order by sum(effective_value) desc
            ) as rank
        from contracts
        group by company_id, institution_id, institution_name
    ) ranked
    group by company_id
),

-- Cégek alapadatai
companies_base as (
    select * from {{ ref('stg_companies') }}
),

-- Végső profil összeállítása
final as (
    select
        cb.id as company_id,
        cb.name as company_name,
        cb.tax_id,
        cb.registration_no,
        cb.address,
        cb.founded_date,
        -- Szerződéses statisztikák
        coalesce(cs.contract_count, 0) as contract_count,
        coalesce(cs.total_contract_value, 0) as total_contract_value,
        cs.avg_contract_value,
        cs.max_contract_value,
        coalesce(cs.unique_institution_count, 0) as unique_institution_count,
        -- Kockázati mutatók
        coalesce(cs.total_amendments, 0) as total_amendments,
        coalesce(cs.contracts_with_many_amendments, 0) as contracts_with_many_amendments,
        coalesce(cs.contracts_high_overrun, 0) as contracts_high_overrun,
        -- Egyszerűsített kockázati pontszám (0.0–1.0)
        -- Magasabb érték = nagyobb kockázat
        -- MVP-0: egyszerű heurisztika, később ML modellel helyettesítendő
        least(1.0, (
            -- Módosítás arány (max 0.4 pont)
            0.4 * least(1.0, coalesce(cs.contracts_with_many_amendments, 0)::float
                / greatest(coalesce(cs.contract_count, 1), 1))
            +
            -- Koncentráció (max 0.3 pont): ha egy intézménytől jön a bevétel 80%+
            0.3 * case
                when cs.unique_institution_count = 1 then 1.0
                when cs.unique_institution_count = 2 then 0.5
                else 0.0
            end
            +
            -- Értéktúllépés (max 0.3 pont)
            0.3 * least(1.0, coalesce(cs.contracts_high_overrun, 0)::float
                / greatest(coalesce(cs.contract_count, 1), 1))
        )) as risk_score,
        -- Top intézmények JSON
        ti.top_institutions_json,
        -- Időbeli adatok
        cs.first_contract_date,
        cs.last_contract_date,
        cb.quality_score as data_quality_score
    from companies_base cb
    left join company_contract_stats cs on cb.id = cs.company_id
    left join top_institutions ti on cb.id = ti.company_id
)

select * from final
