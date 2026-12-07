select
    id,
    label_ja,
    label_en,
    description_ja,
    sitelink_count,
    modified,
    revision_id,
    'https://www.wikidata.org/wiki/' || id as source_url
from {{ ref('raw_item') }}
