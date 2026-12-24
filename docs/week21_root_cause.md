# Why did Kolkata's GMV drop in week 21?

**Android app version 7.4.0 broke UPI payments.** It was in use only in Kolkata, from 24 to 29 August. While it was live, 64% of its UPI orders failed at payment, against a normal rate of 1.4%. This cost about **₹3.35 lakh in GMV** (95% interval ₹3.10 to ₹3.60 lakh), or roughly 569 delivered orders. That is 85% of the drop from week 20, and 96% of the shortfall against a typical week.

The figures come from [`root_cause.py`](../root_cause.py) and are stored in the table `rpt_week21`.

## Which part of GMV broke?

GMV fell from ₹18.95 lakh in week 20 to ₹14.99 lakh in week 21, down ₹3.96 lakh (20.9%).

GMV = traffic × conversion × order value. Conversion is split into three steps here, because only one of them broke.

| Part | Change | Effect on GMV |
|---|---|---|
| Traffic (app sessions) | -1.4% | -₹24,400 |
| Conversion: orders placed per session | +0.4% | +₹6,081 |
| **Conversion: orders that got through payment** | **-17.4%** | **-₹3,21,898** |
| Conversion: paid orders that were delivered | -1.1% | -₹18,629 |
| Order value | -2.2% | -₹37,331 |
| **Total** | **-20.9%** | **-₹3,96,176** |

People opened the app and placed orders as usual. The orders failed at payment.

## Which orders failed?

| Group | UPI orders unless noted | Failed at payment |
|---|---|---|
| **Kolkata, Android 7.4.0** | **940** | **64.5%** |
| Same app version, card, wallet and cash | 434 orders | 2.8% |
| Same week, Kolkata, older Android 7.3.5 | 323 | 1.2% |
| Same week, Kolkata, iOS | 696 | 1.7% |
| Same week, Kolkata, web | 184 | 1.1% |
| Same week, other cities, Android | 10,834 | 1.8% |
| Kolkata, Android 7.4.1 (30 August) | 260 | 1.9% |

Only the combination of 7.4.0 and UPI failed. Changing any one thing (app version, payment method, platform or city) brings the rate back to normal.

## Day by day, Kolkata Android

| Date | Share of Android sessions on 7.4.0 | UPI failure rate on 7.4.0 |
|---|---|---|
| 23 August | 0% | |
| 24 August | 32% | 60% |
| 25 August | 67% | 68% |
| 26 August | 87% | 59% |
| 27 August | 86% | 66% |
| 28 August | 84% | 66% |
| 29 August | 87% | 65% |
| 30 August | 0% (7.4.1 released) | |

Version 7.4.1 appears for one day only. From 31 August all Kolkata Android users are back on 7.3.5, so 7.4 seems to have been withdrawn. Payments were normal on both.

## Correlation or cause?

Heavy rain hit Kolkata in the same week, averaging 34 mm a day, the wettest week for any city in the data. It is a tempting explanation, but the evidence does not support it:

- **Rain does not reduce orders here.** On the 97 other city-days with more than 25 mm, orders were 4% *higher* than normal, and payment failures were normal at 1.5%.
- **Demand held up.** Sessions and orders placed per session barely moved.
- **Rain falls on everyone.** iOS, web and older Android users in the same city and week paid without trouble.

The app release passes the tests rain fails. The failures start with 7.4.0, affect only its users, affect only one payment method, and stop when it is replaced.

Other causes that do not fit:

- **Boost:** GMV fell equally at restaurants with and without it (21% each).
- **Cuisine:** every cuisine fell.
- **Festival or national slowdown:** Kolkata had no festival that week, and no other city fell by more than 4%.

This is still observational data. The release notes and payment gateway logs for 7.4.0 would confirm the exact fault.

## How the loss was sized

1. 940 UPI orders were placed on 7.4.0, and 606 failed at payment.
2. At the normal 1.4% rate, about 14 would have failed, so about 592 failures were caused by the bug.
3. About 96% of paid orders are normally delivered, which leaves 569 lost deliveries.
4. The failed orders averaged ₹589, giving ₹3.35 lakh.

Hardly any of this came back. None of the 606 failed orders was followed by a delivered order from the same restaurant within 24 hours, and only 28 by one from any restaurant. There is no sign of lasting damage: 62% of affected customers ordered again later, against 57% of 7.4.0 UPI customers whose payments all went through.

## What to change

- **Alert on payment failure rate by city, app version and payment method.** On 24 August this would have shown 60% against a normal 1.4%. All-India GMV rose 0.67% that week, so a national GMV alert would have missed it.
- **Hold a release if payment success drops** in its first city, before rolling it out further.
- **Offer another payment method when UPI fails.** Card, wallet and cash all worked on the same app version.
