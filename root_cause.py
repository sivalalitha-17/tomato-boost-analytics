"""M4: why did Kolkata's GMV drop in week 21 (24-30 August)?

Splits the drop into its parts, compares UPI failure rates with every control group, and sizes the loss.
Called by build.py. Writes to the table rpt_week21.
"""
import math

import numpy as np

SEED, DRAWS = 20260824, 4000
BUG = "city = 'Kolkata' and app_version = '7.4.0' and payment_method = 'UPI'"
WEEK = "order_date between date '2026-08-24' and date '2026-08-30'"
PARTS = ["traffic", "order_conversion", "payment_success", "delivery_after_payment", "order_value"]


def week_factors(con, weeks):
    """GMV = sessions x attempts/session x paid/attempts x delivered/paid x GMV/delivered. Weekly average."""
    s, a, f, d, g = con.execute(f"""
        select sum(sessions)::double, sum(order_attempts)::double, sum(payment_failed_orders)::double,
               sum(delivered_orders)::double, sum(gmv_inr)::double
        from fct_city_day join dim_date on date_day = calendar_date
        where city = 'Kolkata' and week_number in ({','.join(map(str, weeks))})""").fetchone()
    n = len(weeks)
    return [s / n, a / s, (a - f) / a, d / (a - f), g / d], g / n


