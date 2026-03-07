-- Él (edge) mart modell — gráf rendereléshez egységes formátum
-- Forrás: edge_pays_contract + edge_owns + edge_subcontracts UNION
-- A frontend Cytoscape.js komponens közvetlenül olvassa

{{
    config(
        materialized='table',
        schema='marts',
        description=(
            'Összes gráf él egységes formátumban — '
            'pays_contract + owns + subcontracts UNION ALL'
        ),
        indexes=[
            {'columns': ['source_id'], 'type': 'btree'},
            {'columns': ['target_id'], 'type': 'btree'},
            {'columns': ['edge_type'], 'type': 'btree'},
        ]
    )
}}

-- 1. Intézmény → Cég kifizetési élek
with pays_contract_edges as (
    select
        epc.id::text as edge_id,
        'pays_contract' as edge_type,
        epc.institution_id::text as source_id,
        'institution' as source_type,
        epc.company_id::text as target_id,
        'company' as target_type,
        epc.amount as weight,
        epc.payment_date as event_date,
        epc.cpv,
        epc.contract_id::text as reference_id,
        epc.source as data_source,
        -- Normalizált súly log skálán (rendereléshez)
        case
            when epc.amount > 0
            then round(ln(epc.amount)::numeric, 4)
            else 0
        end as log_weight
    from {{ source('public', 'edge_pays_contract') }} epc
),

-- 2. Személy/Cég → Cég tulajdoni élek
owns_edges as (
    select
        eo.id::text as edge_id,
        'owns' as edge_type,
        eo.owner_id::text as source_id,
        eo.owner_type as source_type,
        eo.company_id::text as target_id,
        'company' as target_type,
        eo.share_pct as weight,
        eo.valid_from as event_date,
        null::varchar as cpv,
        null::text as reference_id,
        'cegbirosag' as data_source,
        eo.share_pct as log_weight
    from {{ source('public', 'edge_owns') }} eo
),

-- 3. Cég → Cég alvállalkozói élek
subcontract_edges as (
    select
        es.id::text as edge_id,
        'subcontracts' as edge_type,
        es.contractor_id::text as source_id,
        'company' as source_type,
        es.subcontractor_id::text as target_id,
        'company' as target_type,
        es.estimated_share_pct as weight,
        null::date as event_date,
        null::varchar as cpv,
        es.contract_id::text as reference_id,
        'EKR' as data_source,
        es.estimated_share_pct as log_weight
    from {{ source('public', 'edge_subcontracts') }} es
),

-- Egységes él formátum UNION-nal
all_edges as (
    select * from pays_contract_edges
    union all
    select * from owns_edges
    union all
    select * from subcontract_edges
)

select
    edge_id,
    edge_type,
    source_id,
    source_type,
    target_id,
    target_type,
    weight,
    log_weight,
    event_date,
    cpv,
    reference_id,
    data_source
from all_edges
