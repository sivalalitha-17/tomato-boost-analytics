-- 10% of 411 advertisers is 41.1, rounded to 41.
with s as (
    select restaurant_id, sum(spend_inr) as spend_inr,
        row_number() over (order by sum(spend_inr) desc) as rnk, count(*) over () as advertisers
    from fct_campaign_day
    group by restaurant_id
)
select sum(spend_inr) filter (rnk <= round(advertisers * 0.10)) / sum(spend_inr) as top_10pct_share,
    count(*) filter (rnk <= round(advertisers * 0.10)) as top_advertisers
from s
