{# 文に付いた修飾子（Wikidata の qualifier） #}

select *
from read_json(
    'data/items/qualifier.ndjson.gz',
    format = 'newline_delimited',
    columns = {
        'statement_id': 'VARCHAR',
        'property': 'VARCHAR',
        'ordinal': 'INTEGER',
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
