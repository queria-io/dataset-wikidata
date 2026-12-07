{# 日本の項目の、Wikipedia などの記事へのリンク #}

select *
from read_json(
    'data/items/sitelink.ndjson.gz',
    format = 'newline_delimited',
    columns = {
        'id': 'VARCHAR',
        'site': 'VARCHAR',
        'title': 'VARCHAR',
        'url': 'VARCHAR'
    }
)
