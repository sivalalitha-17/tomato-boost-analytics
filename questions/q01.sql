select sum(items_value_inr) as gmv_inr
from fct_orders
where is_delivered
