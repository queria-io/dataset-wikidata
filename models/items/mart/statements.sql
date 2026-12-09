{# 項目ごとにまとめて並べる。1 項目の文を読むとき、行グループを 1 つか 2 つ読めば済む #}
select * from {{ ref('stg_statement') }}
order by left(id, 1), cast(substr(id, 2) as bigint), property, ordinal
