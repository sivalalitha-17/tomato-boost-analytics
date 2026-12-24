"""M3: what did Boost cause? Difference-in-differences on the staggered city rollout.

Treated:  restaurants in the 4 early cities that bought Boost.
Control:  restaurants in the 5 late cities that later bought Boost, before they could.
Before:   weeks 1-8.   After: weeks 9-16 (early cities launched, late cities not yet).

Called by build.py. Writes every estimate to the table rpt_incrementality.
"""
from itertools import combinations

import numpy as np

WEEKS, SEED, DRAWS = 26, 20260601, 2000
PRE, POST = slice(0, 8), slice(8, 16)       # zero-based: weeks 1-8 and 9-16
KOLKATA_OUTAGE = 20                         # week 21, left out of the pooled estimate


def t_crit(df):
    """Two-sided 95% critical value of Student's t, by numerical integration."""
    x = np.linspace(0, 60, 600_001)
    pdf = (1 + x * x / df) ** (-(df + 1) / 2)
    cdf = np.cumsum(pdf)
    return float(x[np.searchsorted(cdf / cdf[-1], 0.95)])


def load(con):
    r = con.execute("""
        select r.restaurant_id, r.city, r.ran_boost, c.launch_wave = 'early' as early, k.cpc_bid_inr::double as bid
        from dim_restaurant r join dim_city c using (city) left join dim_campaign k using (campaign_id)
        order by r.restaurant_id""").fetchall()
    p = con.execute("""
        select delivered_orders::double o, gmv_inr::double g, spend_inr::double s
        from fct_restaurant_week order by restaurant_id, week_number""").fetchnumpy()
    d = {k: np.asarray(p[k]).reshape(len(r), WEEKS) for k in "ogs"}
    d["city"] = np.array([x[1] for x in r])
    d["buyer"] = np.array([x[2] for x in r], bool)
    d["early"] = np.array([x[3] for x in r], bool)
    d["bid"] = np.array([x[4] if x[4] is not None else np.nan for x in r], float)
    return d


def change(y, pre=PRE, post=POST):
    return y[:, post].mean(1) - y[:, pre].mean(1)


def did(delta, mask, early):
    """Restaurant-level DiD with unequal-variance 95% interval."""
    a, b = delta[mask & early], delta[mask & ~early]
    est = a.mean() - b.mean()
    se = (a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)) ** 0.5
    return est, est - 1.96 * se, est + 1.96 * se


def did_city(delta, mask, d):
    """DiD on 9 city averages, because the launch was decided by city. Returns est, lo, hi, permutation p."""
    cities = sorted(set(d["city"]))
    avg = {c: delta[mask & (d["city"] == c)].mean() for c in cities}
    treated = {c for c in cities if d["early"][d["city"] == c][0]}

    def gap(group):
        return np.mean([avg[c] for c in group]) - np.mean([avg[c] for c in cities if c not in group])

    a = np.array([avg[c] for c in cities if c in treated])
    b = np.array([avg[c] for c in cities if c not in treated])
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    est, half = gap(treated), t_crit(df) * (va + vb) ** 0.5
    perms = np.array([abs(gap(set(g))) for g in combinations(cities, len(treated))])
    return est, est - half, est + half, float((perms >= abs(est) - 1e-9).mean())


def pooled(y, spend, z, idx, weeks):
    """GMV per rupee using both launches: launch status is the instrument for spend (restaurant and week effects)."""
    def resid(x):
        q = x[np.ix_(idx, weeks)]
        return q - q.mean(1, keepdims=True) - q.mean(0) + q.mean()
    rz = resid(z)
    return (rz * resid(y)).sum() / (rz * resid(spend)).sum()


def boot(f, idx, rng, draws=DRAWS):
    return np.quantile([f(rng.choice(idx, len(idx))) for _ in range(draws)], [0.025, 0.975])


