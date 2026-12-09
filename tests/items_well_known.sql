-- よく知られた項目が入っていること（両国国技館・東京スカイツリー・東京ドーム）
select expected.id
from (values ('Q176821'), ('Q57965'), ('Q733748')) as expected(id)
where expected.id not in (select id from {{ ref('items') }})
