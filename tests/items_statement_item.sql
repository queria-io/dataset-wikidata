-- 文はどれも item 表の項目のもの
select statement_id
from {{ ref('statement') }}
where id not in (select id from {{ ref('item') }})
