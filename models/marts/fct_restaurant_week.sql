-- Balanced panel: every restaurant x every week, zeros included. Input to the incrementality model (M3).
with w as (select distinct week_number, week_start from dim_date),
o as (
    select f.restaurant_id, d.week_number,
        count(*)                    as delivered_orders,
        sum(f.items_value_inr)      as gmv_inr
    from fct_orders f join dim_date d on d.date_day = f.order_date
    where f.is_delivered
    group by all
), k as (
    select f.restaurant_id, d.week_number,
        count(*)            as clicks,
        sum(f.cost_inr)     as spend_inr
    from fct_ad_clicks f join dim_date d on d.date_day = f.click_date
    group by all
)
select
    r.restaurant_id,
    w.week_number,
    w.week_start,
    r.city,
    c.launch_wave,
    w.week_start >= c.boost_launch_date     as is_post_launch,
    r.ran_boost,
    coalesce(o.delivered_orders, 0)         as delivered_orders,
    coalesce(o.gmv_inr, 0)                  as gmv_inr,
    coalesce(k.clicks, 0)                   as clicks,
    coalesce(k.spend_inr, 0)                as spend_inr
from dim_restaurant r
cross join w
join dim_city c using (city)
left join o using (restaurant_id, week_number)
left join k using (restaurant_id, week_number)
