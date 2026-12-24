select
    city,
    date::date          as session_date,
    platform,
    app_version,
    sessions::bigint    as sessions
from read_csv('data/raw/sessions.csv', header = true, all_varchar = true)
