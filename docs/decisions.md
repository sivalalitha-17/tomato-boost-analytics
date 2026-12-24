# Metric and data decisions

The ads team's spec (v0.3) leaves four questions open. This page records each choice, why it was made, and how much it matters. The definitions themselves live in [`semantic/metrics.yml`](../semantic/metrics.yml).

## The four open questions

### 1. Which orders count? Delivered only
Cancelled and payment-failed orders bring in no revenue. They stay in `fct_orders` so failure rates can be measured.

| GMV definition | INR |
|---|---|
| **Delivered (chosen)** | **440,228,493** |
| All order attempts | 466,038,637 |

### 2. Which revenue? Item value before discounts, without delivery fees
The spec calls GMV "the value of orders", which is a gross measure. Net revenue after discounts is 425,555,587, or 3.3% lower, and is available as `net_revenue`.

### 3. Which attribution window? Last click, 24 hours, same customer and restaurant
Two pieces of evidence support 24 hours:

- **Order timing.** Orders arrive at a steady rate of about 7,450 per 4 hours for the first 24 hours after a click, then drop to about 700. A second, smaller drop follows at 72 hours.
- **The sales claim.** Only the 24-hour window gives about 3x.

| Window | Attributed delivered orders | Click conversion | ROAS |
|---|---|---|---|
| 6 hours | 10,532 | 1.31% | 0.78 |
| **24 hours (chosen)** | **42,176** | **5.24%** | **3.12** |
| 72 hours | 50,107 | 6.22% | 3.71 |
| 7 days | 51,078 | 6.32% | 3.79 |

At 24 hours, ROAS is 3.02 on net revenue and 3.31 if all order statuses count. Sales does not say which version it uses; all three round to 3x.

This ROAS only says that an order followed a click. It does not say the click caused it. That is what incremental ROAS (M3) is for.

### 4. Which impressions? All served impressions
The spec defines CTR as clicks divided by impressions, without a viewability condition. Viewable CTR is kept as a separate metric.

| CTR definition | Value |
|---|---|
| **Served (chosen)** | **2.29%** |
| Viewable | 3.52% |

## Other terms the spec leaves loose

| Term | Decision |
|---|---|
| Conversion rate | Clicks with at least one attributed delivered order, divided by clicks. Counting clicks rather than orders keeps it at or below 100%. |
| Week | Monday to Sunday, numbered 1 to 26 from 6 April 2026. Week 21 is 24-30 August. ISO week 21 would be in May, before Boost launched. |
| Active campaign | One whose start and end dates include the day in question. |
| Ran Boost | Has a campaign. All 411 campaigns received clicks, and each belongs to a different restaurant. |
| Ratios | Always a sum divided by a sum, never an average of daily rates. |

## Data problems and fixes

| Problem | Size | Treatment |
|---|---|---|
| Orders exported twice | 1,200 extra rows | Keep one. Copies always agree on value, status, time and restaurant. In 5 pairs one copy has a missing customer or an old city name; we keep the customer ID. |
| Old city names (Bangalore, Bombay, Calcutta, New Delhi) | 369 raw rows | Renamed. Every order's city then matches its restaurant's. |
| Orders with no customer ID | 397 after deduplication | Kept in GMV. They cannot be attributed to a click. |
| Clicks 1-3 days before the campaign start date | 368 clicks, INR 3,561 | Kept, because they were billed. Flagged as `is_before_campaign_start`. |
| Campaign-days spending over the daily budget | 1,401 of 30,821 | Kept as billed. |

## Known limitation

Clicks between midnight and 8am are 2% of the total, but 80% of them convert, against 3.6% during the day. Orders only occur from 8am, so real users are unlikely to behave this way. It looks like a side effect of how the dataset was generated. These clicks are kept, but hour-of-day conversion should not be used to recommend ad scheduling.
