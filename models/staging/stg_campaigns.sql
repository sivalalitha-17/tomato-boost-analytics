select
    campaign_id,
    restaurant_id,
    start_date::date                    as start_date,
    end_date::date                      as end_date,
    cpc_bid_inr::decimal(12,2)          as cpc_bid_inr,
    daily_budget_inr::decimal(12,2)     as daily_budget_inr,
    objective
from read_csv('data/raw/campaigns.csv', header = true, all_varchar = true)
