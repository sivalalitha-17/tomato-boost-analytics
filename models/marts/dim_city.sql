-- Launch dates come from the dataset README.
select
    city,
    case when city in ('Bengaluru', 'Hyderabad', 'Pune', 'Chennai')
         then date '2026-06-01' else date '2026-07-27' end      as boost_launch_date,
    case when city in ('Bengaluru', 'Hyderabad', 'Pune', 'Chennai')
         then 'early' else 'late' end                           as launch_wave,
    count(*)                                                    as restaurants
from stg_restaurants
group by city
