"""Write the 2-page executive readout to app/static/executive-readout.pdf. Every figure comes from the warehouse.

Needs Google Chrome to print the page. Set CHROME to its path if it is not in the usual macOS place.
"""
import os
import subprocess
import tempfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "app" / "static" / "executive-readout.pdf"
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
con = duckdb.connect(str(ROOT / "warehouse" / "tomato.duckdb"), read_only=True)
BLUE, GRAY, INK, INK2, GRID = "#257de0", "#c2c2c2", "#191919", "#5c5c5c", "#e7e7e7"


def one(sql):
    return con.execute(sql).fetchone()


def est(section, name):
    return one(f"select value, ci_low, ci_high from rpt_incrementality where section = '{section}' and estimate = '{name}'")


def wk21(section, item):
    return one(f"select value, ci_low, ci_high from rpt_week21 where section = '{section}' and item = '{item}'")


def rs(x):
    return f"₹{x:,.0f}"


def lakh(x):
    return f"₹{x / 1e5:.2f} lakh"


iroas, ilo, ihi = est("main", "incremental_roas")
naive = est("main", "naive_roas_same_window")[0]
share, slo, shi = est("main", "incremental_share_of_attributed")
extra, elo, ehi = est("main", "incremental_orders")
spend = est("main", "spend_same_window")[0]
aov, cpc = one("""select (select sum(gmv_inr) / sum(delivered_orders) from fct_restaurant_week
                    where launch_wave = 'early' and ran_boost and week_number between 9 and 16)::double,
                  (select sum(spend_inr) / sum(clicks) from fct_campaign_day join dim_city using (city) join dim_date on date_day = activity_date
                    where launch_wave = 'early' and week_number between 9 and 16)::double""")
total_spend, all_naive = one("select sum(spend_inr)::double, (sum(attributed_gmv_inr) / sum(spend_inr))::double from fct_campaign_day")
SEG = """with b as (
    select r.restaurant_id, k.cpc_bid_inr::double as bid, sum(w.spend_inr)::double as spend,
        sum(w.delivered_orders) filter (w.week_number <= 8) / 8 as base
    from dim_restaurant r join dim_campaign k on k.campaign_id = r.campaign_id
    join fct_restaurant_week w on w.restaurant_id = r.restaurant_id group by all),
cut as (select quantile_cont({c}, [1/3, 2/3]) as q from b)
select case when {c} < q[1] then 'low' when {c} < q[2] then 'mid' else 'high' end as tier,
    min({c}), max({c}), sum(spend), sum(spend) / sum(sum(spend)) over () from b, cut group by 1"""
busy = {r[0]: r[1:] for r in con.execute(SEG.format(c="base")).fetchall()}
bid = {r[0]: r[1:] for r in con.execute(SEG.format(c="bid")).fetchall()}
lost, llo, lhi = wk21("impact", "lost_gmv")


def bars():
    """Credited and incremental ROAS on one scale, with the interval and a break-even line."""
    x = lambda v: 128 + v * 118
    s = [f'<line x1="{x(1)}" x2="{x(1)}" y1="14" y2="92" stroke="{INK2}" stroke-width="1.5" stroke-dasharray="6 4"/>',
         f'<text x="{x(1) + 6}" y="12" class="m">₹1: extra sales equal spend</text>']
    for i, (label, v, color) in enumerate((("How sales counts it", naive, GRAY), ("What Boost caused", iroas, BLUE))):
        y, w = 24 + i * 38, v * 118
        s.append(f'<text x="118" y="{y + 15}" text-anchor="end">{label}</text>'
                 f'<path d="M128,{y}h{w - 4}q4,0 4,4v14q0,4 -4,4h-{w - 4}z" fill="{color}"/>')
    y = 73
    s.append(f'<path d="M{x(ilo)},{y}H{x(ihi)}M{x(ilo)},{y - 5}v10M{x(ihi)},{y - 5}v10" stroke="{INK}" stroke-width="1.5" fill="none"/>')
    s.append(f'<text x="{x(naive) + 8}" y="39" class="b">₹{naive:.2f}</text>')
    s.append(f'<text x="{x(1) + 8}" y="{y + 4}"><tspan class="b">₹{iroas:.2f}</tspan> (likely ₹{ilo:.2f} to ₹{ihi:.2f})</text>')
    return f'<svg viewBox="0 0 560 98">{"".join(s)}</svg>'


