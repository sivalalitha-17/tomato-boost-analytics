-- One row per order attempt.
-- 1,200 order_ids are exported twice. The copies differ, if at all, only in city
-- spelling or a missing customer_id, so we standardise the city and keep the copy
-- that has a customer_id.
select
    order_id,
    restaurant_id,
    nullif(customer_id, '')            as customer_id,
    case city
        when 'Bangalore' then 'Bengaluru'
        when 'Bombay'    then 'Mumbai'
        when 'Calcutta'  then 'Kolkata'
        when 'New Delhi' then 'Delhi'
        else city
    end                                as city,
    order_ts::timestamp                as order_ts,
    order_ts::timestamp::date          as order_date,
    platform,
    app_version,
    payment_method,
    status,
    items_value_inr::decimal(12,2)     as items_value_inr,
    delivery_fee_inr::decimal(12,2)    as delivery_fee_inr,
    discount_inr::decimal(12,2)        as discount_inr
from read_csv('data/raw/orders.csv', header = true, all_varchar = true)
qualify row_number() over (
    partition by order_id
    order by (nullif(customer_id, '') is null), city
) = 1
