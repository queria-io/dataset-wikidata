{# 日本の項目の文（Wikidata の statement）。ランクによらず全部の文を持つ #}

select *
from read_json(
    'data/items/statement.ndjson.gz',
    format = 'newline_delimited',
    columns = {
        'statement_id': 'VARCHAR',
        'id': 'VARCHAR',
        'property': 'VARCHAR',
        'ordinal': 'INTEGER',
        'rank': 'VARCHAR',
        'snak_type': 'VARCHAR',
        'data_type': 'VARCHAR',
        'value': 'VARCHAR',
        'time_precision': 'INTEGER',
        'calendar': 'VARCHAR',
        'unit': 'VARCHAR',
        'latitude': 'DOUBLE',
        'longitude': 'DOUBLE',
        'language': 'VARCHAR'
    }
)