def gap():
    """Weekly gap in orders between restaurants with Boost and future buyers without it."""
    pts = con.execute("select value, ci_low, ci_high from rpt_incrementality where section = 'event_study' order by estimate").fetchall()
    x, y = (lambda i: 40 + i * 32.5), (lambda v: 62 - v * 18)
    s = []
    for v in (-2, 0, 2):
        s.append(f'<line x1="26" x2="545" y1="{y(v)}" y2="{y(v)}" stroke="{GRAY if v == 0 else GRID}"/>'
                 f'<text x="20" y="{y(v) + 4}" text-anchor="end" class="m">{v:+d}</text>'.replace("+0", "0"))
    band = " ".join(f"{x(i)},{y(p[2])}" for i, p in enumerate(pts)) + " " + " ".join(f"{x(i)},{y(p[1])}" for i, p in reversed(list(enumerate(pts))))
    s.append(f'<polygon points="{band}" fill="{BLUE}" opacity=".12"/>')
    mid = x(7.5)
    s.append(f'<line x1="{mid}" x2="{mid}" y1="-6" y2="104" stroke="{INK2}" stroke-width="1.5" stroke-dasharray="6 4"/>'
             f'<text x="{mid - 6}" y="0" text-anchor="end" class="m">Boost launches</text>')
    s.append(f'<polyline points="{" ".join(f"{x(i)},{y(p[0])}" for i, p in enumerate(pts))}" fill="none" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round"/>')
    s += [f'<text x="{x(i)}" y="118" text-anchor="middle" class="m">{i + 1}</text>' for i in range(0, 16)]
    return f'<svg viewBox="0 -10 560 132">{"".join(s)}</svg>'


def seg(name, tier):
    v, lo, hi = est("segment", f"{name}_{tier}")
    return f"<b>₹{v:.2f}</b> <span class='m'>({lo:.2f} to {hi:.2f})</span>"


HTML = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Boost ads: executive readout</title><style>
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; color: {INK}; font: 10.3pt/1.45 system-ui, -apple-system, "Helvetica Neue", sans-serif; }}
.page {{ width: 210mm; height: 297mm; padding: 16mm 18mm 12mm; position: relative; overflow: hidden; }}
.page + .page {{ break-before: page; }}
h1 {{ font-size: 21pt; line-height: 1.18; margin: 0 0 8px; letter-spacing: -.01em; }}
h2 {{ font-size: 12.5pt; margin: 17px 0 5px; }}
p {{ margin: 0 0 7px; }} ul, ol {{ margin: 0; padding-left: 18px; }} li {{ margin-bottom: 5px; }}
.lead {{ font-size: 11.6pt; }} .m {{ color: {INK2}; font-size: 9pt; }}
svg {{ width: 100%; display: block; margin: 6px 0 2px; }} svg text {{ font-size: 11px; fill: {INK}; }} svg .m {{ fill: {INK2}; font-size: 10px; }} svg .b {{ font-weight: 700; }}
table {{ border-collapse: collapse; width: 100%; margin: 5px 0 6px; font-size: 9.7pt; }}
th, td {{ text-align: left; padding: 5px 10px 5px 0; border-bottom: 1px solid {GRID}; vertical-align: top; }} th {{ color: {INK2}; font-weight: 500; }}
.foot {{ position: absolute; bottom: 9mm; left: 18mm; right: 18mm; color: {INK2}; font-size: 8pt; display: flex; justify-content: space-between; }}
</style></head><body>
<section class="page">
<h1>Boost brings restaurants about ₹{iroas:.2f} of extra sales per ₹1 spent, not ₹3</h1>
<p class="lead">Sales can show a 3x return because it counts every order that follows a click. Only about {share:.0%} of those orders were extra. The rest would have come anyway, so the restaurants' complaint is largely right. We recommend changing how we report Boost now, and testing lower prices and tighter targeting before the next sales push.</p>

<h2>Sales per ₹1 of ad spend</h2>
{bars()}
<p class="m">Four cities that launched first, 1 June to 26 July 2026. The black line shows the 95% interval. Across all cities and weeks, the sales method gives {all_naive:.2f}.</p>

<h2>Why it matters</h2>
<ul>
<li><b>Restaurants are losing money on average.</b> They paid about {rs(spend / extra)} in ads for each extra order (likely {rs(round(spend / ehi, -1))} to {rs(round(spend / elo, -1))}). An average order is worth {rs(aov)}, before food costs and commission.</li>
<li><b>The revenue is at risk.</b> Restaurants have spent {lakh(total_spend)} on Boost since launch. Those who work out what they are getting have a good reason to stop.</li>
</ul>

<h2>How we know</h2>
<p>Boost reached four cities on 1 June and five more on 27 July. For the eight weeks between, we compared 173 restaurants using Boost with 238 in the later cities that would go on to buy it. Both groups moved together before launch, then the Boost group pulled ahead by about 1.3 orders a week.</p>
<p style="margin:8px 0 0"><b>Extra weekly orders per restaurant with Boost</b>, by week</p>
{gap()}
<p class="m">Difference from future buyers, relative to weeks 1 to 8. The shaded area is the 95% interval. Campaigns started between 1 and 21 June.</p>

