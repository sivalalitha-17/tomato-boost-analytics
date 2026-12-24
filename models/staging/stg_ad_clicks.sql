select
    click_id,
    campaign_id,
    restaurant_id,
    nullif(customer_id, '')     as customer_id,
    click_ts::timestamp         as click_ts,
    click_ts::timestamp::date   as click_date,
    platform,
    cost_inr::decimal(12,2)     as cost_inr
from read_csv('data/raw/ad_clicks.csv', header = true, all_varchar = true)
