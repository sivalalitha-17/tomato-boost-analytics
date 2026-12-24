select sum(attributed_gmv_inr) / sum(spend_inr) as roas, sum(attributed_gmv_inr) as attributed_gmv_inr
from fct_campaign_day
