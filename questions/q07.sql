select city, sum(clicks) / sum(impressions) as ctr
from fct_campaign_day
group by city
order by ctr desc
