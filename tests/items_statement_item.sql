-- 文はどれも items 表の項目のもの
select statement_id
from {{ ref('statements') }}
where id not in (select id from {{ ref('items') }})
