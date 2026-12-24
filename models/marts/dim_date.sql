-- Week 1 starts Monday 6 April 2026, the first day of data. All 26 weeks are full Mon-Sun weeks.
select
    d::date                                                     as date_day,
    (date_diff('day', date '2026-04-06', d::date) // 7 + 1)::int as week_number,
    date_trunc('week', d)::date                                 as week_start,
    date_trunc('month', d)::date                                as month_start,
    isodow(d)::int                                              as day_of_week,
    dayname(d)                                                  as day_name,
    isodow(d) >= 6                                              as is_weekend
from range(timestamp '2026-04-06', timestamp '2026-10-05', interval 1 day) t(d)
