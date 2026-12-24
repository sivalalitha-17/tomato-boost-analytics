select
    sum(o.items_value_inr) filter (d.week_number = 21) / sum(o.items_value_inr) filter (d.week_number = 20) - 1 as change_pct,
    sum(o.items_value_inr) filter (d.week_number = 20) as week_20_gmv_inr,
    sum(o.items_value_inr) filter (d.week_number = 21) as week_21_gmv_inr
from fct_orders o join dim_date d on d.date_day = o.order_date
where o.is_delivered and d.week_number in (20, 21)
