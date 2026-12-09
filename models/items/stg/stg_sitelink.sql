select * rename (url as article_url) from {{ ref('raw_sitelink') }}
