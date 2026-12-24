"""Offline tests of the analyst: SQL guard, tool loop and reply format. No API key needed.

Run: .venv/bin/python -m tests.test_analyst
"""
import json
from types import SimpleNamespace as NS

from app import analyst, db, limits

GOOD = [
    "select count(*) from fct_orders",
    "with a as (select * from fct_orders) select count(*) from a",
    "select city, sum(gmv_inr) g from fct_city_day group by all order by g desc",
    "select 1 union all select count(*) from dim_city",
    "select * from range(3)",
]
BAD = [
    "", "drop table fct_orders", "delete from fct_orders", "update dim_city set city = 'x'", "truncate fct_orders",
    "insert into dim_city select * from dim_city", "create table x as select 1", "alter table dim_city add column x int",
    "select 1; drop table dim_city", "copy dim_city to 'x.csv'", "select * from read_csv('/etc/passwd')",
    "select * from '/etc/passwd'", "select * from read_text('/etc/passwd')", "select * from glob('/*')", "attach 'x.db'",
    "set threads = 8", "pragma database_list", "install httpfs", "export database 'x'", "select * from duckdb_settings()",
    "select * from information_schema.tables", "with x as (delete from dim_city returning *) select * from x",
]


def guard():
    for sql in GOOD:
        db.run_checked(sql)
    for sql in BAD:
        try:
            db.run_checked(sql)
        except db.SqlRejected:
            continue
        raise AssertionError(f"guard let through: {sql}")
    # The database itself must refuse too, in case the parser ever misses something.
    for sql in ("drop table fct_orders", "copy dim_city to '/tmp/x.csv'", "select * from read_text('/etc/hosts')", "set enable_external_access = true"):
        try:
            db.con.cursor().execute(sql)
        except Exception:
            continue
        raise AssertionError(f"database allowed: {sql}")


def script(*steps):
    """Replace the model with scripted replies; returns the message lists it was sent."""
    steps, seen = list(steps), []

    def fake(messages):
        seen.append(list(messages))
        kind, body = steps.pop(0)
        if kind == "sql":
            return NS(stop_reason="tool_use", content=[NS(type="tool_use", id="t", input={"sql": body})])
        if kind == "out":
            return NS(stop_reason="end_turn", content=[NS(type="text", text=json.dumps(body))])
        return NS(stop_reason=kind, content=[])
    analyst.call = fake
    return seen


def out(kind="answer", col=None, chart=None):
    return ("out", {"kind": kind, "answer": "text", "headline_column": col, "chart": chart})


def loop():
    real = analyst.call
    ctr = "select city, sum(clicks) / sum(impressions) as ctr from fct_campaign_day group by 1 order by 2 desc"
    script(("sql", ctr), out(col="city", chart={"type": "bar", "x": "city", "y": "ctr"}))
    r = analyst.answer("q")
    assert (r["value"], r["sql"], r["chart"]["y"], len(r["rows"])) == ("Ahmedabad", ctr, "ctr", 9), r
    # A failed query goes back to the model as an error, and the next one is used.
    seen = script(("sql", "drop table dim_city"), ("sql", "select nope from dim_city"), ("sql", "select count(*) as n from dim_city"), out(col="n"))
    assert analyst.answer("q")["value"] == 9
    assert [m["content"][0]["is_error"] for m in seen[-1][2::2]] == [True, True, False]
    for kind in ("clarify", "refuse"):
        script(out(kind))
        r = analyst.answer("q")
        assert (r["kind"], r["value"], r["sql"]) == (kind, None, "")
    script(out(col="n"))
    assert analyst.answer("q")["kind"] == "error", "an answer without a query must not be returned"
    script(("sql", "select city, launch_wave from dim_city"), out(col="missing", chart={"type": "bar", "x": "city", "y": "launch_wave"}))
    r = analyst.answer("q")
    assert r["value"] is None and r["chart"] is None
    script(*[("sql", "select 1")] * analyst.MAX_STEPS)
    assert analyst.answer("q")["kind"] == "error"
    for stop in ("max_tokens", "schema_enforcement_failed"):
        script((stop, None))
        assert analyst.answer("q")["kind"] == "error"
    script(("refusal", None))
    assert analyst.answer("q")["kind"] == "refuse"
    analyst.call = real


def limit():
    limits.PER_MINUTE, limits.PER_DAY = 2, 3
    assert [limits.allow("a") is None for _ in range(3)] == [True, True, False]
    assert [limits.allow("b") is None for _ in range(2)] == [True, False]


if __name__ == "__main__":
    guard()
    loop()
    limit()
    assert "incremental_roas" in analyst.build_system()
    print(f"analyst checks passed ({len(BAD)} unsafe queries blocked)")
