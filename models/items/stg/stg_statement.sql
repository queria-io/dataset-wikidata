select
    *,
    case when latitude is not null then st_point(longitude, latitude) end as geometry
from {{ ref('raw_statement') }}
