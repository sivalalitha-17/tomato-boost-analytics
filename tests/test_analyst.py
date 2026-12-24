"""Offline tests of the analyst: SQL guard, tool loop and reply format. No API key needed.

Run: .venv/bin/python -m tests.test_analyst
"""
import json
import logging
import time

from google.genai.interactions import Interaction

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


def script(*replies):
    """Replace the model with scripted replies, built from the SDK's own types. Returns the steps it was sent."""
    replies, seen = list(replies), []

    def fake(model, steps):
        seen.append(list(steps))
        kind, body = replies.pop(0)
        if kind == "sql":
            made = [{"type": "thought", "signature": "c2ln"},
                    {"type": "function_call", "id": "t", "name": "run_sql", "arguments": {"sql": body}}]
            return Interaction.model_validate({"id": "i", "status": "requires_action", "steps": made})
        made = [{"type": "model_output", "content": [{"type": "text", "text": body}]}] if body else []
        return Interaction.model_validate({"id": "i", "status": kind, "steps": made, "output_text": body})
    analyst.call = fake
    return seen


def out(kind="answer", col=None, chart=None):
    return ("completed", json.dumps({"kind": kind, "answer": "text", "headline_column": col, "chart": chart}))


def loop():
    real = analyst.call
    ctr = "select city, sum(clicks) / sum(impressions) as ctr from fct_campaign_day group by 1 order by 2 desc"
    script(("sql", ctr), out(col="city", chart={"type": "bar", "x": "city", "y": "ctr"}))
    r = analyst.answer("q")
    assert (r["value"], r["sql"], r["chart"]["y"], len(r["rows"])) == ("Ahmedabad", ctr, "ctr", 9), r
    # A failed query goes back to the model as an error, and the next one is used.
    seen = script(("sql", "drop table dim_city"), ("sql", "select nope from dim_city"), ("sql", "select count(*) as n from dim_city"), out(col="n"))
    assert analyst.answer("q")["value"] == 9
    assert [m["is_error"] for m in seen[-1] if m["type"] == "function_result"] == [True, True, False]
    assert [m["signature"] for m in seen[-1] if m["type"] == "thought"] == ["c2ln"] * 3, "thoughts must go back unchanged"
    for kind in ("clarify", "refuse"):
        script(out(kind))
        r = analyst.answer("q")
        assert (r["kind"], r["value"], r["sql"]) == (kind, None, "")
    script(("sql", "select count(*) as n from dim_city"), ("sql", "select distinct launch_wave from dim_city"), out(col="n"))
    assert analyst.answer("q")["value"] == 9, "a later check must not replace the headline query"
    script(("sql", ctr), ("sql", "select count(distinct city) from dim_city"),
           ("completed", json.dumps({"kind": "answer", "answer": "Ahmedabad is best.", "headline_column": None, "chart": None})))
    assert analyst.answer("q")["value"] == "Ahmedabad", "the name in the answer wins over a later check"
    jaipur = "select city, restaurants from dim_city where city = 'Jaipur'"
    script(("sql", jaipur), out(col="city"))
    assert analyst.answer("How many restaurants are there in Jaipur?")["value"] == 120, "the figure, not the name in the question"
    script(("sql", ctr), out(col="city"))
    assert analyst.answer("Which is better on CTR, Ahmedabad or Delhi?")["value"] == "Ahmedabad"
    script(out(col="n"), ("sql", "select count(*) as n from dim_city"), out(col="n"))
    assert analyst.answer("q")["value"] == 9, "the model gets one reminder to run a query"
    script(out(col="n"), out(col="n"))
    assert analyst.answer("q")["kind"] == "error", "an answer without a query must not be returned"
    script(("sql", "select city, launch_wave from dim_city"), out(col="missing", chart={"type": "bar", "x": "city", "y": "launch_wave"}))
    r = analyst.answer("q")
    assert r["value"] is not None and r["chart"] is None, "falls back to the first column"
    script(*[("sql", "select 1")] * analyst.MAX_STEPS)
    assert analyst.answer("q")["kind"] == "error"
    for bad in (("incomplete", None), ("failed", None), ("completed", "not json"), ("completed", '{"kind": "clarify"}')):
        script(bad)
        assert analyst.answer("q")["kind"] == "error", bad
    analyst.call = real


