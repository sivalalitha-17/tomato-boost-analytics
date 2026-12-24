# What did Boost actually cause?

**For every ₹1 restaurants spent on Boost, about ₹0.54 of sales would not have happened otherwise (95% interval ₹0.17 to ₹0.90).** Sales' way of measuring gives ₹3.00 for the same restaurants and weeks. Only about 18% of the orders credited to Boost were extra (interval 6% to 30%).

The figures come from [`incrementality.py`](../incrementality.py) and are stored in the table `rpt_incrementality`.

## Method

Boost launched in four cities on 1 June and in five others on 27 July. For the eight weeks between, restaurants in the late cities could not buy it.

| | Restaurants | Weeks 1-8 | Weeks 9-16 |
|---|---|---|---|
| Treated | 173 Boost buyers in the early cities | No Boost | Boost available |
| Control | 238 later Boost buyers in the late cities | No Boost | Still no Boost |

The estimate is the change in weekly delivered orders for the treated group, minus the change for the control group (difference-in-differences).

**Why compare buyers with future buyers?** Restaurants chose whether to buy Boost, and those that did were already growing. Future buyers gained 1.09 orders a week before they had any ads, while restaurants that never bought stayed flat. Comparing buyers with non-buyers would credit that growth to Boost.

**Why count orders, then convert to rupees?** Order values are noisy and did not differ with Boost ([question 9](answers.md)). Extra orders are valued at the treated group's average order value.

## Result, early cities, weeks 9-16

| | Estimate | 95% interval |
|---|---|---|
| Extra orders per restaurant per week | 1.32 | 0.42 to 2.23 |
| Extra orders in total | 1,832 | 584 to 3,079 |
| Orders credited by 24-hour attribution | 10,236 | |
| Ad spend | ₹19,05,953 | |
| Naive ROAS | 3.00 | |
| **Incremental ROAS** | **0.54** | **0.17 to 0.90** |

Boost was launched by city, so the interval is based on 9 city averages rather than 411 restaurants. That makes it wider and more honest. Of the 126 ways to pick four "early" cities, only 2 give a gap this large (p = 0.016).

## Are the assumptions sound?

The method needs both groups to have followed the same path if Boost had not launched. That cannot be proved, but it can be tested. Figures are orders per restaurant per week.

| Check | Result | 95% interval | Reading |
|---|---|---|---|
| Difference in weekly trend, weeks 1-8 | 0.03 | -0.15 to 0.20 | No sign of diverging trends |
| Fake launch in week 5 | 0.07 | -1.12 to 1.25 | No effect where there should be none |
| Same comparison for restaurants that never bought Boost | 0.12 | -0.57 to 0.80 | No sign of a city-wide shock, or of Boost taking orders from other restaurants |

The gap between the groups by week, relative to weeks 1-8, stays near zero before launch and opens as campaigns start (1 to 21 June):

| Week | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gap | -0.29 | -0.10 | -0.47 | 0.75 | 0.24 | 0.00 | 0.13 | -0.25 | 0.19 | 0.50 | 0.35 | 2.10 | 0.92 | 2.36 | 2.15 | 1.92 |

## Does the answer survive other choices?

| Version | Incremental ROAS | 95% interval |
|---|---|---|
| **Main estimate** | **0.54** | **0.17 to 0.90** |
| Interval based on restaurants instead of cities | 0.53 | 0.27 to 0.79 |
| GMV measured directly | 0.40 | -0.16 to 0.97 |
| Weeks 12-16 only, once all campaigns had started | 0.63 | 0.38 to 0.89 |
| Both launches, all weeks except week 21 (Kolkata outage) | 0.58 | 0.37 to 0.79 |
| Leaving out one city at a time | 0.45 to 0.61 | |

**The weakest point.** Future buyers may have signed up *because* they had been growing. If so, the control group grew more than the treated group would have, and 0.54 is too low. To see how much this could matter, here are comparisons that do not use the control group:

| Comparison | ROAS |
|---|---|
| Extend the treated group's own earlier trend | 0.69 |
| Against non-buyers in the same cities | 0.95 |
| Credit all growth since launch to Boost | 0.97 |

Even the most generous version is just under 1. The exact figure is uncertain, but nothing here comes near 3.

## Where Boost works better (exploratory)

These use both launches. They were chosen after seeing the data and use restaurant-level intervals, so treat them as ideas to test.

| Group (thirds of buyers) | Low | Middle | High |
|---|---|---|---|
| Orders before launch | 0.21 (-0.06 to 0.46) | 0.48 (0.18 to 0.77) | 1.05 (0.57 to 1.53) |
| Bid per click | 1.03 (0.52 to 1.52) | 0.57 (0.22 to 0.94) | 0.27 (0.01 to 0.53) |

Boost appears to do more for restaurants that are already busy, and when clicks are cheap.

## Limits

- The main estimate covers four cities over eight weeks. The pooled estimate suggests the later cities are similar.
- It measures sales, not profit. After food costs and commission, a restaurant keeps only part of each extra rupee, so break-even needs an incremental ROAS well above 1.
- Effects beyond the period, such as new customers who return months later, are not captured.
