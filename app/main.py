"""Web app: ads team dashboard (/), restaurant view (/restaurant), AI analyst (/ask) and their JSON data."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import analyst
from app.db import rows
from app.limits import allow

HERE = Path(__file__).resolve().parent
app = FastAPI(title="Tomato Boost")

# Same formulas as semantic/metrics.yml; tests/test_app.py checks that they agree.
METRICS = """
    coalesce(sum(spend_inr), 0)::double                              as spend,
    coalesce(sum(impressions), 0)::bigint                            as impressions,
    coalesce(sum(clicks), 0)::bigint                                 as clicks,
    coalesce(sum(attributed_orders), 0)::bigint                      as orders,
    coalesce(sum(attributed_gmv_inr), 0)::double                     as gmv,
    sum(clicks) / nullif(sum(impressions), 0)                        as ctr,
    sum(converted_clicks) / nullif(sum(clicks), 0)                   as conversion,
    (sum(attributed_gmv_inr) / nullif(sum(spend_inr), 0))::double    as roas,
    (sum(spend_inr) / nullif(sum(clicks), 0))::double                as cpc
"""


def incremental():
    return rows("""select value, ci_low, ci_high from rpt_incrementality
                   where section = 'main' and estimate = 'incremental_roas'""")[0]


@app.get("/api/options")
def options():
    return {
        "cities": [r["city"] for r in rows("select city from dim_city order by 1")],
        "cuisines": [r["cuisine"] for r in rows("select distinct cuisine from dim_restaurant order by 1")],
        "weeks": rows("""select distinct week_number as week, week_start::varchar as start, (week_start + 6)::date::varchar as "end"
                         from dim_date where week_number >= 8 order by 1"""),
        "restaurants": rows("""select restaurant_id as id, restaurant_name as name, city, ran_boost
                               from dim_restaurant order by restaurant_name"""),
    }


@app.get("/api/ads")
def ads(week_from: int = Query(8, ge=1, le=26), week_to: int = Query(26, ge=1, le=26),
        city: str = "", cuisine: str = ""):
    if week_from > week_to:
        raise HTTPException(400, "week_from must not be after week_to")
    base = """from fct_campaign_day f join dim_date d on d.date_day = f.activity_date
              where d.week_number between ? and ?"""
    span = [week_from, week_to]
    by_city, by_cuisine = " and (? = '' or f.city = ?)", " and (? = '' or f.cuisine = ?)"
    c, u = [city, city], [cuisine, cuisine]
    return {
        "total": rows(f"select {METRICS} {base}{by_city}{by_cuisine}", span + c + u)[0],
        "weekly": rows(f"""select d.week_number as week, d.week_start::varchar as start, {METRICS}
                           {base}{by_city}{by_cuisine} group by all order by 1""", span + c + u),
        # Each breakdown ignores its own filter, so the selected item can be compared with the others.
        "cities": rows(f"select f.city as name, {METRICS} {base}{by_cuisine} group by all", span + u),
        "cuisines": rows(f"select f.cuisine as name, {METRICS} {base}{by_city} group by all", span + c),
        "campaigns": rows(f"""select f.campaign_id, f.restaurant_id, r.restaurant_name as name, f.city, f.cuisine,
                                 k.cpc_bid_inr::double as bid, {METRICS}
                              from fct_campaign_day f join dim_date d on d.date_day = f.activity_date
                              join dim_restaurant r using (restaurant_id)
                              join dim_campaign k on k.campaign_id = f.campaign_id
                              where d.week_number between ? and ?{by_city}{by_cuisine}
                              group by all order by spend desc""", span + c + u),
        "incremental": incremental(),
        "alerts": alerts(week_from, week_to, city),
    }


def alerts(week_from, week_to, city):
    """Days when a city + app version + payment method failed far above the all-India rate for that method.

    A day is flagged with 30+ orders, 15+ failures and a rate more than 5 standard errors above normal.
    Flagged days of the same group become one row.
    """
    return rows("""
        with normal as (
            select payment_method, avg((status = 'payment_failed')::int) as p from fct_orders group by 1
        ), daily as (
            select o.city, o.app_version, o.platform, o.payment_method, o.order_date, count(*) as n,
                count(*) filter (status = 'payment_failed') as failed
            from fct_orders o join dim_date d on d.date_day = o.order_date
            where d.week_number between ? and ? and (? = '' or o.city = ?)
            group by all
        )
        select city, platform, app_version, payment_method, min(order_date)::varchar as first_day,
            max(order_date)::varchar as last_day, sum(n)::bigint as orders, sum(failed)::bigint as failed,
            sum(failed) / sum(n) as rate, any_value(p) as normal_rate
        from daily join normal using (payment_method)
        where n >= 30 and failed >= 15 and failed / n > p + 5 * sqrt(p * (1 - p) / n)
        group by all order by failed desc""", [week_from, week_to, city, city])


@app.get("/api/restaurant/{rid}")
def restaurant(rid: str):
    info = rows("""select restaurant_id as id, restaurant_name as name, city, cuisine, rating::double as rating, ran_boost,
                       campaign_id, boost_start_date::varchar as boost_start, boost_end_date::varchar as boost_end
                   from dim_restaurant where restaurant_id = ?""", [rid])
    if not info:
        raise HTTPException(404, "No such restaurant")
    info = info[0]
    weekly = rows("""
        select d.week_number as week, d.week_start::varchar as start,
            count(o.order_id) filter (o.is_attributed_24h)::bigint as boost_orders,
            count(o.order_id) filter (not o.is_attributed_24h)::bigint as other_orders,
            coalesce(sum(o.items_value_inr), 0)::double as gmv
        from dim_date d left join fct_orders o on o.order_date = d.date_day and o.restaurant_id = ? and o.is_delivered
        group by all order by 1""", [rid])
    totals = rows("""
        select count(*) filter (is_delivered)::bigint as orders,
            coalesce(sum(items_value_inr) filter (is_delivered), 0)::double as gmv,
            avg(items_value_inr) filter (is_delivered)::double as aov,
            avg((status = 'cancelled')::int) as cancel_rate
        from fct_orders where restaurant_id = ?""", [rid])[0]
    city_avg = rows("""
        select count(*) filter (is_delivered) / count(distinct restaurant_id) as orders,
            avg(items_value_inr) filter (is_delivered)::double as aov,
            avg((status = 'cancelled')::int) as cancel_rate
        from fct_orders where city = ?""", [info["city"]])[0]
    out = {"info": info, "weekly": weekly, "totals": totals, "city": city_avg, "incremental": incremental()}
    if info["ran_boost"]:
        out["boost"] = rows(f"select {METRICS} from fct_campaign_day where restaurant_id = ?", [rid])[0]
        out["boost_city"] = rows(f"select {METRICS} from fct_campaign_day where city = ?", [info["city"]])[0]
    return out


class Turn(BaseModel):
    question: str = Field(max_length=1000)
    answer: str = Field(max_length=4000)


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default=[], max_length=6)


@app.post("/api/ask")
def ask(body: Ask, request: Request):
    """Always returns answer, value and sql. The page also uses kind, columns, rows and chart."""
    # Hosts put the visitor's address last in X-Forwarded-For; earlier entries can be forged.
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    problem = allow(forwarded or (request.client.host if request.client else "unknown"))
    if problem:
        return JSONResponse(analyst.reply("error", problem), status_code=429)
    out = analyst.answer(body.question, [t.model_dump() for t in body.history])
    return JSONResponse(out, status_code=503 if out["kind"] == "error" else 200)


@app.get("/health")
def health():
    return {"ok": rows("select count(*) as n from dim_city")[0]["n"] == 9}


@app.get("/")
def ads_page():
    return FileResponse(HERE / "static" / "ads.html")


@app.get("/ask")
def ask_page():
    return FileResponse(HERE / "static" / "ask.html")


@app.get("/restaurant")
def restaurant_page():
    return FileResponse(HERE / "static" / "restaurant.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
