select
    id,
    label_ja,
    label_en,
    description_ja,
    sitelink_count,
    modified as modified_at,
    revision_id,
    'https://www.wikidata.org/wiki/' || id as source_url
from {{ ref('raw_item') }}