def run(con):
    d = load(con)
    o, g, s, buyer, early = d["o"], d["g"], d["s"], d["buyer"], d["early"]
    rng = np.random.default_rng(SEED)
    rows = []

    def add(name, group, unit, est, lo=None, hi=None, p=None):
        rows.append([name, group, unit] + [None if v is None else float(v) for v in (est, lo, hi, p)])

    treated = buyer & early
    aov = g[treated][:, POST].sum() / o[treated][:, POST].sum()
    spend = s[treated][:, POST].mean()      # rupees per treated restaurant per week
    to_roas = aov / spend
    n_rw = treated.sum() * 8

    # Main estimate
    d_orders, d_gmv = change(o), change(g)
    e = did_city(d_orders, buyer, d)
    add("orders_per_restaurant_week", "main", "orders", *e)
    add("incremental_orders", "main", "orders", *[x * n_rw for x in e[:3]], e[3])
    add("incremental_roas", "main", "ratio", *[x * to_roas for x in e[:3]], e[3])
    naive = con.execute("""
        select sum(attributed_orders), sum(attributed_gmv_inr) / sum(spend_inr), sum(spend_inr)
        from fct_campaign_day join dim_city using (city) join dim_date on date_day = activity_date
        where launch_wave = 'early' and week_number between 9 and 16""").fetchone()
    add("attributed_orders_same_window", "main", "orders", naive[0])
    add("naive_roas_same_window", "main", "ratio", naive[1])
    add("spend_same_window", "main", "INR", naive[2])
    add("incremental_share_of_attributed", "main", "ratio", *[x * n_rw / float(naive[0]) for x in e[:3]])

    # Assumption checks (orders per restaurant per week; all should be near zero)
    half1, half2 = slice(0, 4), slice(4, 8)
    add("placebo_weeks_5_8_vs_1_4", "check", "orders", *did_city(change(o, half1, half2), buyer, d))
    t = np.arange(8) - 3.5
    add("pre_trend_slope_gap_per_week", "check", "orders", *did((o[:, PRE] * t).sum(1) / (t @ t), buyer, early))
    add("non_buyers_same_comparison", "check", "orders", *did_city(d_orders, ~buyer, d))
    for w in range(16):
        add(f"week_{w + 1:02d}", "event_study", "orders", *did(o[:, w] - o[:, PRE].mean(1), buyer, early))

    # Robustness (all incremental ROAS)
    add("restaurant_level_interval", "robustness", "ratio", *[x * to_roas for x in did(d_orders, buyer, early)])
    add("gmv_measured_directly", "robustness", "ratio", *[x / spend for x in did_city(d_gmv, buyer, d)[:3]])
    steady = slice(11, 16)
    add("after_ramp_up_weeks_12_16", "robustness", "ratio",
        *[x * aov / s[treated][:, steady].mean() for x in did_city(change(o, PRE, steady), buyer, d)[:3]])
    for c in sorted(set(d["city"])):
        keep = buyer & (d["city"] != c)
        sp = s[keep & early][:, POST].mean()
        add(f"without_{c}", "leave_one_city_out", "ratio", *[x * aov / sp for x in did(d_orders, keep, early)])
    z = np.zeros_like(o)
    z[early, 8:] = 1
    z[~early, 16:] = 1
    value = o * (g.sum(1) / o.sum(1))[:, None]      # orders x the restaurant's own average order value
    weeks = np.array([w for w in range(WEEKS) if w != KOLKATA_OUTAGE])

    def pool(idx):
        return pooled(value, s, z, idx, weeks)
    idx = np.flatnonzero(buyer)
    add("both_launches_pooled_26_weeks", "robustness", "ratio", pool(idx), *boot(pool, idx, rng))

    # Weaker comparisons, for contrast
    drift = d_orders[buyer & ~early].mean()
    add("future_buyers_growth_without_boost", "contrast", "orders", drift)
    add("buyers_vs_non_buyers_same_cities", "contrast", "ratio",
        (d_orders[treated].mean() - d_orders[~buyer & early].mean()) * to_roas)
    add("before_vs_after_no_control", "contrast", "ratio", d_orders[treated].mean() * to_roas)
    slope = ((o[:, PRE] * t).sum(1) / (t @ t))[treated].mean()
    add("own_pre_trend_extended", "contrast", "ratio", (d_orders[treated].mean() - slope * 8) * to_roas)

    # Exploratory segments, pooled method
    base = o[:, PRE].mean(1)
    for label, v in (("orders_before_launch", base), ("cpc_bid", d["bid"])):
        third = np.digitize(v, np.quantile(v[buyer], [1 / 3, 2 / 3]))
        for k, tier in enumerate(("low", "mid", "high")):
            seg = np.flatnonzero(buyer & (third == k))
            add(f"{label}_{tier}", "segment", "ratio", pool(seg), *boot(pool, seg, rng, 1000))

    con.execute("""create or replace table rpt_incrementality
        (estimate varchar, section varchar, unit varchar, value double, ci_low double, ci_high double, p_value double)""")
    con.executemany("insert into rpt_incrementality values (?, ?, ?, ?, ?, ?, ?)", rows)
    print(f"  built rpt_incrementality    {len(rows):>10,} rows")


if __name__ == "__main__":
    import duckdb
    from pathlib import Path
    con = duckdb.connect(str(Path(__file__).resolve().parent / "warehouse" / "tomato.duckdb"))
    run(con)
    for r in con.execute("select * from rpt_incrementality").fetchall():
        print(f"{r[1]:<20}{r[0]:<40}" + "".join(f"{x:>12.3f}" if x is not None else f"{'':>12}" for x in r[3:]))
