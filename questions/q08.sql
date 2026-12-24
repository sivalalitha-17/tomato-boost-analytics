select cuisine, sum(converted_clicks) / sum(clicks) as conversion_rate, sum(clicks) as clicks
from fct_campaign_day
group by cuisine
order by conversion_rate desc
