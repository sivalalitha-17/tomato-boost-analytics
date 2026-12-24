select
    restaurant_id,
    name                                as restaurant_name,
    city,
    cuisine,
    rating::decimal(3,1)                as rating,
    avg_item_price::decimal(12,2)       as avg_item_price_inr,
    onboarded_at::date                  as onboarded_date
from read_csv('data/raw/restaurants.csv', header = true, all_varchar = true)
