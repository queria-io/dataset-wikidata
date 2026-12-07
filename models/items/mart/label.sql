select * from {{ ref('stg_label') }}
order by left(id, 1), cast(substr(id, 2) as bigint), kind, language, ordinal
