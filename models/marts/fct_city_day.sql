-- City x day: weather, festivals, traffic and orders. Used for the GMV decomposition.
with o as (
    select
        city, order_date,
        count(*)                                                as order_attempts,
        count(*) filter (is_delivered)                          as delivered_orders,
        count(*) filter (status = 'cancelled')                  as cancelled_orders,
        count(*) filter (status = 'payment_failed')             as payment_failed_orders,
        sum(items_value_inr) filter (is_delivered)              as gmv_inr
    from fct_orders group by all
), s as (
    select city, session_date, sum(sessions)::bigint as sessions
    from stg_sessions group by all
)
select
    c.city,
    c.calendar_date,
    c.rain_mm,
    c.is_festival,
    c.festival_name,
    s.sessions,
    coalesce(o.order_attempts, 0)           as order_attempts,
    coalesce(o.delivered_orders, 0)         as delivered_orders,
    coalesce(o.cancelled_orders, 0)         as cancelled_orders,
    coalesce(o.payment_failed_orders, 0)    as payment_failed_orders,
    coalesce(o.gmv_inr, 0)                  as gmv_inr
from stg_calendar c
left join s on s.city = c.city and s.session_date = c.calendar_date
left join o on o.city = c.city and o.order_date = c.calendar_date
