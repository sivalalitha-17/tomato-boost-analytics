-- Campaign x day. Attributed results are booked on the click date, next to the spend that bought them.
with clicks as (
    select
        campaign_id,
        click_date                          as activity_date,
        count(*)                            as clicks,
        count(*) filter (is_converted)      as converted_clicks,
        sum(cost_inr)                       as spend_inr,
        sum(attributed_orders)              as attributed_orders,
        sum(attributed_gmv_inr)             as attributed_gmv_inr,
        sum(attributed_net_revenue_inr)     as attributed_net_revenue_inr
    from fct_ad_clicks
    group by all
)
select
    i.campaign_id,
    i.activity_date,
    c.restaurant_id,
    c.city,
    c.cuisine,
    i.impressions,
    i.viewable_impressions,
    coalesce(k.clicks, 0)                       as clicks,
    coalesce(k.converted_clicks, 0)             as converted_clicks,
    coalesce(k.spend_inr, 0)                    as spend_inr,
    coalesce(k.attributed_orders, 0)            as attributed_orders,
    coalesce(k.attributed_gmv_inr, 0)           as attributed_gmv_inr,
    coalesce(k.attributed_net_revenue_inr, 0)   as attributed_net_revenue_inr,
    c.daily_budget_inr
from stg_ad_impressions i
join dim_campaign c using (campaign_id)
left join clicks k using (campaign_id, activity_date)
