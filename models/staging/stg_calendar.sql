select
    city,
    date::date                      as calendar_date,
    rain_mm::double                 as rain_mm,
    is_festival::boolean            as is_festival,
    nullif(festival_name, '')       as festival_name
from read_csv('data/raw/calendar.csv', header = true, all_varchar = true)
