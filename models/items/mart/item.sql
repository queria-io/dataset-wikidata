select * from {{ ref('stg_item') }}
order by left(id, 1), cast(substr(id, 2) as bigint)
