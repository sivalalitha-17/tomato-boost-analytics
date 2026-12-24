select
    campaign_id,
    date::date                      as activity_date,
    impressions::bigint             as impressions,
    viewable_impressions::bigint    as viewable_impressions
from read_csv('data/raw/ad_impressions.csv', header = true, all_varchar = true)
