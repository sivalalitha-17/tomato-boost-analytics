# Data dictionary

The warehouse is a star schema in DuckDB. `stg_*` tables are cleaned copies of the CSVs. Use the `dim_*` and `fct_*` tables below for analysis. Money is in INR and times are IST.

```mermaid
erDiagram
    dim_city ||--o{ dim_restaurant : has
    dim_restaurant ||--o| dim_campaign : runs
    dim_restaurant ||--o{ fct_orders : receives
    dim_restaurant ||--o{ fct_ad_clicks : receives
    dim_campaign ||--o{ fct_ad_clicks : gets
    dim_campaign ||--o{ fct_campaign_day : "daily totals"
    fct_ad_clicks |o--o{ fct_orders : "last click"
    dim_restaurant ||--o{ fct_restaurant_week : "weekly panel"
    dim_city ||--o{ fct_city_day : "daily totals"
    dim_city ||--o{ fct_sessions : has
    dim_date ||--o{ fct_orders : dates
```

## Dimensions

### dim_date (one row per day)
| Column | Meaning |
|---|---|
| date_day | Calendar date, 2026-04-06 to 2026-10-04 |
| week_number | 1 to 26; week 1 starts 2026-04-06 |
| week_start | Monday of the week |
| month_start | First day of the month |
| day_of_week | 1 = Monday, 7 = Sunday |
| day_name | Name of the day |
| is_weekend | Saturday or Sunday |

### dim_city (one row per city)
| Column | Meaning |
|---|---|
| city | Standard city name |
| boost_launch_date | 2026-06-01 or 2026-07-27, from the dataset README |
| launch_wave | `early` (4 cities) or `late` (5 cities) |
| restaurants | Number of restaurants, 120 in each city |

### dim_restaurant (one row per restaurant)
| Column | Meaning |
|---|---|
| restaurant_id | Key |
| restaurant_name | Display name |
| city | City |
| cuisine | One of 8 cuisines |
| rating | Customer rating |
| avg_item_price_inr | Average menu item price |
| onboarded_date | Date the restaurant joined Tomato |
| ran_boost | Whether it ever had a Boost campaign |
| campaign_id | Its campaign, null if none |
| boost_start_date | Campaign start, null if none |
| boost_end_date | Campaign end, null if none |

### dim_campaign (one row per campaign)
| Column | Meaning |
|---|---|
| campaign_id | Key |
| restaurant_id | Advertiser |
| city | Advertiser's city |
| cuisine | Advertiser's cuisine |
| start_date | Scheduled start |
| end_date | Scheduled end |
| scheduled_days | Days from start to end, inclusive |
| cpc_bid_inr | Maximum bid per click |
| daily_budget_inr | Daily budget |
| objective | `orders` or `visibility` |

## Facts

### fct_orders (one row per order attempt)
| Column | Meaning |
|---|---|
| order_id | Key |
| restaurant_id | Restaurant |
| customer_id | Customer, null for 397 orders |
| city | City, standardised |
| order_ts | Order time |
| order_date | Order date |
| platform | `android`, `ios` or `web` |
| app_version | App version, or `web` |
| payment_method | `UPI`, `card`, `wallet` or `COD` |
| status | `delivered`, `cancelled` or `payment_failed` |
| is_delivered | Status is `delivered`; use this for GMV |
| items_value_inr | Item value before discount |
| discount_inr | Discount |
| delivery_fee_inr | Delivery fee |
| net_items_value_inr | Item value minus discount |
| last_click_id | Latest Boost click by this customer on this restaurant before the order, however old |
| last_click_campaign_id | Campaign of that click |
| last_click_ts | Time of that click |
| hours_since_click | Hours from that click to the order |
| is_attributed_24h | That click was within 24 hours; true for any order status |

### fct_ad_clicks (one row per click)
| Column | Meaning |
|---|---|
| click_id | Key |
| campaign_id | Campaign |
| restaurant_id | Advertiser |
| customer_id | Customer who clicked |
| city | Advertiser's city |
| click_ts | Click time |
| click_date | Click date |
| platform | `android` or `ios` |
| cost_inr | What the restaurant paid |
| is_before_campaign_start | Click came before the scheduled start |
| is_converted | Led to at least one attributed delivered order |
| attributed_orders | Number of attributed delivered orders |
| attributed_gmv_inr | GMV of those orders |
| attributed_net_revenue_inr | Net item value of those orders |

### fct_campaign_day (one row per campaign per day)
Attributed results sit on the click date, next to the spend that bought them.

| Column | Meaning |
|---|---|
| campaign_id | Campaign |
| activity_date | Date |
| restaurant_id | Advertiser |
| city | City |
| cuisine | Cuisine |
| impressions | Impressions served |
| viewable_impressions | Impressions that were viewable |
| clicks | Clicks |
| converted_clicks | Clicks that led to an attributed delivered order |
| spend_inr | Ad spend |
| attributed_orders | Attributed delivered orders |
| attributed_gmv_inr | GMV of those orders |
| attributed_net_revenue_inr | Net item value of those orders |
| daily_budget_inr | Daily budget |

### fct_sessions (one row per city, day, platform and app version)
| Column | Meaning |
|---|---|
| city | City |
| session_date | Date |
| platform | `android`, `ios` or `web` |
| app_version | App version, or `web` |
| sessions | App sessions |

### fct_city_day (one row per city per day)
| Column | Meaning |
|---|---|
| city | City |
| calendar_date | Date |
| rain_mm | Rainfall in mm |
| is_festival | Whether it was a festival |
| festival_name | Festival name, null if none |
| sessions | App sessions |
| order_attempts | All orders placed |
| delivered_orders | Delivered orders |
| cancelled_orders | Cancelled orders |
| payment_failed_orders | Orders that failed at payment |
| gmv_inr | GMV of delivered orders |

### fct_restaurant_week (one row per restaurant per week, zeros included)
| Column | Meaning |
|---|---|
| restaurant_id | Restaurant |
| week_number | 1 to 26 |
| week_start | Monday of the week |
| city | City |
| launch_wave | `early` or `late` |
| is_post_launch | Boost had launched in this city by this week |
| ran_boost | Restaurant ever had a campaign |
| delivered_orders | Delivered orders |
| gmv_inr | GMV |
| clicks | Boost clicks |
| spend_inr | Ad spend |

### rpt_incrementality (one row per estimate)
Results of the causal analysis in [incrementality.md](incrementality.md).

| Column | Meaning |
|---|---|
| estimate | Name of the estimate |
| section | `main`, `check`, `event_study`, `robustness`, `leave_one_city_out`, `contrast` or `segment` |
| unit | `orders`, `ratio` or `INR` |
| value | Estimate |
| ci_low | Lower end of the 95% interval, null if none |
| ci_high | Upper end of the 95% interval, null if none |
| p_value | City permutation p-value, null if none |

### rpt_week21 (one row per figure)
Results of the root cause analysis in [week21_root_cause.md](week21_root_cause.md).

| Column | Meaning |
|---|---|
| section | Part of the analysis, such as `parts_vs_week_20`, `failure_rate` or `impact` |
| item | Name of the figure |
| unit | `INR`, `ratio`, `orders` or `days` |
| value | The figure |
| ci_low | Lower end of the 95% interval, null if none |
| ci_high | Upper end of the 95% interval, null if none |
