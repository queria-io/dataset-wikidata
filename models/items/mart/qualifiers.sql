{# statement と同じ項目の順に並べる。statement_id は「QID$GUID」の形（古い文は QID が小文字） #}
select * from {{ ref('stg_qualifier') }}
order by cast(substr(split_part(statement_id, '$', 1), 2) as bigint), statement_id, property, ordinal
