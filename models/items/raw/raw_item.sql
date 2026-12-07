{# 国（P17）が日本の項目。pipelines/wikidata.py が Wikidata の API から取り、data/items/item.ndjson.gz に書く #}

select *
from read_json(
    'data/items/item.ndjson.gz',
    format = 'newline_delimited',
    columns = {
        'id': 'VARCHAR',
        'label_ja': 'VARCHAR',
        'label_en': 'VARCHAR',
        'description_ja': 'VARCHAR',
        'sitelink_count': 'INTEGER',
        'modified': 'TIMESTAMPTZ',
        'revision_id': 'BIGINT'
    }
)
