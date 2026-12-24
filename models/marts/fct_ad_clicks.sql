-- One row per click. A click converts if at least one delivered order is attributed to it within 24h.
with conv as (
    select
        last_click_id                   as click_id,
        count(*)                        as attributed_orders,
        sum(items_value_inr)            as attributed_gmv_inr,
        sum(net_items_value_inr)        as attributed_net_revenue_inr
    from fct_orders
    where is_delivered and is_attributed_24h
    group by 1
)
select
    k.click_id,
    k.campaign_id,
    k.restaurant_id,
    k.customer_id,
    r.city,
    k.click_ts,
    k.click_date,
    k.platform,
    k.cost_inr,
    k.click_date < c.start_date                     as is_before_campaign_start,
    conv.click_id is not null                       as is_converted,
    coalesce(conv.attributed_orders, 0)             as attributed_orders,
    coalesce(conv.attributed_gmv_inr, 0)            as attributed_gmv_inr,
    coalesce(conv.attributed_net_revenue_inr, 0)    as attributed_net_revenue_inr
from stg_ad_clicks k
join stg_campaigns c using (campaign_id)
join stg_restaurants r on r.restaurant_id = k.restaurant_id
left join conv using (click_id)
