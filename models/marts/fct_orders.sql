-- One row per order attempt, with last-click attribution.
-- last_click_*: latest Boost click by the same customer on the same restaurant at or before the order.
-- is_attributed_24h ignores status; metrics add is_delivered.
select
    o.order_id,
    o.restaurant_id,
    o.customer_id,
    o.city,
    o.order_ts,
    o.order_date,
    o.platform,
    o.app_version,
    o.payment_method,
    o.status,
    o.status = 'delivered'                              as is_delivered,
    o.items_value_inr,
    o.discount_inr,
    o.delivery_fee_inr,
    o.items_value_inr - o.discount_inr                  as net_items_value_inr,
    k.click_id                                          as last_click_id,
    k.campaign_id                                       as last_click_campaign_id,
    k.click_ts                                          as last_click_ts,
    date_diff('minute', k.click_ts, o.order_ts) / 60.0  as hours_since_click,
    coalesce(o.order_ts <= k.click_ts + interval 24 hour, false)  as is_attributed_24h
from stg_orders o
asof left join stg_ad_clicks k
    on  o.customer_id = k.customer_id
    and o.restaurant_id = k.restaurant_id
    and o.order_ts >= k.click_ts
