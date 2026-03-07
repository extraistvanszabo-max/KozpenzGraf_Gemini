-- Cégek staging modellje
-- Forrás: companies tábla
-- Tisztítás: üres névvel rendelkező rekordok kiszűrése, azonosítók normalizálása

{{
    config(
        materialized='view',
        schema='staging',
        description='Cég alapadatok tisztított nézete — null kezelt, normalizált formátum'
    )
}}

with source as (
    -- Nyers forrásadat
    select
        id,
        tax_id,
        registration_no,
        name,
        address,
        founded_date,
        data_quality,
        created_at,
        updated_at
    from {{ source('public', 'companies') }}
),

cleaned as (
    select
        id,
        -- Adószám normalizálás: whitespace eltávolítása
        trim(tax_id) as tax_id,
        trim(registration_no) as registration_no,
        -- Cég neve: trim + üres string nullá konvertálása
        nullif(trim(name), '') as name,
        trim(address) as address,
        founded_date,
        data_quality,
        -- Adatminőségi jelzők explicit kinyerése a JSON-ból
        (data_quality->>'missing_estimated_value')::boolean as has_missing_value_flag,
        (data_quality->>'quality_score')::float as quality_score,
        created_at,
        updated_at
    from source
    where
        -- Névtelen cégeket kiszűrjük
        name is not null
        and trim(name) != ''
)

select * from cleaned
