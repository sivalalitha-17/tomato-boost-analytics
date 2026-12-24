select sum(clicks) / sum(impressions) as ctr, sum(clicks) as clicks, sum(impressions) as impressions
from fct_campaign_day
