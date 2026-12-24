select r.restaurant_id, r.restaurant_name, r.city, sum(f.spend_inr) as spend_inr
from fct_campaign_day f join dim_restaurant r using (restaurant_id)
group by all
order by spend_inr desc
