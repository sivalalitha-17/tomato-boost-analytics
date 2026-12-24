with w as (
    select d.week_number, min(d.week_start) as week_start, sum(o.items_value_inr) as gmv_inr
    from fct_orders o join dim_date d on d.date_day = o.order_date
    where o.is_delivered and o.city = 'Kolkata'
    group by d.week_number
)
select *, gmv_inr - lag(gmv_inr) over (order by week_number) as change_inr,
    gmv_inr / lag(gmv_inr) over (order by week_number) - 1 as change_pct
from w
order by gmv_inr
