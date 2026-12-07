{# 項目とプロパティの名前・説明・別名（日本語と英語）。日本の項目のほか、文と修飾子の値に出てくる項目とプロパティの名前と説明も持つ #}

select *
from read_json(
    'data/items/label.ndjson.gz',
    format = 'newline_delimited',
    columns = {
        'id': 'VARCHAR',
        'kind': 'VARCHAR',
        'language': 'VARCHAR',
        'ordinal': 'INTEGER',
        'text': 'VARCHAR'
    }
)