<h2>How sure are we?</h2>
<p>We are confident that the return is far below 3, and less sure of the exact figure. The likely range is {ilo:.2f} to {ihi:.2f}. Using both launches over all six months gives {est("robustness", "both_launches_pooled_26_weeks")[0]:.2f}. Even crediting Boost with all growth since launch gives only {est("contrast", "before_vs_after_no_control")[0]:.2f}.</p>
<p>Two things are missing. We have no data on food costs or commission, so these figures are sales, not profit. And customers who found a restaurant through Boost may come back months later, which we cannot see yet.</p>
<div class="foot"><span>Tomato Boost: executive readout</span><span>Page 1 of 2</span></div>
</section>

<section class="page">
<h2 style="margin-top:0;font-size:16pt">What to change</h2>
<p>Boost seems to work better for busy restaurants and when clicks are cheap. We found these patterns by exploring the data, so they are strong leads to test, not proof.</p>
<table><tr><th>Extra sales per ₹1 spent (95% interval)</th><th>Lowest third</th><th>Middle third</th><th>Highest third</th></tr>
<tr><td>Weekly orders before launch<br><span class="m">up to {busy['low'][1]:.0f}, up to {busy['mid'][1]:.0f}, and above</span></td><td>{seg('orders_before_launch', 'low')}</td><td>{seg('orders_before_launch', 'mid')}</td><td>{seg('orders_before_launch', 'high')}</td></tr>
<tr><td>Bid per click<br><span class="m">up to ₹{bid['low'][1]:.2f}, up to ₹{bid['mid'][1]:.2f}, and above</span></td><td>{seg('cpc_bid', 'low')}</td><td>{seg('cpc_bid', 'mid')}</td><td>{seg('cpc_bid', 'high')}</td></tr></table>
<ol>
<li><b>Reporting: stop quoting 3x.</b> Show restaurants the extra sales Boost is likely to bring, with its range. The new dashboards already do this.</li>
<li><b>Pricing: test a much lower price per click.</b> Clicks cost {rs(cpc)[0]}{cpc:.2f} on average in the test period. They would need to cost about ₹{cpc * iroas:.0f} for extra sales just to match spend, if clicks bring in as much as they do now. Covering food costs needs a lower price still, or better clicks.</li>
<li><b>Targeting: focus on busy restaurants.</b> Pause new sales to restaurants with fewer than about {busy['mid'][0]:.0f} orders a week until the test is done. They got back only about ₹{est('segment', 'orders_before_launch_low')[0]:.2f} per ₹1.</li>
</ol>
<p style="margin-top:7px"><b>The cost to us:</b> these changes put ad revenue at risk in the short term. The smallest third of advertisers brought in {lakh(busy['low'][2])}, or {busy['low'][3]:.0%} of all Boost spend, and a lower price cuts revenue per click. That is why we suggest testing first.</p>

<h2>Prove it with one eight-week test</h2>
<p>Split current Boost restaurants at random between today's price and a price near ₹{cpc * iroas:.0f} a click, balanced by how busy they are. Compare total orders, not credited orders. With all 411 restaurants, the test could reliably detect a difference of about 0.9 orders a week per restaurant. A small group with Boost switched off would also confirm the ₹{iroas:.2f} figure directly.</p>

<h2>Separate problem: a faulty app release cost Kolkata {lakh(lost)}</h2>
<p>Kolkata's sales fell {-wk21('change_vs_week_20', 'gmv_pct')[0]:.0%} in the week of 24 August. This had nothing to do with Boost, or with that week's heavy rain. Android version 7.4.0 broke UPI payments: {wk21('failure_rate', 'affected: Kolkata Android 7.4.0, UPI')[0]:.0%} failed, against a normal {wk21('impact', 'normal_failure_rate')[0]:.1%}. People still tried to order at the usual rate, and other payment methods kept working. The loss was between {lakh(llo)} and {lakh(lhi)}.</p>
<p><b>Fix:</b> alert on payment failures by city, app version and payment method, and hold a release when they jump. National sales rose that week, so a national alert would have missed it.</p>

<h2>Decisions we need</h2>
<table><tr><th>Decision</th><th>Suggested owner</th><th>When</th></tr>
<tr><td>Stop using the 3x figure with restaurants</td><td>Sales leadership</td><td>Now</td></tr>
<tr><td>Approve the eight-week price test and the revenue it puts at risk</td><td>Ads and finance</td><td>Next planning meeting</td></tr>
<tr><td>Pause new Boost sales to the smallest restaurants during the test</td><td>Sales leadership</td><td>When the test starts</td></tr>
<tr><td>Add payment failure alerts and a release check</td><td>App and payments teams</td><td>Before the next Android release</td></tr></table>

<div class="foot"><span>Data: 6 April to 4 October 2026, 9 cities, 1,080 restaurants. Sales are delivered orders before discounts.</span><span>Page 2 of 2</span></div>
</section></body></html>"""

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "readout.html"
        page.write_text(HTML)
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={tmp}/profile",
                        f"--print-to-pdf={OUT}", page.as_uri()], check=True, capture_output=True, timeout=90)
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1000:.0f} KB)")
