{# 外部 ID の値から項目を引くための表。プロパティと値の順に並べるので、値で引くとき行グループを 1 つ読めば済む。
   同じ項目に同じ値の文が複数あるときは 1 行にし、ランクは高いほうにする #}
select
    property,
    value,
    id,
    case when bool_or(rank = 'preferred') then 'preferred' else 'normal' end as rank
from {{ ref('stg_statement') }}
where data_type = 'external-id' and snak_type = 'value' and rank <> 'deprecated'
group by property, value, id
order by property, value, id
