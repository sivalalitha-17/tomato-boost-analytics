-- Before and after each city's launch date, for restaurants that ever ran Boost and those that never did.
select
    r.ran_boost,
    avg(o.items_value_inr) filter (o.order_date >= c.boost_launch_date) as aov_after_launch,
    avg(o.items_value_inr) filter (o.order_date <  c.boost_launch_date) as aov_before_launch
from fct_orders o
join dim_restaurant r using (restaurant_id)
join dim_city c on c.city = r.city
where o.is_delivered
group by r.ran_boost
order by r.ran_boost desc
