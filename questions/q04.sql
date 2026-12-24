select sum(converted_clicks) / sum(clicks) as conversion_rate, sum(converted_clicks) as converted_clicks
from fct_campaign_day
