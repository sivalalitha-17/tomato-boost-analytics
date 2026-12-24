select
    c.campaign_id,
    c.restaurant_id,
    r.city,
    r.cuisine,
    c.start_date,
    c.end_date,
    c.end_date - c.start_date + 1   as scheduled_days,
    c.cpc_bid_inr,
    c.daily_budget_inr,
    c.objective
from stg_campaigns c
join stg_restaurants r using (restaurant_id)
