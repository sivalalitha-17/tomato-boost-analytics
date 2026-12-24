"""One locked-down DuckDB connection, shared by the dashboards and the analyst.

The file is opened read-only, DuckDB may not touch other files or the network, and the settings cannot be changed.
"""
import datetime as dt
import threading
from decimal import Decimal
from pathlib import Path

import duckdb
import sqlglot
from sqlglot import exp

DB = Path(__file__).resolve().parent.parent / "serving" / "tomato.duckdb"
con = duckdb.connect(str(DB), read_only=True, config={
    "enable_external_access": "false", "autoinstall_known_extensions": "false",
    "autoload_known_extensions": "false", "memory_limit": "200MB", "threads": "2", "lock_configuration": "true"})
TABLES = {r[0] for r in con.execute("select table_name from duckdb_tables()").fetchall()}
TABLE_FUNCTIONS = {"range", "generate_series", "unnest"}
MAX_ROWS, TIMEOUT_S = 200, 15


class SqlRejected(ValueError):
    """The query is not a single read-only query on the allowed tables."""


def check_sql(sql):
    """Allow exactly one SELECT (or set operation) that reads only known tables."""
    try:
        parsed = [s for s in sqlglot.parse(sql, read="duckdb") if s is not None]
    except sqlglot.errors.SqlglotError as e:
        raise SqlRejected(f"Could not parse the SQL: {str(e)[:300]}") from None
    if len(parsed) != 1:
        raise SqlRejected("Send exactly one statement.")
    tree = parsed[0]
    if not isinstance(tree, (exp.Select, exp.SetOperation)):
        raise SqlRejected("Only SELECT queries are allowed.")
    banned = (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Drop, exp.Alter, exp.Set, exp.Attach, exp.Detach, exp.Pragma, exp.Copy)
    for node in tree.walk():
        if isinstance(node, banned) and not isinstance(node, exp.Query):
            raise SqlRejected("Only SELECT queries are allowed.")
    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if isinstance(t.this, exp.Func):
            fn = (t.this.name if isinstance(t.this, exp.Anonymous) else t.this.sql_name()).lower()
            if fn not in TABLE_FUNCTIONS:
                raise SqlRejected(f"Table function {fn} is not allowed.")
        elif t.args.get("db") or t.args.get("catalog") or name not in TABLES | ctes:
            raise SqlRejected(f"Unknown table {t.sql()}. Allowed tables: {', '.join(sorted(TABLES))}.")


def plain(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (dt.date, dt.datetime, dt.time)):
        return v.isoformat()
    if v is None or isinstance(v, (str, int, float, bool)):
        return v if v == v else None  # NaN becomes null
    return str(v)


def run_checked(sql):
    """Check and run untrusted SQL. Returns (columns, rows, truncated)."""
    check_sql(sql)
    cur = con.cursor()
    timer = threading.Timer(TIMEOUT_S, cur.interrupt)
    timer.start()
    try:
        cur.execute(sql)
        cols = [d[0] for d in cur.description]
        got = cur.fetchmany(MAX_ROWS + 1)
    finally:
        timer.cancel()
        cur.close()
    return cols, [[plain(v) for v in r] for r in got[:MAX_ROWS]], len(got) > MAX_ROWS


def rows(sql, params=()):
    """Run trusted SQL written in this app."""
    cur = con.cursor()
    cur.execute(sql, list(params))
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]
