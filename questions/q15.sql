-- No time limit: last_click_id is set whenever the customer clicked this restaurant's ad before ordering.
select
    count(distinct customer_id)                                 as customers_any_time,
    count(distinct customer_id) filter (is_attributed_24h)      as customers_within_24h
from fct_orders
where is_delivered and last_click_id is not null