def failures():
    """Every way Gemini can fail must still give a reply in the right shape, and other models must be tried."""
    real, tried, models = analyst.call, [], analyst.MODELS
    body = json.dumps({"kind": "refuse", "answer": "text", "headline_column": None, "chart": None})
    fine = Interaction.model_validate({"id": "i", "status": "completed", "output_text": body, "steps": [
        {"type": "model_output", "content": [{"type": "text", "text": body}]}]})

    def use(**outcome):
        analyst.MODELS, analyst._resting = list(outcome), {}
        tried.clear()

        def fake(model, steps):
            tried.append(model)
            if isinstance(outcome[model], Exception):
                raise outcome[model] from Exception("sent by Google")
            return outcome[model]
        analyst.call = fake

    logging.disable(logging.CRITICAL)
    slept = []
    analyst.time = type("T", (), {"time": staticmethod(lambda: 1e9 + sum(slept)), "sleep": staticmethod(slept.append)})
    analyst.MAX_ANSWER_S, budget = 5, analyst.MAX_ANSWER_S
    for error, words in ((analyst.NotSetUp(), "needs an API key"), (analyst.ModelError(429), "usage limit"),
                         (analyst.ModelError(403), "not accepted"), (analyst.ModelError(503), "could not reach"),
                         (analyst.ModelError(None), "could not reach")):
        use(a=error)
        r = analyst.answer("q")
        assert r["kind"] == "error" and words in r["answer"], (error, r)
    use(a=analyst.ModelError(429, 60000), b=analyst.ModelError(503), c=fine)
    assert (analyst.answer("q")["model"], tried) == ("c", ["a", "b", "c"])
    tried.clear()
    assert (analyst.answer("q")["model"], tried) == ("c", ["b", "c"]), "a used-up model must be skipped until its quota is back"
    use(a=fine)
    analyst.MAX_ANSWER_S = -1
    assert "too long" in analyst.answer("q")["answer"] and not tried
    # When every model is busy for a short time, wait and try again.
    analyst.MAX_ANSWER_S = 60
    use(a=analyst.ModelError(429, 5))
    fail, calls = analyst.call, []
    analyst.call = lambda model, steps: fail(model, steps) if not calls.append(1) and len(calls) == 1 else fine
    assert analyst.answer("q")["kind"] == "refuse" and [round(x, 1) for x in slept] == [5.1], slept[:5]
    analyst.MAX_ANSWER_S, analyst.time = budget, time
    logging.disable(logging.NOTSET)
    analyst.call, analyst.MODELS, analyst._resting = real, models, {}


def rupees():
    assert analyst.fix_rupees("from —0 to —6.57 lakh, then —6,030.") == "from ₹0 to ₹6.57 lakh, then ₹6,030."
    for same in ("down —6.03% on the week", "a dip — 5 cities fell", "weeks 9—16", "₹5 and -3"):
        assert analyst.fix_rupees(same) == same, same


def limit():
    analyst.PER_MINUTE, analyst.MAX_WAIT_S = 2, 1
    analyst.pace("m"), analyst.pace("m"), analyst.pace("other")
    try:
        analyst.pace("m")
        raise AssertionError("the third request in a minute must be held back")
    except analyst.ModelError as e:
        assert e.status == 429 and 58 < e.wait <= 60
    limits.PER_MINUTE, limits.PER_DAY = 2, 3
    assert [limits.allow("a") is None for _ in range(3)] == [True, True, False]
    assert [limits.allow("b") is None for _ in range(2)] == [True, False]


if __name__ == "__main__":
    guard()
    loop()
    failures()
    rupees()
    limit()
    assert "incremental_roas" in analyst.build_system()
    print(f"analyst checks passed ({len(BAD)} unsafe queries blocked)")
