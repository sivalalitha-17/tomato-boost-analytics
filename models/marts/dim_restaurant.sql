-- Every advertiser has exactly one campaign (tested), so the join cannot fan out.
select
    r.*,
    c.campaign_id is not null   as ran_boost,
    c.campaign_id,
    c.start_date                as boost_start_date,
    c.end_date                  as boost_end_date
from stg_restaurants r
left join stg_campaigns c using (restaurant_id)