def run(con):
    rows = []

    def add(section, item, unit, value, lo=None, hi=None):
        rows.append([section, item, unit] + [None if v is None else float(v) for v in (value, lo, hi)])

    # 1. Decomposition. Log-mean weights make the parts add up exactly to the change in GMV.
    f1, g1 = week_factors(con, [21])
    typical = [17, 18, 19, 20, 22, 23, 24, 25]
    for label, weeks in (("vs_week_20", [20]), ("vs_typical_week", typical)):
        f0, g0 = week_factors(con, weeks)
        weight = (g1 - g0) / math.log(g1 / g0)
        add(f"change_{label}", "gmv", "INR", g1 - g0)
        add(f"change_{label}", "gmv_pct", "ratio", g1 / g0 - 1)
        for part, x0, x1 in zip(PARTS, f0, f1):
            add(f"parts_{label}", part, "INR", weight * math.log(x1 / x0))
            add(f"pct_{label}", part, "ratio", x1 / x0 - 1)

    # 2. UPI failure rate: the affected group against every comparison
    controls = {
        "affected: Kolkata Android 7.4.0, UPI": f"{BUG}",
        "same app, other payment methods": f"city = 'Kolkata' and app_version = '7.4.0' and payment_method <> 'UPI'",
        "same week, old Android app, UPI": f"city = 'Kolkata' and app_version = '7.3.5' and payment_method = 'UPI' and {WEEK}",
        "same week, iOS, UPI": f"city = 'Kolkata' and platform = 'ios' and payment_method = 'UPI' and {WEEK}",
        "same week, web, UPI": f"city = 'Kolkata' and platform = 'web' and payment_method = 'UPI' and {WEEK}",
        "after the fix, Android 7.4.1, UPI": "city = 'Kolkata' and app_version = '7.4.1' and payment_method = 'UPI'",
        "same week, other cities, Android, UPI": f"city <> 'Kolkata' and platform = 'android' and payment_method = 'UPI' and {WEEK}",
    }
    for name, where in controls.items():
        n, rate = con.execute(f"select count(*), avg((status = 'payment_failed')::int) from fct_orders where {where}").fetchone()
        half = 1.96 * math.sqrt(rate * (1 - rate) / n)
        add("failure_rate", name, "ratio", rate, max(0, rate - half), rate + half)
        add("failure_rate_orders", name, "orders", n)

    # 3. Impact: failures above the normal rate, times the share of paid orders that get delivered, times their value
    orders = con.execute(f"select (status = 'payment_failed')::int, items_value_inr::double from fct_orders where {BUG} order by order_id").fetchall()
    fail, value = (np.array(x, float) for x in zip(*orders))
    normal_fail, normal_deliver = con.execute("""
        select avg((status = 'payment_failed')::int),
               avg((status = 'delivered')::int) filter (status <> 'payment_failed')
        from fct_orders join dim_date on date_day = order_date
        where city = 'Kolkata' and platform = 'android' and payment_method = 'UPI' and week_number <> 21""").fetchone()

    def loss(f, v):
        lost = (f.sum() - normal_fail * len(f)) * normal_deliver
        return lost, lost * v[f == 1].mean()
    rng = np.random.default_rng(SEED)
    picks = [rng.integers(0, len(fail), len(fail)) for _ in range(DRAWS)]
    draws = np.array([loss(fail[i], value[i]) for i in picks])
    lost_orders, lost_gmv = loss(fail, value)
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0)
    add("impact", "upi_attempts_on_7_4_0", "orders", len(fail))
    add("impact", "failed_payments", "orders", fail.sum())
    add("impact", "normal_failure_rate", "ratio", normal_fail)
    add("impact", "lost_delivered_orders", "orders", lost_orders, lo[0], hi[0])
    add("impact", "lost_gmv", "INR", lost_gmv, lo[1], hi[1])
    for label in ("vs_week_20", "vs_typical_week"):
        drop = -next(r[3] for r in rows if r[0] == f"change_{label}" and r[1] == "gmv")
        add("impact", f"share_of_drop_{label}", "ratio", lost_gmv / drop)

    # 4. Did customers come back?
    retry, other = con.execute(f"""
        select count(*) filter (exists (select 1 from fct_orders o where o.customer_id = f.customer_id and o.is_delivered
                   and o.restaurant_id = f.restaurant_id and o.order_ts > f.order_ts and o.order_ts <= f.order_ts + interval 24 hour)),
               count(*) filter (exists (select 1 from fct_orders o where o.customer_id = f.customer_id and o.is_delivered
                   and o.order_ts > f.order_ts and o.order_ts <= f.order_ts + interval 24 hour))
        from fct_orders f where {BUG} and status = 'payment_failed'""").fetchone()
    add("recovery", "reordered_same_restaurant_24h", "orders", retry)
    add("recovery", "reordered_anywhere_24h", "orders", other)
    for failed, share in con.execute(f"""
        with x as (select customer_id, max((status = 'payment_failed')::int) failed from fct_orders
                   where {BUG} and customer_id is not null group by 1)
        select failed, avg((exists (select 1 from fct_orders o where o.customer_id = x.customer_id
                   and o.order_date > date '2026-08-30'))::int) from x group by 1""").fetchall():
        add("recovery", "ordered_later_" + ("payment_failed" if failed else "no_failure"), "ratio", share)

    # 5. Rain, tested on every other city-day
    a, s, h = con.execute("""
        with x as (
            select rain_mm, order_attempts / avg(order_attempts) over (partition by city, isodow(calendar_date)) as rel,
                payment_failed_orders / order_attempts as pf
            from fct_city_day where not (city = 'Kolkata' and calendar_date between date '2026-08-24' and date '2026-08-30'))
        select avg(rel) filter (rain_mm > 25) - 1, avg(pf) filter (rain_mm > 25), count(*) filter (rain_mm > 25) from x""").fetchone()
    add("rain", "orders_on_heavy_rain_days_vs_normal", "ratio", a)
    add("rain", "payment_failure_on_heavy_rain_days", "ratio", s)
    add("rain", "heavy_rain_city_days", "days", h)

    con.execute("""create or replace table rpt_week21
        (section varchar, item varchar, unit varchar, value double, ci_low double, ci_high double)""")
    con.executemany("insert into rpt_week21 values (?, ?, ?, ?, ?, ?)", rows)
    print(f"  built rpt_week21            {len(rows):>10,} rows")


if __name__ == "__main__":
    import duckdb
    from pathlib import Path
    con = duckdb.connect(str(Path(__file__).resolve().parent / "warehouse" / "tomato.duckdb"))
    run(con)
    for r in con.execute("select * from rpt_week21").fetchall():
        print(f"{r[0]:<24}{r[1]:<42}" + "".join(f"{x:>14,.4f}" if x is not None else f"{'':>14}" for x in r[3:]))
