"""Build the warehouse, then run every test. Exits 1 if any test fails.

    .venv/bin/python build.py            build and test
    .venv/bin/python build.py --test     test the existing warehouse only
"""
import os
import sys
from pathlib import Path

import duckdb
import yaml

import incrementality
import root_cause

ROOT = Path(__file__).resolve().parent
DB = ROOT / "warehouse" / "tomato.duckdb"
MODELS = [  # dependency order
    "staging/stg_orders", "staging/stg_ad_clicks", "staging/stg_ad_impressions",
    "staging/stg_campaigns", "staging/stg_restaurants", "staging/stg_sessions",
    "staging/stg_calendar",
    "marts/dim_date", "marts/dim_city", "marts/dim_restaurant", "marts/dim_campaign",
    "marts/fct_orders", "marts/fct_ad_clicks", "marts/fct_campaign_day",
    "marts/fct_sessions", "marts/fct_city_day", "marts/fct_restaurant_week",
]


def build(con):
    on_disk = {p.relative_to(ROOT / "models").with_suffix("").as_posix()
               for p in (ROOT / "models").rglob("*.sql")}
    if on_disk != set(MODELS):
        sys.exit(f"MODELS list and models/ folder differ: {on_disk ^ set(MODELS)}")
    for path in MODELS:
        name = path.split("/")[1]
        sql = (ROOT / "models" / f"{path}.sql").read_text()
        con.execute(f"create or replace table {name} as\n{sql}")
        n = con.execute(f"select count(*) from {name}").fetchone()[0]
        print(f"  built {name:<22}{n:>10,} rows")
    incrementality.run(con)
    root_cause.run(con)


def export_serving():
    """Copy the dim, fct and rpt tables into a small database that the web app ships with."""
    out = ROOT / "serving" / "tomato.duckdb"
    out.parent.mkdir(exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = duckdb.connect()
    con.execute(f"attach '{str(DB).replace(chr(39), chr(39) * 2)}' as src (read_only)")
    con.execute(f"attach '{str(tmp).replace(chr(39), chr(39) * 2)}' as dst")
    names = [r[0] for r in con.execute("""select table_name from duckdb_tables()
        where database_name = 'src' and not starts_with(table_name, 'stg_') order by 1""").fetchall()]
    for n in names:
        con.execute(f"create table dst.{n} as from src.{n}")
    con.close()
    tmp.replace(out)
    print(f"  exported serving/tomato.duckdb ({out.stat().st_size / 1e6:.0f} MB, {len(names)} tables)")


def schema_tests():
    """Yield (name, sql). Each query returns the number of failing rows."""
    spec = yaml.safe_load((ROOT / "tests" / "schema.yml").read_text())
    for table, t in spec["tables"].items():
        key = t["unique"]
        cols = ", ".join(key)
        yield (f"{table}: unique ({cols})",
               f"select count(*) from (select 1 from {table} group by {cols} having count(*) > 1)")
        for col in dict.fromkeys(key + t.get("not_null", [])):
            yield f"{table}: not_null {col}", f"select count(*) from {table} where {col} is null"
        for col, target in t.get("relationships", {}).items():
            rt, rc = target.split(".")
            yield (f"{table}: {col} -> {target}",
                   f"select count(*) from {table} a where a.{col} is not null and not exists "
                   f"(select 1 from {rt} b where b.{rc} = a.{col})")
        for col, vals in t.get("accepted_values", {}).items():
            allowed = ", ".join(f"'{v}'" for v in vals)
            yield (f"{table}: accepted_values {col}",
                   f"select count(*) from {table} where {col} not in ({allowed})")


def rule_tests():
    for r in yaml.safe_load((ROOT / "tests" / "rules.yml").read_text())["rules"]:
        yield f"rule: {r['name']}", r["sql"]


def metric_tests(con):
    """Every metric in the semantic layer must run and return a number."""
    spec = yaml.safe_load((ROOT / "semantic" / "metrics.yml").read_text())
    for name, m in spec["metrics"].items():
        if "sql" not in m:
            continue
        sql = f"select {m['sql']} from {m['table']}"
        if m.get("filter"):
            sql += f" where {m['filter']}"
        value = con.execute(sql).fetchone()[0]
        print(f"  metric {name:<28}{float(value) if value is not None else 'NULL':>18,.4f}"
              if value is not None else f"  metric {name:<28}{'NULL':>18}")
        yield f"metric runs: {name}", f"select {0 if value is not None else 1}"


def test(con):
    results = []
    for name, sql in [*schema_tests(), *rule_tests(), *metric_tests(con)]:
        bad = con.execute(sql).fetchone()[0]
        results.append(bad)
        if bad:
            print(f"  FAIL {name}: {bad:,}")
    failed = sum(1 for b in results if b)
    print(f"{len(results) - failed} passed, {failed} failed")
    return failed


if __name__ == "__main__":
    os.chdir(ROOT)
    DB.parent.mkdir(exist_ok=True)
    test_only = "--test" in sys.argv
    con = duckdb.connect(str(DB), read_only=test_only)
    if not test_only:
        build(con)
    failed = test(con)
    con.close()
    if not failed and not test_only:
        export_serving()
    sys.exit(1 if failed else 0)
